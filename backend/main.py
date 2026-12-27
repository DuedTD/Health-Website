import base64
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# 1. Nạp biến môi trường từ tệp .env (nếu có) trước khi import DB và module AI
ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT_DIR / "frontend"
ENV_PATH = ROOT_DIR / ".env"
if ENV_PATH.exists():
    for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

from database import (
    USE_POSTGRES,
    init_db, create_user, authenticate_user, get_user_by_id, update_user_health,
    get_schedule_items, add_schedule_item, toggle_schedule_item, delete_schedule_item,
    create_chat_session, save_chat_message, get_chat_sessions,
    get_session_with_messages, delete_chat_session
)

init_db()  # Tự động tạo bảng trên Neon PostgreSQL hoặc SQLite health.db ngay khi bật server

# Trỏ đường dẫn sang thư mục fitness-ai-prototype để import code AI
AI_DIR = ROOT_DIR / "fitness-ai-prototype"
print("1. AI_DIR =", AI_DIR)
print("2. Co thu muc ai khong? =", (AI_DIR / "ai").exists())
sys.path.insert(0, str(AI_DIR))

from ai.common import generate, payload
from ai.context import fitness_ai
from ai.food_vision import analyze_food_image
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

# Phục vụ trực tiếp thư mục frontend/ trên cùng server FastAPI (1 link duy nhất)
if FRONTEND_DIR.exists():
    app.mount("/frontend", StaticFiles(directory=str(FRONTEND_DIR)), name="frontend")

# Đọc profile mẫu có sẵn từ fitness-ai-prototype/data/profile.txt
DEFAULT_PROFILE_PATH = AI_DIR / "data" / "profile.txt"
DEFAULT_PROFILE = json.loads(DEFAULT_PROFILE_PATH.read_text(encoding="utf-8"))


# 2. Khuôn mẫu dữ liệu gửi lên từ Front-end
class ChatRequest(BaseModel):
    message: str
    profile: Optional[dict[str, Any]] = None
    history: list[dict[str, str]] = []
    user_id: Optional[int] = None
    session_id: Optional[int] = None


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
    return RedirectResponse(url="/frontend/home.html")


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "message": "Backend Health Web + AI dang chay ngon lanh!",
        "database": "postgres" if USE_POSTGRES else "sqlite",
    }


@app.post("/api/chat")
def chat(req: ChatRequest):
    try:
        profile = req.profile or (
            _build_user_profile(req.user_id) if req.user_id else DEFAULT_PROFILE
        )

        # Nếu đang chat tiếp một phiên cũ và frontend chưa gửi history, lấy từ DB
        history = list(req.history)
        session_id = req.session_id
        session_title = None

        if session_id:
            existing = get_session_with_messages(session_id)
            if existing:
                session_title = existing["session"]["title"]
                if not history:
                    for item in existing["messages"]:
                        history.append({"role": "user", "content": item["message"]})
                        history.append({"role": "model", "content": item["reply"]})
            else:
                session_id = None

        result = fitness_ai(req.message, profile, history)
        reply_text = (
            result.get("message")
            or result.get("reply")
            or result.get("response")
            or json.dumps(result, ensure_ascii=False)
        )

        if req.user_id:
            if not session_id:
                clean_title = " ".join(req.message.strip().split())
                session_title = (
                    clean_title[:48] + "..." if len(clean_title) > 48 else clean_title
                )
                created = create_chat_session(req.user_id, session_title or "Cuộc trò chuyện mới")
                session_id = created["id"]
                session_title = created["title"]
            save_chat_message(req.user_id, session_id, req.message.strip(), reply_text)

        if isinstance(result, dict):
            return {
                **result,
                "session_id": session_id,
                "session_title": session_title,
            }
        return {"message": reply_text, "session_id": session_id, "session_title": session_title}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/chat/sessions/{user_id}")
def list_chat_sessions(user_id: int):
    return {"sessions": get_chat_sessions(user_id)}


@app.get("/api/chat/session/{session_id}")
def read_chat_session(session_id: int):
    data = get_session_with_messages(session_id)
    if not data:
        raise HTTPException(status_code=404, detail="Không tìm thấy cuộc trò chuyện.")
    return data


@app.delete("/api/chat/session/{session_id}")
def remove_chat_session(session_id: int):
    if not delete_chat_session(session_id):
        raise HTTPException(status_code=404, detail="Không tìm thấy cuộc trò chuyện.")
    return {"message": "Đã xóa cuộc trò chuyện."}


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


ALLOWED_IMAGE_MIMES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


class FoodVisionRequest(BaseModel):
    image_base64: str
    mime_type: str
    question: Optional[str] = None


@app.post("/api/food-vision")
def food_vision(req: FoodVisionRequest):
    ext = ALLOWED_IMAGE_MIMES.get(req.mime_type.lower().strip())
    if not ext:
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ ảnh JPG, PNG hoặc WebP.")

    raw_b64 = req.image_base64.strip()
    if "," in raw_b64 and raw_b64.startswith("data:"):
        raw_b64 = raw_b64.split(",", 1)[1]

    try:
        image_bytes = base64.b64decode(raw_b64, validate=True)
    except Exception:
        raise HTTPException(status_code=400, detail="Dữ liệu ảnh Base64 không hợp lệ.")

    if len(image_bytes) == 0:
        raise HTTPException(status_code=400, detail="Tệp ảnh rỗng.")
    if len(image_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Ảnh vượt quá giới hạn 10 MB.")

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            tmp.write(image_bytes)
            tmp_path = tmp.name
        question = (req.question or "").strip() or None
        return analyze_food_image(tmp_path, question)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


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


SCHEDULE_SUGGEST_INSTRUCTION = """
You are a friendly Vietnamese fitness and nutrition advisor.
Create a practical, beginner-friendly daily checklist suggestion for the given day of the week based on the user's profile (goal, height_cm, weight_kg, age, experience, equipment).
Avoid repeating items already present in existing_items.
Write short, natural Vietnamese strings suitable as checklist tasks.
Return ONLY a valid JSON object with exactly three keys:
{
  "workout": ["3 concise exercises with sets x reps and rest time"],
  "meal": ["3 concise meal ideas (Sáng, Trưa, Tối) using familiar Vietnamese foods"],
  "recovery": ["2 concise recovery habits (giãn cơ, uống nước, ngủ đủ giấc)"]
}
Do not include HTML tags or Markdown code fences.
"""


def _build_user_profile(user_id: int) -> dict[str, Any]:
    profile = dict(DEFAULT_PROFILE)
    user = get_user_by_id(user_id)
    if user:
        if user.get("height"):
            profile["height_cm"] = user["height"]
        if user.get("weight"):
            profile["weight_kg"] = user["weight"]
        if user.get("age"):
            profile["age"] = user["age"]
        if user.get("goal"):
            profile["goal"] = user["goal"]
    return profile


def _fallback_schedule_suggestion(day: str, goal: str) -> dict[str, list[str]]:
    goal_label = goal or "Duy trì sức khỏe"
    return {
        "workout": [
            f"Push-up - 3 hiệp x 12 lần, nghỉ 60s ({goal_label})",
            "Bodyweight Squat - 4 hiệp x 15 lần, nghỉ 60s",
            "Plank - 3 hiệp x 45 giây, nghỉ 45s",
        ],
        "meal": [
            "Sáng: 2 quả trứng + 1 lát bánh mì nguyên cám + 1 quả chuối",
            "Trưa: 150g ức gà áp chảo + 1 chén cơm gạo lứt + rau luộc",
            "Tối: Cá hoặc đậu phụ sốt cà + canh rau xanh + nửa chén cơm",
        ],
        "recovery": [
            f"Giãn cơ toàn thân 10 phút sau buổi tập ngày {day}",
            "Uống đủ 2 lít nước và ngủ đủ 7.5 - 8 tiếng trước 23:30",
        ],
    }


class ScheduleSuggestRequest(BaseModel):
    user_id: int
    day: str


@app.post("/api/schedule/ai-suggest")
def ai_suggest_schedule(req: ScheduleSuggestRequest):
    profile = _build_user_profile(req.user_id)
    existing_items = get_schedule_items(req.user_id, req.day)
    existing_texts = [item["content"] for item in existing_items]

    source = "gemini"
    try:
        suggestion = generate(
            payload(day=req.day, profile=profile, existing_items=existing_texts),
            instruction=SCHEDULE_SUGGEST_INSTRUCTION,
            json_output=True,
            max_tokens=1024,
        )
        if not isinstance(suggestion, dict):
            raise ValueError("Invalid JSON response from Gemini")
    except Exception as exc:
        print(f"[AI Auto Suggest] Fallback triggered: {exc}")
        source = "fallback"
        suggestion = _fallback_schedule_suggestion(req.day, str(profile.get("goal", "")))

    created_items = []
    for category in ("workout", "meal", "recovery"):
        entries = suggestion.get(category, [])
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if isinstance(entry, str) and entry.strip():
                created_items.append(
                    add_schedule_item(req.user_id, req.day, category, entry.strip())
                )

    if not created_items:
        raise HTTPException(status_code=500, detail="AI không tạo được mục lịch trình nào.")

    return {
        "message": f"Đã tạo gợi ý lịch trình cho ngày {req.day}!",
        "source": source,
        "items": created_items,
    }