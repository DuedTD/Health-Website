const API_BASE =
    window.location.protocol === "file:" || window.location.port === "5500"
        ? "http://127.0.0.1:8000"
        : window.location.origin;
const API_URL = `${API_BASE}/api/food-vision`;
const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_SIZE_BYTES = 10 * 1024 * 1024;

const dropzone = document.getElementById("dropzone");
const imageInput = document.getElementById("imageInput");
const dropPlaceholder = document.getElementById("dropPlaceholder");
const previewImg = document.getElementById("previewImg");
const fileMeta = document.getElementById("fileMeta");
const fileNameEl = document.getElementById("fileName");
const clearImgBtn = document.getElementById("clearImgBtn");
const questionInput = document.getElementById("questionInput");
const analyzeBtn = document.getElementById("analyzeBtn");
const resultBody = document.getElementById("resultBody");
const statusBadge = document.getElementById("statusBadge");

let selectedImageBase64 = null;
let selectedMimeType = null;

function resetImage() {
    selectedImageBase64 = null;
    selectedMimeType = null;
    imageInput.value = "";
    previewImg.src = "";
    previewImg.classList.add("hidden");
    dropPlaceholder.classList.remove("hidden");
    fileMeta.classList.add("hidden");
    analyzeBtn.disabled = true;
    statusBadge.textContent = "Chờ ảnh";
}

function handleFile(file) {
    if (!file) return;

    if (!ALLOWED_TYPES.includes(file.type)) {
        alert("Chỉ hỗ trợ ảnh định dạng JPG, PNG hoặc WebP!");
        return;
    }

    if (file.size > MAX_SIZE_BYTES) {
        alert("Ảnh vượt quá giới hạn 10 MB!");
        return;
    }

    const reader = new FileReader();
    reader.onload = () => {
        const dataUrl = reader.result;
        selectedImageBase64 = dataUrl;
        selectedMimeType = file.type;

        previewImg.src = dataUrl;
        previewImg.classList.remove("hidden");
        dropPlaceholder.classList.add("hidden");

        const sizeKb = (file.size / 1024).toFixed(1);
        fileNameEl.textContent = `${file.name} (${sizeKb} KB)`;
        fileMeta.classList.remove("hidden");

        analyzeBtn.disabled = false;
        statusBadge.textContent = "Sẵn sàng phân tích";
    };
    reader.readAsDataURL(file);
}

imageInput.addEventListener("change", (e) => {
    handleFile(e.target.files[0]);
});

clearImgBtn.addEventListener("click", () => {
    resetImage();
    imageInput.click();
});

// Hỗ trợ kéo thả ảnh vào khung dropzone
["dragenter", "dragover"].forEach((evtName) => {
    dropzone.addEventListener(evtName, (e) => {
        e.preventDefault();
        dropzone.classList.add("dragover");
    });
});

["dragleave", "drop"].forEach((evtName) => {
    dropzone.addEventListener(evtName, (e) => {
        e.preventDefault();
        dropzone.classList.remove("dragover");
    });
});

dropzone.addEventListener("drop", (e) => {
    const file = e.dataTransfer?.files?.[0];
    if (file) handleFile(file);
});

// Các nút gợi ý câu hỏi nhanh
document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => {
        questionInput.value = chip.dataset.q || "";
        questionInput.focus();
    });
});

// Gửi ảnh + câu hỏi lên FastAPI /api/food-vision
async function analyzeImage() {
    if (!selectedImageBase64 || !selectedMimeType) return;

    const originalText = analyzeBtn.textContent;
    analyzeBtn.disabled = true;
    analyzeBtn.textContent = "Đang phân tích bằng Gemini AI...";
    statusBadge.textContent = "Đang xử lý...";
    resultBody.textContent = "Gemini AI đang quan sát hình ảnh và phân tích, vui lòng đợi vài giây...";

    try {
        const res = await fetch(API_URL, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                image_base64: selectedImageBase64,
                mime_type: selectedMimeType,
                question: questionInput.value.trim() || null
            })
        });

        const data = await res.json();
        if (!res.ok) {
            statusBadge.textContent = "Lỗi";
            resultBody.textContent = data.detail || `Server báo lỗi (${res.status}).`;
            return;
        }

        statusBadge.textContent = "Hoàn tất (Gemini AI)";
        // Dùng textContent để chống XSS
        resultBody.textContent = data.message || JSON.stringify(data, null, 2);
    } catch (err) {
        statusBadge.textContent = "Mất kết nối";
        resultBody.textContent = "Không kết nối được tới Back-end! Kiểm tra lại server uvicorn nhé.";
        console.error(err);
    } finally {
        analyzeBtn.disabled = false;
        analyzeBtn.textContent = originalText;
    }
}

analyzeBtn.addEventListener("click", analyzeImage);
