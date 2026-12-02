from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# 1. Khởi tạo ứng dụng Back-end
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# 2. Định nghĩa khuôn mẫu dữ liệu JSON mà Front-end sẽ gửi lên
class ChatRequest(BaseModel):
    message: str

# 3. API thứ nhất (GET): Kiểm tra Server có đang chạy không
@app.get("/")
def home():
    return {"status": "ok", "message": "Backend Health Web dang chay ngon lanh!"}

# 4. API thứ hai (POST): Giả lập nhận tin nhắn và trả lời
@app.post("/api/chat")
def chat(req: ChatRequest):
    user_msg = req.message
    # Tạm thời trả lời giả lập, sau này ta sẽ thay bằng code gọi AI thật ở đây
    ai_reply = f"AI da nhan duoc cau hoi cua ban: '{user_msg}'. Hay tap 3 hiep chong day nhe!"
    return {"reply": ai_reply}  