const API_BASE =
    window.location.protocol === "file:" || window.location.port === "5500"
        ? "http://127.0.0.1:8000"
        : window.location.origin;
const userId = localStorage.getItem("user_id");
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
let currentDayIndex = 0;

// Chọn các phần tử trên trang
const dayElements = document.querySelectorAll(".day-selector .day");
const arrowBtns = document.querySelectorAll(".day-selector .arrow-btn");
const groups = document.querySelectorAll(".checklist-group");
const workoutGroup = groups[0];
const mealGroup = groups[1];
const recoveryGroup = groups[2];
const addNoteBtn = document.querySelector(".btn-light");
const aiSuggestBtn = document.querySelector(".btn-accent");

function getCurrentDay() {
    return DAYS[currentDayIndex];
}

function updateActiveDayUI() {
    dayElements.forEach((el, idx) => {
        el.classList.toggle("active", idx === currentDayIndex);
    });
}

// Vẽ lại danh sách từ Database
function renderItems(items) {
    const map = {
        workout: { el: workoutGroup, title: "Daily Workout", btnText: "+ Add Task" },
        meal: { el: mealGroup, title: "Daily Meal Checklist", btnText: "+ Add Meal" },
        recovery: { el: recoveryGroup, title: "Recovery & Rest", btnText: null }
    };

    Object.entries(map).forEach(([cat, cfg]) => {
        const list = items.filter(i => i.category === cat);
        let html = `<h3>${cfg.title}</h3>`;

        if (list.length === 0) {
            html += `<p style="opacity: 0.6; font-size: 0.9rem; margin: 6px 0;">Chưa có mục nào cho ngày ${getCurrentDay()}.</p>`;
        } else {
            list.forEach(item => {
                html += `
                    <label class="task-item" style="display: flex; justify-content: space-between; align-items: center;">
                        <span style="display: flex; align-items: center; gap: 8px;">
                            <input type="checkbox" ${item.is_done ? "checked" : ""} onchange="toggleItem(${item.id}, this.checked)">
                            <span class="task-text" style="${item.is_done ? "text-decoration: line-through; opacity: 0.6;" : ""}">${item.content}</span>
                        </span>
                        <button type="button" onclick="deleteItem(${item.id})" style="background: none; border: none; color: #ff8a80; cursor: pointer; font-size: 0.9rem;">✕</button>
                    </label>
                `;
            });
        }

        if (cfg.btnText) {
            html += `<button class="add-inline-btn" type="button" onclick="promptAddItem('${cat}')">${cfg.btnText}</button>`;
        }
        cfg.el.innerHTML = html;
    });
}

async function loadSchedule() {
    if (!userId) {
        alert("Bạn cần đăng nhập để xem và lưu lịch tập!");
        window.location.href = "login.html";
        return;
    }
    try {
        const res = await fetch(`${API_BASE}/api/schedule/${userId}/${getCurrentDay()}`);
        const data = await res.json();
        renderItems(data.items || []);
    } catch (err) {
        console.error("Lỗi tải lịch:", err);
    }
}

async function promptAddItem(category) {
    const labels = { workout: "bài tập", meal: "bữa ăn", recovery: "ghi chú / phục hồi" };
    const content = prompt(`Nhập ${labels[category]} cho ngày ${getCurrentDay()}:`);
    if (!content || !content.trim()) return;

    try {
        await fetch(`${API_BASE}/api/schedule`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                user_id: parseInt(userId),
                day: getCurrentDay(),
                category,
                content: content.trim()
            })
        });
        loadSchedule();
    } catch (err) {
        alert("Không lưu được vào Back-end!");
    }
}

async function toggleItem(itemId, isDone) {
    await fetch(`${API_BASE}/api/schedule/${itemId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ is_done: isDone })
    });
    loadSchedule();
}

async function deleteItem(itemId) {
    await fetch(`${API_BASE}/api/schedule/${itemId}`, { method: "DELETE" });
    loadSchedule();
}

// Bấm chọn từng thứ trong tuần
dayElements.forEach((el, idx) => {
    el.style.cursor = "pointer";
    el.addEventListener("click", () => {
        currentDayIndex = idx;
        updateActiveDayUI();
        loadSchedule();
    });
});

// Bấm mũi tên ← và →
arrowBtns[0].addEventListener("click", () => {
    currentDayIndex = (currentDayIndex - 1 + DAYS.length) % DAYS.length;
    updateActiveDayUI();
    loadSchedule();
});
arrowBtns[1].addEventListener("click", () => {
    currentDayIndex = (currentDayIndex + 1) % DAYS.length;
    updateActiveDayUI();
    loadSchedule();
});

// Nút "+ Add Note" bên phải sẽ thêm vào mục Recovery & Rest
if (addNoteBtn) {
    addNoteBtn.addEventListener("click", () => promptAddItem("recovery"));
}

// Nút "AI Auto Suggest" gọi Gemini tạo lịch tập, bữa ăn và phục hồi cho ngày hiện tại
async function handleAISuggest() {
    if (!userId) {
        alert("Bạn cần đăng nhập để dùng AI Auto Suggest!");
        window.location.href = "login.html";
        return;
    }

    const originalText = aiSuggestBtn.textContent;
    aiSuggestBtn.disabled = true;
    aiSuggestBtn.textContent = "Đang gợi ý bằng AI...";

    try {
        const res = await fetch(`${API_BASE}/api/schedule/ai-suggest`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                user_id: parseInt(userId),
                day: getCurrentDay()
            })
        });
        const data = await res.json();

        if (!res.ok) {
            alert(data.detail || "Không tạo được gợi ý từ AI!");
            return;
        }

        await loadSchedule();
        const sourceLabel = data.source === "gemini" ? "Gemini AI" : "gợi ý mặc định";
        alert(`Đã thêm ${data.items.length} mục cho ngày ${getCurrentDay()} (nguồn: ${sourceLabel})!`);
    } catch (err) {
        alert("Không kết nối được tới Back-end! Kiểm tra lại server uvicorn nhé.");
        console.error(err);
    } finally {
        aiSuggestBtn.disabled = false;
        aiSuggestBtn.textContent = originalText;
    }
}

if (aiSuggestBtn) {
    aiSuggestBtn.addEventListener("click", handleAISuggest);
}

// Tải dữ liệu ngay khi mở trang
loadSchedule();