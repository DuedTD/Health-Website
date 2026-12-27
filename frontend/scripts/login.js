const lg = document.getElementById("lg")
const su = document.getElementById("su")

const msu = document.getElementById("msu")
const mlog = document.getElementById("mlog")

const logf = document.getElementById("logform")

lg.addEventListener("click", () => {
    lg.classList.add("chosen")
    mlog.classList.remove("lgfade")

    su.classList.remove("chosen")
    msu.classList.add("lgfade")

    logf.classList.remove("show-su")
});

su.addEventListener("click", () => {
    su.classList.add("chosen")
    msu.classList.remove("lgfade")

    lg.classList.remove("chosen")
    mlog.classList.add("lgfade")
    
    logf.classList.add("show-su")
});

document.querySelectorAll(".toggle-pass").forEach((btn) => {
    btn.addEventListener("click", () => {
        const input = btn.previousElementSibling;
        const isHidden = input.type === "password";
        input.type = isHidden ? "text" : "password";
        btn.textContent = isHidden ? "Hide" : "Show";
    });
});

const API_BASE =
    window.location.protocol === "file:" || window.location.port === "5500"
        ? "http://127.0.0.1:8000"
        : window.location.origin;

// Xử lý nút SIGN UP
document.getElementById("signup").addEventListener("click", async () => {
    const email = document.querySelector("#msu .comp.user input").value.trim();
    const passInputs = document.querySelectorAll("#msu .comp.password input");
    const password = passInputs[0].value;
    const confirmPassword = passInputs[1].value;

    if (!email || !password) {
        alert("Vui lòng nhập đầy đủ Email và Password!");
        return;
    }
    if (password !== confirmPassword) {
        alert("Mật khẩu xác nhận không khớp!");
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/api/register`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email, password })
        });
        const data = await res.json();

        if (!res.ok) {
            alert(data.detail || "Đăng ký thất bại!");
            return;
        }
        alert("Đăng ký thành công! Hãy chuyển sang tab Login để đăng nhập.");
        lg.click(); // Tự trượt về tab Login
    } catch (err) {
        alert("Không kết nối được tới Back-end! Kiểm tra lại uvicorn nhé.");
        console.error(err);
    }
});

// Xử lý nút LOG IN
document.getElementById("login").addEventListener("click", async () => {
    const email = document.querySelector("#mlog .comp.user input").value.trim();
    const password = document.querySelector("#mlog .comp.password input").value;

    if (!email || !password) {
        alert("Vui lòng nhập Email và Password!");
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/api/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email, password })
        });
        const data = await res.json();

        if (!res.ok) {
            alert(data.detail || "Đăng nhập thất bại!");
            return;
        }

        // Lưu thông tin user vào trình duyệt rồi chuyển sang trang Chat
        localStorage.setItem("user_id", data.user_id);
        localStorage.setItem("user_email", data.email);
        alert("Đăng nhập thành công!");
        window.location.href = "mcwkout.html";
    } catch (err) {
        alert("Không kết nối được tới Back-end! Kiểm tra lại uvicorn nhé.");
        console.error(err);
    }
});
// Kiểm tra trạng thái đăng nhập ngay khi mở trang User
function calculateBMI(heightCm, weightKg) {
    if (!heightCm || !weightKg || heightCm <= 0 || weightKg <= 0) return "Chưa có dữ liệu";
    const h = heightCm / 100;
    const bmi = (weightKg / (h * h)).toFixed(1);
    let status = "Bình thường";
    if (bmi < 18.5) status = "Thiếu cân";
    else if (bmi >= 25 && bmi < 30) status = "Thừa cân";
    else if (bmi >= 30) status = "Béo phì";
    return `${bmi} (${status})`;
}

async function checkLoginStatus() {
    const userId = localStorage.getItem("user_id");
    if (!userId) return;

    try {
        const res = await fetch(`${API_BASE}/api/user/${userId}`);
        if (!res.ok) {
            localStorage.clear();
            return;
        }
        const user = await res.json();

        const mainhud = document.querySelector(".mainhud");
        mainhud.innerHTML = `
            <div style="text-align: center; padding: 25px 20px; color: white;">
                <p class="t1">User Profile</p>
                <p class="t2">${user.email} • <span style="white-space: nowrap;">Tham gia: ${user.created_at.split(" ")[0]}</span></p>

                <div style="background: rgba(0,0,0,0.25); padding: 18px; border-radius: 10px; text-align: left; margin: 18px 0; display: grid; gap: 10px;">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <label>Chiều cao (cm):</label>
                        <input id="pfHeight" type="number" step="0.1" value="${user.height ?? ""}" placeholder="VD: 175" style="width: 55%; padding: 6px 10px; border-radius: 6px; border: none; color: #111; background-color: #fff;">
                    </div>
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <label>Cân nặng (kg):</label>
                        <input id="pfWeight" type="number" step="0.1" value="${user.weight ?? ""}" placeholder="VD: 68" style="width: 55%; padding: 6px 10px; border-radius: 6px; border: none; color: #111; background-color: #fff;">
                    </div>
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <label>Tuổi:</label>
                        <input id="pfAge" type="number" value="${user.age ?? ""}" placeholder="VD: 19" style="width: 55%; padding: 6px 10px; border-radius: 6px; border: none; color: #111; background-color: #fff;">
                    </div>
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <label>Mục tiêu:</label>
                        <select id="pfGoal" style="width: 55%; padding: 6px 10px; border-radius: 6px; border: none; color: #111; background-color: #fff;">
                            <option value="" style="color: #111; background-color: #fff;" ${!user.goal ? "selected" : ""}>-- Chọn mục tiêu --</option>
                            <option value="Tăng cơ" style="color: #111; background-color: #fff;" ${user.goal === "Tăng cơ" ? "selected" : ""}>Tăng cơ</option>
                            <option value="Giảm mỡ" style="color: #111; background-color: #fff;" ${user.goal === "Giảm mỡ" ? "selected" : ""}>Giảm mỡ</option>
                            <option value="Duy trì sức khỏe" style="color: #111; background-color: #fff;" ${user.goal === "Duy trì sức khỏe" ? "selected" : ""}>Duy trì sức khỏe</option>
                        </select>
                    </div>
                    <div style="margin-top: 6px; padding-top: 10px; border-top: 1px solid rgba(255,255,255,0.2); text-align: center;">
                        <strong>BMI hiện tại:</strong> <span id="bmiValue">${calculateBMI(user.height, user.weight)}</span>
                    </div>
                </div>

                <div style="display: flex; gap: 12px; justify-content: center;">
                    <button class="btn" id="saveProfileBtn" style="background-color: #2e7d32; color: #fff; padding: 10px 22px;">Save Profile</button>
                    <button class="btn" id="logoutBtn" style="background-color: #d9534f; color: #fff; padding: 10px 22px;">Log Out</button>
                </div>
            </div>
        `;

        // Xử lý nút Save Profile
        document.getElementById("saveProfileBtn").addEventListener("click", async () => {
            const height = parseFloat(document.getElementById("pfHeight").value) || null;
            const weight = parseFloat(document.getElementById("pfWeight").value) || null;
            const age = parseInt(document.getElementById("pfAge").value) || null;
            const goal = document.getElementById("pfGoal").value || null;

            try {
                const saveRes = await fetch(`${API_BASE}/api/user/${userId}`, {
                    method: "PUT",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ height, weight, age, goal })
                });
                const saveData = await saveRes.json();
                if (!saveRes.ok) {
                    alert(saveData.detail || "Lưu thất bại!");
                    return;
                }
                document.getElementById("bmiValue").textContent = calculateBMI(height, weight);
                alert("Đã lưu chỉ số sức khỏe!");
            } catch (err) {
                alert("Không kết nối được tới Back-end!");
                console.error(err);
            }
        });

        // Xử lý nút Log Out
        document.getElementById("logoutBtn").addEventListener("click", () => {
            localStorage.removeItem("user_id");
            localStorage.removeItem("user_email");
            location.reload();
        });
    } catch (err) {
        console.error("Lỗi lấy thông tin user:", err);
    }
}

checkLoginStatus();
