const API_URL = "http://127.0.0.1:8000/api/chat";

const chatHolder = document.querySelector(".chatHolder");
const textarea = document.querySelector(".txtpr");
const sendBtn = document.querySelector(".sentbutton");

// Hàm tạo bong bóng chat mới (dùng textContent để chống lỗi XSS)
function appendMessage(text, className) {
    const msgDiv = document.createElement("div");
    msgDiv.className = className;
    msgDiv.style.whiteSpace = "pre-wrap"; // Giữ nguyên xuống dòng của AI
    msgDiv.textContent = text;
    chatHolder.appendChild(msgDiv);

    // Tự động cuộn xuống tin nhắn mới nhất
    chatHolder.scrollTop = chatHolder.scrollHeight;
    return msgDiv;
}

// Hàm gửi tin nhắn sang Back-end FastAPI
async function handleSend() {
    const userText = textarea.value.trim();
    if (!userText) return;

    // 1. Hiện tin nhắn của người dùng lên màn hình & xóa ô nhập
    appendMessage(userText, "uspr");
    textarea.value = "";

    // 2. Hiện bong bóng "Đang suy nghĩ..." trong lúc chờ Gemini trả lời
    const loadingMsg = appendMessage("Đang suy nghĩ...", "aians");

    try {
        // 3. Bắn POST request sang Server FastAPI
        const response = await fetch(API_URL, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: userText })
        });

        if (!response.ok) {
            throw new Error(`Server báo lỗi: ${response.status}`);
        }

        const data = await response.json();

        // 4. Thay chữ "Đang suy nghĩ..." bằng câu trả lời thật của AI
        loadingMsg.textContent = data.reply || data.message || data.response || JSON.stringify(data);

    } catch (error) {
        loadingMsg.textContent = "Không kết nối được tới Back-end! Kiểm tra lại cửa sổ CMD xem uvicorn còn chạy không nhé.";
        console.error(error);
    }
}

// Bắt sự kiện bấm nút Gửi
sendBtn.addEventListener("click", handleSend);

// Cho phép bấm Enter để gửi (Shift + Enter để xuống dòng)
textarea.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        handleSend();
    }
});