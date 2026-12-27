import hashlib
import os
import sqlite3
from datetime import datetime

# Nếu có biến môi trường DATABASE_URL (trên Render + Neon) thì dùng PostgreSQL,
# còn chạy local không có DATABASE_URL thì tự dùng SQLite (backend/health.db).
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

USE_POSTGRES = bool(DATABASE_URL)

if USE_POSTGRES:
    import psycopg
    from psycopg.rows import dict_row
    DB_INTEGRITY_ERRORS = (sqlite3.IntegrityError, psycopg.IntegrityError)
else:
    DB_INTEGRITY_ERRORS = (sqlite3.IntegrityError,)

# Luôn lưu file health.db ngay trong thư mục backend/ khi chạy SQLite
DB_PATH = os.path.join(os.path.dirname(__file__), "health.db")


def get_connection():
    if USE_POSTGRES:
        return psycopg.connect(DATABASE_URL, row_factory=dict_row)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Giúp đọc dữ liệu theo tên cột (user["email"])
    return conn


def _exec(cursor, sql: str, params=()):
    """Tự chuyển placeholder ? (SQLite) sang %s (PostgreSQL) khi cần."""
    if USE_POSTGRES:
        sql = sql.replace("?", "%s")
    cursor.execute(sql, params)
    return cursor


def _serialize_row(row):
    """Chuyển Row/dict sang dict chuẩn và format datetime giống chuỗi SQLite."""
    if row is None:
        return None
    data = dict(row)
    for k, v in data.items():
        if isinstance(v, datetime):
            data[k] = v.strftime("%Y-%m-%d %H:%M:%S")
    return data


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    pk = "SERIAL PRIMARY KEY" if USE_POSTGRES else "INTEGER PRIMARY KEY AUTOINCREMENT"

    # Bảng lưu người dùng
    _exec(cursor, f"""
        CREATE TABLE IF NOT EXISTS users (
            id {pk},
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Tự động thêm các cột chỉ số sức khỏe nếu bảng users cũ chưa có
    for col_name, col_type in [
        ("height", "REAL"),
        ("weight", "REAL"),
        ("age", "INTEGER"),
        ("goal", "TEXT"),
    ]:
        if USE_POSTGRES:
            _exec(cursor, f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {col_name} {col_type}")
        else:
            try:
                _exec(cursor, f"ALTER TABLE users ADD COLUMN {col_name} {col_type}")
            except sqlite3.OperationalError:
                pass  # Cột đã tồn tại thì bỏ qua

    # Bảng lưu các phiên trò chuyện (mỗi cuộc hội thoại là 1 session)
    _exec(cursor, f"""
        CREATE TABLE IF NOT EXISTS chat_sessions (
            id {pk},
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)

    # Bảng lưu lịch sử chat
    _exec(cursor, f"""
        CREATE TABLE IF NOT EXISTS chat_history (
            id {pk},
            user_id INTEGER NOT NULL,
            session_id INTEGER,
            message TEXT NOT NULL,
            reply TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (session_id) REFERENCES chat_sessions (id)
        )
    """)

    # Tự động thêm cột session_id nếu bảng chat_history cũ chưa có
    if USE_POSTGRES:
        _exec(cursor, "ALTER TABLE chat_history ADD COLUMN IF NOT EXISTS session_id INTEGER")
    else:
        try:
            _exec(cursor, "ALTER TABLE chat_history ADD COLUMN session_id INTEGER")
        except sqlite3.OperationalError:
            pass

    # Bảng lưu lịch tập & dinh dưỡng
    _exec(cursor, f"""
        CREATE TABLE IF NOT EXISTS schedule_items (
            id {pk},
            user_id INTEGER NOT NULL,
            day TEXT NOT NULL,
            category TEXT NOT NULL,
            content TEXT NOT NULL,
            is_done INTEGER DEFAULT 0
        )
    """)

    conn.commit()
    conn.close()


# Băm mật khẩu kèm muối ngẫu nhiên (Salt + PBKDF2)
def hash_password(password: str) -> str:
    salt = os.urandom(16).hex()
    hashed = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100000).hex()
    return f"{salt}${hashed}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, hashed = stored_hash.split("$")
        check = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100000).hex()
        return check == hashed
    except ValueError:
        return False


def create_user(email: str, password: str):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        _exec(
            cursor,
            "INSERT INTO users (email, password_hash) VALUES (?, ?) RETURNING id",
            (email.strip().lower(), hash_password(password)),
        )
        row = cursor.fetchone()
        conn.commit()
        return row["id"]
    except DB_INTEGRITY_ERRORS:
        conn.rollback()
        return None
    finally:
        conn.close()


def authenticate_user(email: str, password: str):
    conn = get_connection()
    cursor = conn.cursor()
    _exec(
        cursor,
        "SELECT id, email, password_hash FROM users WHERE email = ?",
        (email.strip().lower(),),
    )
    user = cursor.fetchone()
    conn.close()

    if user and verify_password(password, user["password_hash"]):
        return {"id": user["id"], "email": user["email"]}
    return None


def get_user_by_id(user_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    _exec(
        cursor,
        "SELECT id, email, created_at, height, weight, age, goal FROM users WHERE id = ?",
        (user_id,),
    )
    user = _serialize_row(cursor.fetchone())
    conn.close()
    if user:
        return {
            "id": user["id"],
            "email": user["email"],
            "created_at": user["created_at"],
            "height": user["height"],
            "weight": user["weight"],
            "age": user["age"],
            "goal": user["goal"] or "",
        }
    return None


def update_user_health(
    user_id: int,
    height: float | None,
    weight: float | None,
    age: int | None,
    goal: str | None,
):
    conn = get_connection()
    cursor = conn.cursor()
    _exec(
        cursor,
        """
        UPDATE users
        SET height = ?, weight = ?, age = ?, goal = ?
        WHERE id = ?
        """,
        (height, weight, age, goal, user_id),
    )
    conn.commit()
    updated = cursor.rowcount > 0
    conn.close()
    return updated


def get_schedule_items(user_id: int, day: str):
    conn = get_connection()
    cursor = conn.cursor()
    _exec(
        cursor,
        "SELECT id, day, category, content, is_done FROM schedule_items WHERE user_id = ? AND day = ? ORDER BY id ASC",
        (user_id, day),
    )
    rows = [_serialize_row(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def add_schedule_item(user_id: int, day: str, category: str, content: str):
    conn = get_connection()
    cursor = conn.cursor()
    _exec(
        cursor,
        "INSERT INTO schedule_items (user_id, day, category, content, is_done) VALUES (?, ?, ?, ?, 0) RETURNING id",
        (user_id, day, category, content),
    )
    item_id = cursor.fetchone()["id"]
    conn.commit()
    conn.close()
    return {"id": item_id, "day": day, "category": category, "content": content, "is_done": 0}


def toggle_schedule_item(item_id: int, is_done: bool):
    conn = get_connection()
    cursor = conn.cursor()
    _exec(
        cursor,
        "UPDATE schedule_items SET is_done = ? WHERE id = ?",
        (1 if is_done else 0, item_id),
    )
    conn.commit()
    updated = cursor.rowcount > 0
    conn.close()
    return updated


def delete_schedule_item(item_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    _exec(cursor, "DELETE FROM schedule_items WHERE id = ?", (item_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted


def create_chat_session(user_id: int, title: str):
    conn = get_connection()
    cursor = conn.cursor()
    _exec(
        cursor,
        "INSERT INTO chat_sessions (user_id, title) VALUES (?, ?) RETURNING id",
        (user_id, title),
    )
    session_id = cursor.fetchone()["id"]
    conn.commit()
    _exec(
        cursor,
        "SELECT id, user_id, title, created_at, updated_at FROM chat_sessions WHERE id = ?",
        (session_id,),
    )
    row = _serialize_row(cursor.fetchone())
    conn.close()
    return row


def save_chat_message(user_id: int, session_id: int, message: str, reply: str):
    conn = get_connection()
    cursor = conn.cursor()
    _exec(
        cursor,
        "INSERT INTO chat_history (user_id, session_id, message, reply) VALUES (?, ?, ?, ?) RETURNING id",
        (user_id, session_id, message, reply),
    )
    msg_id = cursor.fetchone()["id"]
    _exec(
        cursor,
        "UPDATE chat_sessions SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (session_id,),
    )
    conn.commit()
    conn.close()
    return {"id": msg_id, "session_id": session_id, "message": message, "reply": reply}


def get_chat_sessions(user_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    _exec(
        cursor,
        """
        SELECT
            s.id,
            s.title,
            s.created_at,
            s.updated_at,
            (
                SELECT h.reply
                FROM chat_history h
                WHERE h.session_id = s.id
                ORDER BY h.id DESC
                LIMIT 1
            ) AS last_reply,
            (
                SELECT COUNT(*)
                FROM chat_history h
                WHERE h.session_id = s.id
            ) AS message_count
        FROM chat_sessions s
        WHERE s.user_id = ?
        ORDER BY s.updated_at DESC, s.id DESC
        """,
        (user_id,),
    )
    rows = [_serialize_row(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def get_session_with_messages(session_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    _exec(
        cursor,
        "SELECT id, user_id, title, created_at, updated_at FROM chat_sessions WHERE id = ?",
        (session_id,),
    )
    session = _serialize_row(cursor.fetchone())
    if not session:
        conn.close()
        return None

    _exec(
        cursor,
        """
        SELECT id, message, reply, created_at
        FROM chat_history
        WHERE session_id = ?
        ORDER BY id ASC
        """,
        (session_id,),
    )
    messages = [_serialize_row(row) for row in cursor.fetchall()]
    conn.close()
    return {"session": session, "messages": messages}


def delete_chat_session(session_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    _exec(cursor, "DELETE FROM chat_history WHERE session_id = ?", (session_id,))
    _exec(cursor, "DELETE FROM chat_sessions WHERE id = ?", (session_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted
