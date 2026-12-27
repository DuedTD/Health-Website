const API_BASE =
    window.location.protocol === "file:" || window.location.port === "5500"
        ? "http://127.0.0.1:8000"
        : window.location.origin;
const API_URL = `${API_BASE}/api/chat`;

const chatHolder = document.querySelector(".chatHolder");
const textarea = document.querySelector(".txtpr");
const sendBtn = document.querySelector(".sentbutton");
const chatTitleEl = document.querySelector(".container .ztit");

const userId = localStorage.getItem("user_id");
const urlParams = new URLSearchParams(window.location.search);
let currentSessionId = urlParams.get("session") ? parseInt(urlParams.get("session"), 10) : null;
let conversationHistory = [];

// Cập nhật tiêu đề phiên trò chuyện + nút tạo cuộc trò chuyện mới
function updateHeaderTitle(title) {
    if (!chatTitleEl) return;
    chatTitleEl.textContent = "";

    const titleSpan = document.createElement("span");
    titleSpan.textContent = title || "Cuộc trò chuyện mới";
    chatTitleEl.appendChild(titleSpan);

    if (currentSessionId) {
        const newChatBtn = document.createElement("button");
        newChatBtn.type = "button";
        newChatBtn.textContent = "+ New Chat";
        newChatBtn.style.cssText =
            "margin-left: 14px; padding: 4px 12px; border-radius: 999px; border: 1px solid rgb(162, 255, 162); background: rgba(15, 104, 15, 0.7); color: white; font-size: 0.75em; cursor: pointer;";
        newChatBtn.addEventListener("click", () => {
            window.location.href = "mcwkout.html";
        });
        chatTitleEl.appendChild(newChatBtn);
    }
}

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

// Nếu mở từ trang Chat History (?session=ID), tải lại toàn bộ tin nhắn cũ
async function loadExistingSession() {
    if (!currentSessionId || Number.isNaN(currentSessionId)) {
        currentSessionId = null;
        updateHeaderTitle("Cuộc trò chuyện mới");
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/api/chat/session/${currentSessionId}`);
        if (!res.ok) {
            currentSessionId = null;
            updateHeaderTitle("Cuộc trò chuyện mới");
            return;
        }
        const data = await res.json();
        updateHeaderTitle(data.session.title);

        conversationHistory = [];
        chatHolder.textContent = "";

        for (const item of data.messages || []) {
            appendMessage(item.message, "uspr");
            appendMessage(item.reply, "aians");
            conversationHistory.push({ role: "user", content: item.message });
            conversationHistory.push({ role: "model", content: item.reply });
        }
    } catch (err) {
        console.error("Lỗi tải phiên trò chuyện:", err);
        updateHeaderTitle("Cuộc trò chuyện mới");
    }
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
        // 3. Bắn POST request sang Server FastAPI (kèm user_id, session_id và history)
        const payload = {
            message: userText,
            history: conversationHistory
        };
        if (userId) {
            payload.user_id = parseInt(userId, 10);
        }
        if (currentSessionId) {
            payload.session_id = currentSessionId;
        }

        const response = await fetch(API_URL, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        if (!response.ok) {
            throw new Error(`Server báo lỗi: ${response.status}`);
        }

        const data = await response.json();
        const replyText = data.message || data.reply || data.response || JSON.stringify(data);

        // 4. Thay chữ "Đang suy nghĩ..." bằng câu trả lời thật của AI
        loadingMsg.textContent = replyText;

        // 5. Cập nhật lịch sử hội thoại & session_id hiện tại
        conversationHistory.push({ role: "user", content: userText });
        conversationHistory.push({ role: "model", content: replyText });

        if (data.session_id) {
            currentSessionId = data.session_id;
            updateHeaderTitle(data.session_title || userText.slice(0, 48));
            window.history.replaceState(null, "", `?session=${currentSessionId}`);
        }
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

// Tải phiên trò chuyện nếu có ?session=
loadExistingSession();
