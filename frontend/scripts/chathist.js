function renderChatHistory() {
    async function renderChatHistory() {
  const userId = 1; // Tạm để 1 nếu chưa gắn user_id từ đăng nhập
  const container = document.getElementById("chat-history-list"); // Đổi lại cho khớp với id trong chathist.html

  if (!container) return;

  try {
    const res = await fetch(`http://127.0.0.1:8000/api/history/${userId}`);
    if (!res.ok) throw new Error("Không lấy được lịch sử chat");

    const data = await res.json();
    const items = data.items || data.history || [];

    if (items.length === 0) {
      container.innerHTML = "<p>Chưa có lịch sử trò chuyện nào.</p>";
      return;
    }

    container.innerHTML = items
      .map(
        (item) => `
        <div class="history-item">
          <strong>${item.role || "Chat"}:</strong> ${item.content || item.message || ""}
        </div>
      `
      )
      .join("");
  } catch (err) {
    console.error("Lỗi khi tải lịch sử:", err);
    container.innerHTML = "<p>Lỗi kết nối tới server.</p>";
  }
}

document.addEventListener("DOMContentLoaded", renderChatHistory);
}