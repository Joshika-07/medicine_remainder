from flask import Flask, jsonify, render_template, request, send_from_directory
import sqlite3
from datetime import datetime, date
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database.db"

app = Flask(__name__, template_folder=".", static_folder="static", static_url_path="/static")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS medicines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            barcode TEXT,
            medicine_name TEXT NOT NULL,
            dosage TEXT NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            frequency TEXT NOT NULL CHECK (frequency IN ('Once', 'Daily', 'Weekly')),
            notes TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Pending',
            last_completed_date TEXT,
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def row_to_dict(row, status_date=None):
    item = dict(row)
    target_date = status_date or date.today().isoformat()

    if item.get("frequency") == "Once":
        item["display_status"] = item["status"]
    else:
        item["display_status"] = (
            "Completed"
            if item.get("last_completed_date") == target_date
            else "Pending"
        )

    return item


def is_scheduled_today(row, today):
    start = datetime.strptime(row["date"], "%Y-%m-%d").date()

    if row["frequency"] == "Once":
        return start == today

    if today < start:
        return False

    if row["frequency"] == "Daily":
        return True

    return start.weekday() == today.weekday()


def validate_medicine(data):
    required = [
        "medicine_name",
        "dosage",
        "date",
        "time",
        "frequency"
    ]

    for field in required:
        if not str(data.get(field, "")).strip():
            return f"{field.replace('_', ' ').title()} is required."

    if data["frequency"] not in {"Once", "Daily", "Weekly"}:
        return "Frequency must be Once, Daily, or Weekly."

    try:
        datetime.strptime(data["date"], "%Y-%m-%d")
        datetime.strptime(data["time"], "%H:%M")
    except ValueError:
        return "Date or time format is invalid."

    return None


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/favicon.ico")
def favicon():
    return "", 204


@app.get("/api/medicines")
def get_medicines():
    conn = get_db()

    rows = conn.execute(
        "SELECT * FROM medicines ORDER BY date, time, id"
    ).fetchall()

    conn.close()

    return jsonify([
        row_to_dict(row)
        for row in rows
    ])


@app.get("/api/medicines/today")
def get_today_medicines():
    today = date.today()

    conn = get_db()

    rows = conn.execute(
        "SELECT * FROM medicines ORDER BY time, id"
    ).fetchall()

    conn.close()

    return jsonify([
        row_to_dict(row, today.isoformat())
        for row in rows
        if is_scheduled_today(row, today)
    ])


@app.post("/api/medicines")
def add_medicine():
    data = request.get_json(silent=True) or {}

    error = validate_medicine(data)

    if error:
        return jsonify({"error": error}), 400

    try:
        conn = get_db()

        cursor = conn.execute("""
            INSERT INTO medicines
            (
                barcode,
                medicine_name,
                dosage,
                date,
                time,
                frequency,
                notes,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending', ?)
        """, (
            data.get("barcode", "").strip(),
            data["medicine_name"].strip(),
            data["dosage"].strip(),
            data["date"],
            data["time"],
            data["frequency"],
            data.get("notes", "").strip(),
            datetime.now().isoformat(timespec="seconds")
        ))

        conn.commit()

        medicine_id = cursor.lastrowid

        row = conn.execute(
            "SELECT * FROM medicines WHERE id = ?",
            (medicine_id,)
        ).fetchone()

        conn.close()

        return jsonify(row_to_dict(row)), 201

    except sqlite3.Error as exc:
        return jsonify({
            "error": f"Database error: {exc}"
        }), 500


@app.put("/api/medicines/<int:medicine_id>")
def update_medicine(medicine_id):
    data = request.get_json(silent=True) or {}

    error = validate_medicine(data)

    if error:
        return jsonify({"error": error}), 400

    try:
        conn = get_db()

        existing = conn.execute(
            "SELECT * FROM medicines WHERE id = ?",
            (medicine_id,)
        ).fetchone()

        if not existing:
            conn.close()
            return jsonify({
                "error": "Medicine not found."
            }), 404

        conn.execute("""
            UPDATE medicines
            SET
                barcode=?,
                medicine_name=?,
                dosage=?,
                date=?,
                time=?,
                frequency=?,
                notes=?
            WHERE id=?
        """, (
            data.get("barcode", "").strip(),
            data["medicine_name"].strip(),
            data["dosage"].strip(),
            data["date"],
            data["time"],
            data["frequency"],
            data.get("notes", "").strip(),
            medicine_id
        ))

        conn.commit()

        row = conn.execute(
            "SELECT * FROM medicines WHERE id = ?",
            (medicine_id,)
        ).fetchone()

        conn.close()

        return jsonify(row_to_dict(row))

    except sqlite3.Error as exc:
        return jsonify({
            "error": f"Database error: {exc}"
        }), 500


@app.delete("/api/medicines/<int:medicine_id>")
def delete_medicine(medicine_id):
    try:
        conn = get_db()

        cursor = conn.execute(
            "DELETE FROM medicines WHERE id = ?",
            (medicine_id,)
        )

        conn.commit()
        conn.close()

        if cursor.rowcount == 0:
            return jsonify({
                "error": "Medicine not found."
            }), 404

        return jsonify({
            "message": "Medicine deleted successfully."
        })

    except sqlite3.Error as exc:
        return jsonify({
            "error": f"Database error: {exc}"
        }), 500


@app.get("/api/medicines/barcode/<path:barcode>")
def get_by_barcode(barcode):
    conn = get_db()

    row = conn.execute(
        """
        SELECT *
        FROM medicines
        WHERE barcode = ?
        ORDER BY id DESC
        LIMIT 1
        """,
        (barcode.strip(),)
    ).fetchone()

    conn.close()

    if not row:
        return jsonify({
            "found": False,
            "message": "Medicine not found. Please enter the medicine details manually."
        })

    return jsonify({
        "found": True,
        "medicine": row_to_dict(row)
    })


@app.post("/api/medicines/<int:medicine_id>/complete")
def complete_medicine(medicine_id):
    today = date.today().isoformat()

    try:
        conn = get_db()

        row = conn.execute(
            "SELECT * FROM medicines WHERE id = ?",
            (medicine_id,)
        ).fetchone()

        if not row:
            conn.close()
            return jsonify({
                "error": "Medicine not found."
            }), 404

        conn.execute(
            """
            UPDATE medicines
            SET status='Completed',
                last_completed_date=?
            WHERE id=?
            """,
            (today, medicine_id)
        )

        conn.commit()

        updated = conn.execute(
            "SELECT * FROM medicines WHERE id = ?",
            (medicine_id,)
        ).fetchone()

        conn.close()

        return jsonify(
            row_to_dict(updated, today)
        )

    except sqlite3.Error as exc:
        return jsonify({
            "error": f"Database error: {exc}"
        }), 500


@app.errorhandler(404)
def not_found(error):
    if request.path.startswith("/api/"):
        return jsonify({
            "error": "API endpoint not found."
        }), 404

    return render_template("index.html"), 404


@app.errorhandler(500)
def internal_error(error):
    if request.path.startswith("/api/"):
        return jsonify({
            "error": "Internal server error."
        }), 500

    return render_template("index.html"), 500


init_db()


if __name__ == "__main__":
    app.run(
        debug=True,
        host="0.0.0.0",
        port=5000
    )
