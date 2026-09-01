# Medicine Reminder Web Application

A beginner-friendly college project built with **HTML, CSS, JavaScript, Python Flask, and SQLite**.

link🔗: https://medicine-reminder-3.onrender.com

## Features

- Manual medicine entry
- USB barcode scanner entry (keyboard-emulation scanners)
- SQLite storage
- Today's schedule and upcoming medicines
- Once, Daily, and Weekly frequency
- Edit, delete, and mark as completed
- On-screen reminder popup
- Repeating browser buzzer until Dismiss or Mark as Done
- Responsive desktop/mobile interface

> This project is a scheduling/reminder demonstration. It does not provide medical advice.

## Project Structure

```text
medicine-reminder/
├── app.py
├── database.db                 # Created automatically on first run
├── requirements.txt
├── README.md
├── templates/
│   └── index.html
└── static/
    ├── css/
    │   └── style.css
    ├── js/
    │   └── script.js
    └── sounds/
        └── README.txt
```

## 1. Install Python

Install Python 3.10+ and make sure `python` works in a terminal.

Check:

```bash
python --version
```

On some Windows systems use:

```bash
py --version
```

## 2. Open the project folder

```bash
cd medicine-reminder
```

## 3. Create a virtual environment (recommended)

Windows:

```bash
python -m venv venv
venv\Scripts\activate
```

macOS/Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

## 4. Install dependencies

```bash
pip install -r requirements.txt
```

## 5. Run the application

```bash
python app.py
```

You should see Flask start on:

```text
http://127.0.0.1:5000
```

Open that address in Chrome, Edge, or another modern browser.

## USB Barcode Scanner

A normal USB barcode scanner that works in **keyboard-emulation/HID mode** is enough. No scanner API or special Python package is required.

1. Plug the scanner into the computer.
2. Open **Scan Medicine**.
3. Click the Barcode field.
4. Scan the medicine barcode.
5. The scanner types the barcode into the field, usually followed by Enter.
6. The Flask API searches the SQLite `medicines` table.
7. If found, the stored medicine details are loaded.
8. If not found, the application asks for the missing medicine details and keeps the scanned barcode when saving.

### Test without a physical scanner

Use this sample barcode:

```text
8901234567890
```

For the first test, scan/type it, enter medicine details, and save. Scan/type the same barcode again to verify lookup.

## Reminder Testing

The browser checks the current time every second. To test quickly:

1. Add a medicine with today's date.
2. Set its time to the current time plus about 1 minute.
3. Keep the dashboard open.
4. When the scheduled minute arrives, the reminder modal appears.
5. The browser generates a repeating buzzer using the Web Audio API.
6. Click **Mark as Done** or **Dismiss** to stop the alarm.

The browser must have permission to play audio. Opening/interacting with the page before the reminder also helps satisfy browser autoplay rules.

## Database

`database.db` is created automatically by `app.py`.

The `medicines` table stores:

- `id` - unique medicine ID
- `barcode` - optional barcode value
- `medicine_name` - medicine name
- `dosage` - dosage text
- `date` - starting/scheduled date (`YYYY-MM-DD`)
- `time` - scheduled time (`HH:MM`)
- `frequency` - Once, Daily, or Weekly
- `notes` - optional notes
- `status` - Pending/Completed
- `last_completed_date` - completion date for recurring medicines
- `created_at` - record creation timestamp

## Flask API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/medicines` | Get all medicines |
| GET | `/api/medicines/today` | Get today's scheduled medicines |
| POST | `/api/medicines` | Add a medicine |
| PUT | `/api/medicines/<id>` | Update a medicine |
| DELETE | `/api/medicines/<id>` | Delete a medicine |
| GET | `/api/medicines/barcode/<barcode>` | Search by barcode |
| POST | `/api/medicines/<id>/complete` | Mark medicine completed |

## Important Files

- **`app.py`** - Flask server, database creation, validation, CRUD APIs, barcode lookup, and completion logic.
- **`templates/index.html`** - dashboard, forms, scanner interface, and reminder modal.
- **`static/css/style.css`** - complete responsive healthcare-style design.
- **`static/js/script.js`** - API calls, clock, dashboard rendering, scanner behavior, CRUD actions, and reminder/alarm logic.
- **`database.db`** - SQLite data file created automatically.

## College Demonstration Flow

1. Start Flask.
2. Open the dashboard.
3. Add one medicine using Manual Entry.
4. Show it under Today's Medicines.
5. Edit it.
6. Mark it as Done.
7. Add another medicine using the scanner interface and sample barcode.
8. Scan the same barcode again and demonstrate automatic lookup.
9. Delete a test medicine.
10. Add a medicine one minute in the future and demonstrate the reminder popup and buzzer.

## Troubleshooting

### `pip` is not recognized
Use:

```bash
python -m pip install -r requirements.txt
```

### Port 5000 is busy
Change the last line in `app.py` from port 5000 to another free port, for example 5001.

### Scanner does nothing
Open Notepad and scan a barcode. If numbers appear as typed text, the scanner is working as a keyboard. Return to the application and focus the Barcode field.

### Reminder sound does not play
Click the page before the reminder time and make sure browser audio is not muted. The alarm is generated in JavaScript, so an external MP3 file is not required.
