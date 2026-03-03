const OD = {
  async request(path, options = {}) {
    const finalOptions = { ...options };
    if (finalOptions.body && !(finalOptions.body instanceof FormData)) {
      finalOptions.headers = {
        "Content-Type": "application/json",
        ...(finalOptions.headers || {}),
      };
      finalOptions.body = JSON.stringify(finalOptions.body);
    }

    const resp = await fetch(path, finalOptions);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.error || `请求失败: ${resp.status}`);
    }
    return data;
  },

  setMessage(id, text, type = "ok") {
    const box = document.getElementById(id);
    if (!box) return;
    box.textContent = text;
    box.className = `message ${type} show`;
  },

  clearMessage(id) {
    const box = document.getElementById(id);
    if (!box) return;
    box.textContent = "";
    box.className = "message";
  },

  formatTime(value) {
    if (!value) return "-";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return value;
    return date.toLocaleString("zh-CN", { hour12: false });
  },

  escapeHtml(value) {
    if (value == null) return "";
    return String(value)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  },
};

(function setActiveNav() {
  const current = window.location.pathname.split("/").pop() || "index.html";
  document.querySelectorAll(".nav-links a").forEach((item) => {
    if (item.getAttribute("href") === current) {
      item.classList.add("active");
    }
  });
})();
