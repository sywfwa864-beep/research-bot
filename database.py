# -*- coding: utf-8 -*-
"""إدارة قاعدة بيانات SQLite: الطلبات، الإيصالات، ومنع تكرار الإيصال."""
import json
import os
import secrets
import sqlite3
import time
from contextlib import closing

DATA_DIR = os.getenv("DATA_DIR", "./data")
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "bot.db")

# pending   : بانتظار مراجعة الأدمن
# approved  : تمت الموافقة وجاري التوليد
# done      : تم الإرسال
# failed    : فشل التوليد (يمكن إعادة المحاولة)
# rejected  : مرفوض
SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    code TEXT PRIMARY KEY,
    user_id INTEGER, chat_id INTEGER, username TEXT,
    subject TEXT, topic_idx INTEGER,
    governorate TEXT, area TEXT, school TEXT, teacher TEXT,
    students TEXT, team_name TEXT, assignments TEXT,
    phone TEXT,
    receipt_file_id TEXT, receipt_unique_id TEXT,
    price INTEGER,
    status TEXT,
    content TEXT, docx_path TEXT, pdf_path TEXT, oral_path TEXT,
    created_at INTEGER, updated_at INTEGER
);
CREATE INDEX IF NOT EXISTS idx_orders_phone ON orders(phone);
CREATE INDEX IF NOT EXISTS idx_orders_receipt ON orders(receipt_unique_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT, first_name TEXT, last_name TEXT,
    first_seen INTEGER, last_seen INTEGER,
    banned INTEGER DEFAULT 0, banned_at INTEGER
);
"""

_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _connect():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def _exec(sql, params=()):
    with closing(_connect()) as conn:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.rowcount


def _query(sql, params=()):
    with closing(_connect()) as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def _decode(row):
    if row is None:
        return None
    for key in ("students", "assignments"):
        row[key] = json.loads(row[key]) if row.get(key) else []
    return row


def init_db():
    with closing(_connect()) as conn:
        conn.executescript(SCHEMA)
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(orders)").fetchall()]
        if "oral_path" not in cols:  # قاعدة قديمة من إصدار سابق
            conn.execute("ALTER TABLE orders ADD COLUMN oral_path TEXT")
        # تعبئة جدول المستخدمين من الطلبات القديمة (لمن استخدم البوت قبل إضافة التتبع)
        conn.execute(
            "INSERT OR IGNORE INTO users (user_id, username, first_name, last_name, first_seen, last_seen) "
            "SELECT user_id, MAX(username), '', '', MIN(created_at), MAX(created_at) "
            "FROM orders GROUP BY user_id"
        )
        conn.commit()


def _new_code():
    while True:
        code = "ORD-" + "".join(secrets.choice(_ALPHABET) for _ in range(6))
        if not _query("SELECT 1 FROM orders WHERE code=?", (code,)):
            return code


def receipt_used(unique_id: str) -> bool:
    """الإيصال المرفوض يمكن إعادة استخدامه، أي إيصال آخر لا."""
    rows = _query(
        "SELECT 1 FROM orders WHERE receipt_unique_id=? AND status!='rejected'",
        (unique_id,),
    )
    return bool(rows)


def create_order(d: dict) -> str:
    code = _new_code()
    now = int(time.time())
    _exec(
        """INSERT INTO orders (code,user_id,chat_id,username,subject,topic_idx,
            governorate,area,school,teacher,students,team_name,assignments,phone,
            receipt_file_id,receipt_unique_id,price,status,created_at,updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            code, d["user_id"], d["chat_id"], d.get("username"),
            d["subject"], d["topic_idx"],
            d["governorate"], d["area"], d["school"], d["teacher"],
            json.dumps(d["students"], ensure_ascii=False), d["team_name"],
            json.dumps(d["assignments"]), d["phone"],
            d["receipt_file_id"], d["receipt_unique_id"], d["price"],
            "pending", now, now,
        ),
    )
    return code


def get_order(code: str):
    rows = _query("SELECT * FROM orders WHERE code=?", (code,))
    return _decode(rows[0]) if rows else None


def orders_by_phone(phone: str):
    rows = _query("SELECT * FROM orders WHERE phone=? ORDER BY created_at DESC", (phone,))
    return [_decode(r) for r in rows]


def set_status(code: str, status: str):
    _exec("UPDATE orders SET status=?, updated_at=? WHERE code=?",
          (status, int(time.time()), code))


def claim_generation(code: str) -> bool:
    """يحجز الطلب للتوليد بشكل ذري لمنع الضغط المزدوج."""
    n = _exec(
        "UPDATE orders SET status='approved', updated_at=? "
        "WHERE code=? AND status IN ('pending','failed')",
        (int(time.time()), code),
    )
    return n == 1


def reset_stuck() -> list:
    """طلبات كانت قيد التوليد وتوقفت بسبب إعادة تشغيل البوت: نحولها لـ failed لتظهر لها إعادة المحاولة."""
    codes = [r["code"] for r in _query("SELECT code FROM orders WHERE status='approved'")]
    if codes:
        _exec("UPDATE orders SET status='failed', updated_at=? WHERE status='approved'",
              (int(time.time()),))
    return codes


def reject_order(code: str) -> bool:
    n = _exec(
        "UPDATE orders SET status='rejected', updated_at=? "
        "WHERE code=? AND status IN ('pending','failed')",
        (int(time.time()), code),
    )
    return n == 1


def save_result(code: str, content: dict, docx_path: str, pdf_path: str, oral_path: str):
    _exec(
        "UPDATE orders SET content=?, docx_path=?, pdf_path=?, oral_path=?, updated_at=? WHERE code=?",
        (json.dumps(content, ensure_ascii=False), docx_path, pdf_path, oral_path,
         int(time.time()), code),
    )


def stats() -> dict:
    total = _query(
        "SELECT COALESCE(SUM(price),0) AS s FROM orders "
        "WHERE status IN ('approved','done','failed')"
    )[0]["s"]

    def count(status):
        return _query("SELECT COUNT(*) AS c FROM orders WHERE status=?", (status,))[0]["c"]

    return {
        "total_egp": total,
        "pending": count("pending"),
        "done": count("done"),
        "failed": count("failed"),
        "rejected": count("rejected"),
    }


# ----------------------------------------------------------------------
# المستخدمون والحظر
# ----------------------------------------------------------------------
def upsert_user(user_id: int, username, first_name, last_name):
    now = int(time.time())
    _exec(
        """INSERT INTO users (user_id, username, first_name, last_name, first_seen, last_seen)
           VALUES (?,?,?,?,?,?)
           ON CONFLICT(user_id) DO UPDATE SET
             username=excluded.username, first_name=excluded.first_name,
             last_name=excluded.last_name, last_seen=excluded.last_seen""",
        (user_id, username, first_name, last_name, now, now),
    )


def is_banned(user_id: int) -> bool:
    rows = _query("SELECT banned FROM users WHERE user_id=?", (user_id,))
    return bool(rows and rows[0]["banned"])


def set_banned(user_id: int, flag: bool) -> bool:
    n = _exec(
        "UPDATE users SET banned=?, banned_at=? WHERE user_id=?",
        (1 if flag else 0, int(time.time()) if flag else None, user_id),
    )
    return n == 1


def get_user(user_id: int):
    rows = _query("SELECT * FROM users WHERE user_id=?", (user_id,))
    return rows[0] if rows else None


def find_user(username: str):
    rows = _query("SELECT * FROM users WHERE lower(username)=lower(?)", (username.lstrip("@"),))
    return rows[0] if rows else None


def user_counts() -> dict:
    total = _query("SELECT COUNT(*) AS c FROM users")[0]["c"]
    banned = _query("SELECT COUNT(*) AS c FROM users WHERE banned=1")[0]["c"]
    return {"users": total, "banned": banned}


def list_users(offset: int, limit: int):
    return _query(
        """SELECT u.*, COALESCE(o.total,0) AS total, COALESCE(o.done,0) AS done
           FROM users u
           LEFT JOIN (SELECT user_id, COUNT(*) AS total, SUM(status='done') AS done
                      FROM orders GROUP BY user_id) o ON o.user_id = u.user_id
           ORDER BY u.first_seen DESC LIMIT ? OFFSET ?""",
        (limit, offset),
    )


def user_order_stats(user_id: int) -> dict:
    rows = _query("SELECT status, COUNT(*) AS c FROM orders WHERE user_id=? GROUP BY status", (user_id,))
    return {r["status"]: r["c"] for r in rows}
