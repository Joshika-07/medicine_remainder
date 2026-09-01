from flask import Flask, jsonify, request, send_from_directory
import sqlite3
from datetime import datetime, date
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database.db"

app = Flask(__name__)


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
            frequency TEXT NOT NULL
                CHECK (frequency IN ('Once', 'Daily', 'Weekly')),
            notes TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Pending',
            last_completed_date TEXT,
            created_at TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


# =========================
# FRONTEND FILES
# =========================

@app.route("/")
def index():
    return send_from_directory(BASE_DIR, "index.html")


@app.route("/style.css")
def style():
    return send_from_directory(BASE_DIR, "style.css")


@app.route("/script.js")
def script():
    return send_from_directory(BASE_DIR, "script.js")


@app.route("/alarm.mp3")
def alarm():
    if (BASE_DIR / "alarm.mp3").exists():
        return send_from_directory(BASE_DIR, "alarm.mp3")
    return "", 204


@app.route("/favicon.ico")
def favicon():
    return "", 204


# =========================
# HELPER FUNCTIONS
# =========================

def row_to_dict(row, status_date=None):
    item = dict(row)

    target_date = status_date or date.today().isoformat()

    if item["frequency"] == "Once":
        item["display_status"] = item["status"]
    else:
        if item["last_completed_date"] == target_date:
            item["display_status"] = "Completed"
        else:
            item["display_status"] = "Pending"

    return item


def is_scheduled_today(row, today):
    start_date = datetime.strptime(
        row["date"],
        "%Y-%m-%d"
    ).date()

    if row["frequency"] == "Once":
        return start_date == today

    if today < start_date:
        return False

    if row["frequency"] == "Daily":
        return True

    if row["frequency"] == "Weekly":
        return start_date.weekday() == today.weekday()

    return False


def validate_medicine(data):
    required_fields = [
        "medicine_name",
        "dosage",
        "date",
        "time",
        "frequency"
    ]

    for field in required_fields:
        value = str(data.get(field, "")).strip()

        if not value:
            return f"{field.replace('_', ' ').title()} is required."

    if data["frequency"] not in {
        "Once",
        "Daily",
        "Weekly"
    }:
        return "Invalid frequency."

    try:
        datetime.strptime(
            data["date"],
            "%Y-%m-%d"
        )

        datetime.strptime(
            data["time"],
            "%H:%M"
        )

    except ValueError:
        return "Invalid date or time format."

    return None


# =========================
# MEDICINE API
# =========================

@app.get("/api/medicines")
def get_medicines():

    conn = get_db()

    rows = conn.execute("""
        SELECT *
        FROM medicines
        ORDER BY date, time, id
    """).fetchall()

    conn.close()

    return jsonify([
        row_to_dict(row)
        for row in rows
    ])


@app.get("/api/medicines/today")
def get_today_medicines():

    today = date.today()

    conn = get_db()

    rows = conn.execute("""
        SELECT *
        FROM medicines
        ORDER BY time, id
    """).fetchall()

    conn.close()

    medicines = []

    for row in rows:

        if is_scheduled_today(row, today):
            medicines.append(
                row_to_dict(
                    row,
                    today.isoformat()
                )
            )

    return jsonify(medicines)


@app.post("/api/medicines")
def add_medicine():

    data = request.get_json(silent=True) or {}

    error = validate_medicine(data)

    if error:
        return jsonify({
            "error": error
        }), 400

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
            datetime.now().isoformat(
                timespec="seconds"
            )
        ))

        medicine_id = cursor.lastrowid

        conn.commit()

        row = conn.execute("""
            SELECT *
            FROM medicines
            WHERE id = ?
        """, (medicine_id,)).fetchone()

        conn.close()

        return jsonify(
            row_to_dict(row)
        ), 201

    except sqlite3.Error as error:

        return jsonify({
            "error": f"Database error: {error}"
        }), 500


@app.put("/api/medicines/<int:medicine_id>")
def update_medicine(medicine_id):

    data = request.get_json(silent=True) or {}

    error = validate_medicine(data)

    if error:
        return jsonify({
            "error": error
        }), 400

    try:

        conn = get_db()

        existing = conn.execute("""
            SELECT *
            FROM medicines
            WHERE id = ?
        """, (medicine_id,)).fetchone()

        if not existing:

            conn.close()

            return jsonify({
                "error": "Medicine not found."
            }), 404

        conn.execute("""
            UPDATE medicines
            SET
                barcode = ?,
                medicine_name = ?,
                dosage = ?,
                date = ?,
                time = ?,
                frequency = ?,
                notes = ?
            WHERE id = ?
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

        row = conn.execute("""
            SELECT *
            FROM medicines
            WHERE id = ?
        """, (medicine_id,)).fetchone()

        conn.close()

        return jsonify(
            row_to_dict(row)
        )

    except sqlite3.Error as error:

        return jsonify({
            "error": f"Database error: {error}"
        }), 500


@app.delete("/api/medicines/<int:medicine_id>")
def delete_medicine(medicine_id):

    try:

        conn = get_db()

        cursor = conn.execute("""
            DELETE FROM medicines
            WHERE id = ?
        """, (medicine_id,))

        conn.commit()

        conn.close()

        if cursor.rowcount == 0:

            return jsonify({
                "error": "Medicine not found."
            }), 404

        return jsonify({
            "message": "Medicine deleted successfully."
        })

    except sqlite3.Error as error:

        return jsonify({
            "error": f"Database error: {error}"
        }), 500


# =========================
# BARCODE SCANNER
# =========================

@app.get("/api/medicines/barcode/<path:barcode>")
def get_by_barcode(barcode):

    conn = get_db()

    row = conn.execute("""
        SELECT *
        FROM medicines
        WHERE barcode = ?
        ORDER BY id DESC
        LIMIT 1
    """, (
        barcode.strip(),
    )).fetchone()

    conn.close()

    if not row:

        return jsonify({
            "found": False,
            "message":
                "Medicine not found. Please enter the medicine details manually."
        })

    return jsonify({
        "found": True,
        "medicine": row_to_dict(row)
    })


# =========================
# COMPLETE MEDICINE
# =========================

@app.post("/api/medicines/<int:medicine_id>/complete")
def complete_medicine(medicine_id):

    today = date.today().isoformat()

    try:

        conn = get_db()

        row = conn.execute("""
            SELECT *
            FROM medicines
            WHERE id = ?
        """, (medicine_id,)).fetchone()

        if not row:

            conn.close()

            return jsonify({
                "error": "Medicine not found."
            }), 404

        conn.execute("""
            UPDATE medicines
            SET
                status = 'Completed',
                last_completed_date = ?
            WHERE id = ?
        """, (
            today,
            medicine_id
        ))

        conn.commit()

        updated = conn.execute("""
            SELECT *
            FROM medicines
            WHERE id = ?
        """, (medicine_id,)).fetchone()

        conn.close()

        return jsonify(
            row_to_dict(
                updated,
                today
            )
        )

    except sqlite3.Error as error:

        return jsonify({
            "error": f"Database error: {error}"
        }), 500


# =========================
# ERROR HANDLERS
# =========================

@app.errorhandler(404)
def not_found(error):

    if request.path.startswith("/api/"):

        return jsonify({
            "error": "API endpoint not found."
        }), 404

    return send_from_directory(
        BASE_DIR,
        "index.html"
    ), 404


@app.errorhandler(500)
def internal_error(error):

    if request.path.startswith("/api/"):

        return jsonify({
            "error": "Internal server error."
        }), 500

    return send_from_directory(
        BASE_DIR,
        "index.html"
    ), 500


# =========================
# START DATABASE
# =========================

init_db()


if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )
