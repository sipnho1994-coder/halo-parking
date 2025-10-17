from flask import Flask, render_template, request, jsonify, redirect, url_for, g
import sqlite3
from datetime import datetime

DB = "parking.db"

app = Flask(__name__)

# --- Database helpers ---
def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DB)
        db.row_factory = sqlite3.Row
    return db

def init_db():
    db = sqlite3.connect(DB)
    c = db.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS parked (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plate TEXT NOT NULL,
            owner TEXT,
            vehicle_type TEXT,
            entry_time TEXT NOT NULL
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plate TEXT NOT NULL,
            owner TEXT,
            vehicle_type TEXT,
            entry_time TEXT,
            exit_time TEXT,
            duration_minutes INTEGER,
            fee INTEGER
        )
    ''')
    db.commit()
    db.close()

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()

# --- Pricing rule ---
def compute_fee(entry_iso, exit_iso):
    """
    Quy tắc của bạn:
    - Nếu gửi **quá 4 tiếng** (nghĩa là duration > 4 giờ) => 10.000 VND
    - Nếu gửi **dưới hoặc bằng 4 tiếng** (<= 4 giờ) => 5.000 VND
    """
    entry = datetime.fromisoformat(entry_iso)
    exit = datetime.fromisoformat(exit_iso)
    duration = exit - entry
    minutes = int(duration.total_seconds() // 60)
    hours = duration.total_seconds() / 3600.0
    if hours > 4.0:
        fee = 10000
    else:
        fee = 5000
    return minutes, fee

# --- Routes ---
@app.route("/")
def index():
    db = get_db()
    cur = db.execute("SELECT id, plate, owner, vehicle_type, entry_time FROM parked ORDER BY entry_time")
    parked = cur.fetchall()
    return render_template("index.html", parked=parked)

@app.route("/api/add", methods=["POST"])
def api_add():
    data = request.json or request.form
    plate = data.get("plate", "").strip().upper()
    owner = data.get("owner", "").strip()
    vehicle_type = data.get("vehicle_type", "Xe máy").strip()
    if not plate:
        return jsonify({"ok": False, "error": "Thiếu biển số"}), 400
    db = get_db()
    # tránh duplicate đang gửi
    cur = db.execute("SELECT id FROM parked WHERE plate = ?", (plate,))
    if cur.fetchone():
        return jsonify({"ok": False, "error": "Xe đang ở trong bãi"}), 400
    entry_time = datetime.now().isoformat(timespec="seconds")
    db.execute("INSERT INTO parked (plate, owner, vehicle_type, entry_time) VALUES (?, ?, ?, ?)",
               (plate, owner, vehicle_type, entry_time))
    db.commit()
    return jsonify({"ok": True, "plate": plate, "entry_time": entry_time})

@app.route("/api/list")
def api_list():
    db = get_db()
    cur = db.execute("SELECT id, plate, owner, vehicle_type, entry_time FROM parked ORDER BY entry_time")
    rows = [dict(row) for row in cur.fetchall()]
    return jsonify({"ok": True, "rows": rows})

@app.route("/api/exit", methods=["POST"])
def api_exit():
    data = request.json
    parked_id = data.get("id")
    if not parked_id:
        return jsonify({"ok": False, "error": "Thiếu id"}), 400
    db = get_db()
    cur = db.execute("SELECT id, plate, owner, vehicle_type, entry_time FROM parked WHERE id = ?", (parked_id,))
    row = cur.fetchone()
    if not row:
        return jsonify({"ok": False, "error": "Không tìm thấy xe"}), 404
    entry_time = row["entry_time"]
    exit_time = datetime.now().isoformat(timespec="seconds")
    duration_minutes, fee = compute_fee(entry_time, exit_time)
    # lưu history
    cur = db.execute('''
        INSERT INTO history (plate, owner, vehicle_type, entry_time, exit_time, duration_minutes, fee)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (row["plate"], row["owner"], row["vehicle_type"], entry_time, exit_time, duration_minutes, fee))
    history_id = cur.lastrowid
    # xóa khỏi parked
    db.execute("DELETE FROM parked WHERE id = ?", (parked_id,))
    db.commit()
    return jsonify({
        "ok": True,
        "history_id": history_id,
        "plate": row["plate"],
        "entry_time": entry_time,
        "exit_time": exit_time,
        "duration_minutes": duration_minutes,
        "fee": fee
    })

@app.route("/receipt/<int:history_id>")
def receipt(history_id):
    db = get_db()
    cur = db.execute("SELECT * FROM history WHERE id = ?", (history_id,))
    h = cur.fetchone()
    if not h:
        return "Không tìm thấy hóa đơn", 404
    return render_template("receipt.html", h=h)

@app.route("/history")
def history_page():
    db = get_db()
    cur = db.execute("SELECT * FROM history ORDER BY exit_time DESC")
    rows = cur.fetchall()
    # render same index with history table? for simplicity redirect to index (or implement page)
    return render_template("index.html", parked=[], history=rows)

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
