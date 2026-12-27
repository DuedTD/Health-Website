import sqlite3
import hashlib
import os

# Luôn lưu file health.db ngay trong thư mục backend/
DB_PATH = os.path.join(os.path.dirname(__file__), "health.db")

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Giúp đọc dữ liệu theo tên cột (user["email"])
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # Bảng lưu người dùng
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Tự động thêm các cột chỉ số sức khỏe nếu bảng users cũ chưa có
    for col_def in [
        "height REAL",
        "weight REAL",
        "age INTEGER",
        "goal TEXT"
    ]:
        try:
            cursor.execute(f"ALTER TABLE users ADD COLUMN {col_def}")
        except sqlite3.OperationalError:
            pass  # Cột đã tồn tại thì bỏ qua

    # Bảng lưu lịch sử chat
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            reply TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)

    # Bảng lưu lịch tập & dinh dưỡng
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS schedule_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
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
        cursor.execute(
            "INSERT INTO users (email, password_hash) VALUES (?, ?)",
            (email.strip().lower(), hash_password(password))
        )
        conn.commit()
        return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()

def authenticate_user(email: str, password: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, email, password_hash FROM users WHERE email = ?",
        (email.strip().lower(),)
    )
    user = cursor.fetchone()
    conn.close()

    if user and verify_password(password, user["password_hash"]):
        return {"id": user["id"], "email": user["email"]}
    return None

def get_user_by_id(user_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, email, created_at, height, weight, age, goal FROM users WHERE id = ?",
        (user_id,)
    )
    user = cursor.fetchone()
    conn.close()
    if user:
        return {
            "id": user["id"],
            "email": user["email"],
            "created_at": user["created_at"],
            "height": user["height"],
            "weight": user["weight"],
            "age": user["age"],
            "goal": user["goal"] or ""
        }
    return None

def update_user_health(user_id: int, height: float | None, weight: float | None, age: int | None, goal: str | None):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE users
        SET height = ?, weight = ?, age = ?, goal = ?
        WHERE id = ?
        """,
        (height, weight, age, goal, user_id)
    )
    conn.commit()
    updated = cursor.rowcount > 0
    conn.close()
    return updated

def get_schedule_items(user_id: int, day: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, day, category, content, is_done FROM schedule_items WHERE user_id = ? AND day = ? ORDER BY id ASC",
        (user_id, day)
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def add_schedule_item(user_id: int, day: str, category: str, content: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO schedule_items (user_id, day, category, content, is_done) VALUES (?, ?, ?, ?, 0)",
        (user_id, day, category, content)
    )
    conn.commit()
    item_id = cursor.lastrowid
    conn.close()
    return {"id": item_id, "day": day, "category": category, "content": content, "is_done": 0}

def toggle_schedule_item(item_id: int, is_done: bool):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE schedule_items SET is_done = ? WHERE id = ?",
        (1 if is_done else 0, item_id)
    )
    conn.commit()
    updated = cursor.rowcount > 0
    conn.close()
    return updated

def delete_schedule_item(item_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM schedule_items WHERE id = ?", (item_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted

def save_chat(user_id: int, message: str, reply: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO chat_history (user_id, message, reply) VALUES (?, ?, ?)",
        (user_id, message, reply)
    )
    conn.commit()
    conn.close()

def get_chats(user_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, message, reply, created_at FROM chat_history WHERE user_id = ? ORDER BY id DESC",
        (user_id,)
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def delete_chat(chat_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM chat_history WHERE id = ?", (chat_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted