const API_BASE =
    window.location.protocol === "file:" || window.location.port === "5500"
        ? "http://127.0.0.1:8000"
        : window.location.origin;
const userId = localStorage.getItem("user_id");
const holder = document.getElementById("chhold");

const TRASH_SVG = `
<svg class="trash-icon" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
    <g class="trash-lid">
        <path d="M9 5.5V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v1.5" />
        <path d="M3.5 5.5h17" />
    </g>
    <path d="M5 8h14l-1 11a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 8Z" />
    <path d="M9.5 11.5v6" />
    <path d="M12 11.5v6" />
    <path d="M14.5 11.5v6" />
</svg>
`;

function formatRelativeTime(sqliteTimestamp) {
    if (!sqliteTimestamp) return "";
    // SQLite CURRENT_TIMESTAMP lưu theo UTC dạng "YYYY-MM-DD HH:MM:SS"
    const utcDate = new Date(sqliteTimestamp.replace(" ", "T") + "Z");
    if (Number.isNaN(utcDate.getTime())) return sqliteTimestamp;

    const diffSec = Math.max(0, Math.floor((Date.now() - utcDate.getTime()) / 1000));
    if (diffSec < 60) return "Vừa xong";
    const diffMin = Math.floor(diffSec / 60);
    if (diffMin < 60) return `${diffMin}m ago`;
    const diffHour = Math.floor(diffMin / 60);
    if (diffHour < 24) return `${diffHour}h ago`;
    const diffDay = Math.floor(diffHour / 24);
    if (diffDay < 30) return `${diffDay}d ago`;
    return utcDate.toLocaleDateString("vi-VN");
}

function truncateText(text, maxLen = 65) {
    if (!text) return "";
    const singleLine = text.replace(/\s+/g, " ").trim();
    return singleLine.length > maxLen ? singleLine.slice(0, maxLen) + "..." : singleLine;
}

function getSelectedSessionIds() {
    return Array.from(holder.querySelectorAll(".session-cb:checked"))
        .map((cb) => parseInt(cb.dataset.sessionId, 10))
        .filter((id) => !Number.isNaN(id));
}

function updateDeleteSelectedButton(deleteSelectedBtn) {
    const count = getSelectedSessionIds().length;
    deleteSelectedBtn.disabled = count === 0;
    deleteSelectedBtn.textContent = count > 0 ? `Delete Selected (${count})` : "Delete Selected";
}

function renderSessions(sessions) {
    holder.textContent = "";

    // Thanh thao tác nhanh: tạo chat mới & xóa các mục đã tích chọn
    const toolbar = document.createElement("div");
    toolbar.className = "hist-toolbar";

    const newChatBtn = document.createElement("button");
    newChatBtn.type = "button";
    newChatBtn.className = "hist-btn";
    newChatBtn.textContent = "+ New Chat";
    newChatBtn.addEventListener("click", () => {
        window.location.href = "mcwkout.html";
    });

    const deleteSelectedBtn = document.createElement("button");
    deleteSelectedBtn.type = "button";
    deleteSelectedBtn.className = "hist-btn hist-btn-danger";
    deleteSelectedBtn.disabled = true;
    deleteSelectedBtn.textContent = "Delete Selected";
    deleteSelectedBtn.addEventListener("click", async () => {
        const ids = getSelectedSessionIds();
        if (ids.length === 0) return;
        if (!confirm(`Bạn có chắc muốn xóa ${ids.length} cuộc trò chuyện đã chọn không?`)) return;

        await Promise.all(
            ids.map((id) => fetch(`${API_BASE}/api/chat/session/${id}`, { method: "DELETE" }))
        );
        loadChatHistory();
    });

    toolbar.appendChild(newChatBtn);
    toolbar.appendChild(deleteSelectedBtn);
    holder.appendChild(toolbar);

    if (!sessions || sessions.length === 0) {
        const empty = document.createElement("div");
        empty.className = "empty-state";
        empty.textContent = "Chưa có lịch sử trò chuyện nào. Bấm '+ New Chat' để bắt đầu hỏi AI tư vấn sức khỏe!";
        holder.appendChild(empty);
        return;
    }

    // Dùng createElement + textContent cho mọi nội dung động để chống Stored XSS
    sessions.forEach((session) => {
        const row = document.createElement("div");
        row.className = "child";

        const cbWrap = document.createElement("div");
        cbWrap.className = "cb";
        const checkbox = document.createElement("input");
        checkbox.type = "checkbox";
        checkbox.className = "session-cb";
        checkbox.dataset.sessionId = String(session.id);
        checkbox.addEventListener("change", () => updateDeleteSelectedButton(deleteSelectedBtn));
        cbWrap.appendChild(checkbox);

        const chatName = document.createElement("div");
        chatName.className = "chatname";
        chatName.title = "Nhấn để xem lại và tiếp tục cuộc trò chuyện";
        chatName.addEventListener("click", () => {
            window.location.href = `mcwkout.html?session=${session.id}`;
        });

        const titleSpan = document.createElement("span");
        titleSpan.className = "ztit";
        titleSpan.textContent = session.title;

        const descSpan = document.createElement("span");
        descSpan.className = "zdesc";
        const preview = truncateText(session.last_reply, 60);
        descSpan.textContent = preview ? ` — ${preview}` : ` (${session.message_count || 0} tin nhắn)`;

        chatName.appendChild(titleSpan);
        chatName.appendChild(descSpan);

        const ops = document.createElement("div");
        ops.className = "ops";

        const timeSpan = document.createElement("span");
        timeSpan.className = "time";
        timeSpan.textContent = formatRelativeTime(session.updated_at || session.created_at);

        const trashBtn = document.createElement("button");
        trashBtn.type = "button";
        trashBtn.className = "trash-btn";
        trashBtn.setAttribute("aria-label", "Delete");
        trashBtn.innerHTML = TRASH_SVG;
        trashBtn.addEventListener("click", async () => {
            if (!confirm(`Xóa cuộc trò chuyện "${session.title}"?`)) return;
            try {
                const res = await fetch(`${API_BASE}/api/chat/session/${session.id}`, {
                    method: "DELETE"
                });
                if (!res.ok) {
                    alert("Không xóa được cuộc trò chuyện!");
                    return;
                }
                loadChatHistory();
            } catch (err) {
                alert("Không kết nối được tới Back-end!");
                console.error(err);
            }
        });

        ops.appendChild(timeSpan);
        ops.appendChild(trashBtn);

        row.appendChild(cbWrap);
        row.appendChild(chatName);
        row.appendChild(ops);
        holder.appendChild(row);
    });
}

async function loadChatHistory() {
    if (!userId) {
        alert("Bạn cần đăng nhập để xem lịch sử trò chuyện!");
        window.location.href = "login.html";
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/api/chat/sessions/${userId}`);
        if (!res.ok) {
            throw new Error(`HTTP ${res.status}`);
        }
        const data = await res.json();
        renderSessions(data.sessions || []);
    } catch (err) {
        holder.textContent = "";
        const errDiv = document.createElement("div");
        errDiv.className = "empty-state";
        errDiv.textContent = "Không kết nối được tới Back-end! Kiểm tra lại server uvicorn nhé.";
        holder.appendChild(errDiv);
        console.error("Lỗi tải Chat History:", err);
    }
}

loadChatHistory();
