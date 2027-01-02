import json
import sys
from pathlib import Path
from typing import Any, Optional

from database import init_db, create_user, authenticate_user, get_user_by_id, update_user_health
from database import init_db, create_user, authenticate_user, get_user_by_id
from database import (
    get_schedule_items, add_schedule_item, toggle_schedule_item, delete_schedule_item,
    save_chat, get_chats, delete_chat
)
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from database import (
    init_db, create_user, authenticate_user, get_user_by_id, update_user_health,
    get_schedule_items, add_schedule_item, toggle_schedule_item, delete_schedule_item
)
#from fastapi import HTTPException
from database import init_db, create_user, authenticate_user
init_db()  # Tự động tạo file health.db ngay khi bật server

#dotenv
from dotenv import load_dotenv
load_dotenv()

# 1. Trỏ đường dẫn sang thư mục fitness-ai-prototype để import code AI
ROOT_DIR = Path(__file__).resolve().parent.parent
AI_DIR = ROOT_DIR / "fitness-ai-prototype"
print("1. AI_DIR =", AI_DIR)
print("2. Co thu muc ai khong? =", (AI_DIR / "ai").exists())
sys.path.insert(0, str(AI_DIR))

from ai.context import fitness_ai
from ai.nutrition import generate_nutrition
from ai.rag import answer_with_sources
from ai.workout import generate_workout

app = FastAPI(title="Health Website Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Đọc profile mẫu có sẵn từ fitness-ai-prototype/data/profile.txt
DEFAULT_PROFILE_PATH = AI_DIR / "data" / "profile.txt"
DEFAULT_PROFILE = json.loads(DEFAULT_PROFILE_PATH.read_text(encoding="utf-8"))


# 2. Khuôn mẫu dữ liệu gửi lên từ Front-end
class ChatRequest(BaseModel):
    message: str
    user_id: Optional[int] = None
    profile: Optional[dict[str, Any]] = None
    history: list[dict[str, str]] = []


class WorkoutRequest(BaseModel):
    profile: Optional[dict[str, Any]] = None
    history: list[dict[str, str]] = []


class NutritionRequest(BaseModel):
    question: str = "Tôi nên bổ sung dinh dưỡng như thế nào?"
    profile: Optional[dict[str, Any]] = None


class RagRequest(BaseModel):
    question: str


# 3. Các API Endpoints
@app.get("/")
def home():
    return {"status": "ok", "message": "Backend Health Web + AI dang chay ngon lanh!"}


@app.post("/api/chat")
def chat(req: ChatRequest):
    try:
        profile = req.profile or DEFAULT_PROFILE
        result = fitness_ai(req.message, profile, req.history)
        reply = result.get("message")
        if req.user_id and reply:
            try:
                save_chat(req.user_id, req.message, reply)
            except Exception as exc:
                print("Cannot save chat:", exc)
        return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/workout")
def workout(req: WorkoutRequest):
    try:
        profile = req.profile or DEFAULT_PROFILE
        return generate_workout(profile, req.history)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/nutrition")
def nutrition(req: NutritionRequest):
    try:
        profile = req.profile or DEFAULT_PROFILE
        return generate_nutrition(profile, req.question)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/rag")
def rag(req: RagRequest):
    try:
        return answer_with_sources(req.question, AI_DIR / "knowledge" / "documents")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


class AuthRequest(BaseModel):
    email: str
    password: str

@app.post("/api/register")
def register(req: AuthRequest):
    if len(req.password) < 6:
        raise HTTPException(status_code=400, detail="Mật khẩu phải có ít nhất 6 ký tự.")
    user_id = create_user(req.email, req.password)
    if not user_id:
        raise HTTPException(status_code=400, detail="Email này đã được đăng ký.")
    return {"message": "Đăng ký thành công!", "user_id": user_id, "email": req.email}

@app.post("/api/login")
def login(req: AuthRequest):
    user = authenticate_user(req.email, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Sai email hoặc mật khẩu.")
    return {"message": "Đăng nhập thành công!", "user_id": user["id"], "email": user["email"]}

@app.get("/api/user/{user_id}")
def get_profile(user_id: int):
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng.")
    return user

class HealthProfileRequest(BaseModel):
    height: float | None = None
    weight: float | None = None
    age: int | None = None
    goal: str | None = None

@app.put("/api/user/{user_id}")
def update_profile(user_id: int, req: HealthProfileRequest):
    ok = update_user_health(user_id, req.height, req.weight, req.age, req.goal)
    if not ok:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng.")
    return {"message": "Cập nhật chỉ số sức khỏe thành công!", "user": get_user_by_id(user_id)}

class ScheduleItemCreate(BaseModel):
    user_id: int
    day: str
    category: str  # "workout", "meal", "recovery"
    content: str

class ScheduleItemToggle(BaseModel):
    is_done: bool

@app.get("/api/schedule/{user_id}/{day}")
def read_schedule(user_id: int, day: str):
    return {"items": get_schedule_items(user_id, day)}

@app.post("/api/schedule")
def create_schedule(req: ScheduleItemCreate):
    if not req.content.strip():
        raise HTTPException(status_code=400, detail="Nội dung không được để trống.")
    item = add_schedule_item(req.user_id, req.day, req.category, req.content.strip())
    return {"item": item}

@app.patch("/api/schedule/{item_id}")
def update_schedule_status(item_id: int, req: ScheduleItemToggle):
    if not toggle_schedule_item(item_id, req.is_done):
        raise HTTPException(status_code=404, detail="Không tìm thấy mục này.")
    return {"message": "Đã cập nhật trạng thái."}

@app.delete("/api/schedule/{item_id}")
def remove_schedule_item(item_id: int):
    if not delete_schedule_item(item_id):
        raise HTTPException(status_code=404, detail="Không tìm thấy mục này.")
    return {"message": "Đã xóa mục."}

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel

# Nơi lưu tạm lịch sử chat trong RAM (tắt server sẽ mất)
chat_history_db: List[dict] = []

class HistoryItem(BaseModel):
    session_id: Optional[str] = "default"
    role: str        # "user" hoặc "assistant"
    content: str

@app.post("/api/history")
def save_chat_history(item: HistoryItem):
    entry = {
        "id": len(chat_history_db) + 1,
        "session_id": item.session_id,
        "role": item.role,
        "content": item.content,
        "timestamp": datetime.now().isoformat()
    }
    chat_history_db.append(entry)
    return {"status": "ok", "data": entry}

@app.get("/api/history/{user_id}")
def read_history(user_id: int):
    return {"items": get_chats(user_id)}

@app.delete("/api/history/{chat_id}")
def remove_chat(chat_id: int):
    if not delete_chat(chat_id):
        raise HTTPException(status_code=404, detail="Cannot find this chat.")
    return {"message": "Chat deleted."}

@app.get("/api/history")
def get_all_chat_history():
    return {"items": chat_history_db}