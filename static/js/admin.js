/* =========================================================
   admin.js: dùng chung cho mọi trang quản trị.
   - Lưu token đăng nhập trong localStorage
   - adminApi(): gọi API kèm header Authorization: Bearer <token>
   - Bảo vệ trang: chưa đăng nhập thì chuyển về login.html
   - Vẽ sidebar, biểu đồ cột bằng SVG
   Lưu ý: việc bảo vệ THẬT nằm ở server (mọi API /api/admin/* đều kiểm tra
   token). Kiểm tra ở trình duyệt chỉ để chuyển hướng cho tiện.
   ========================================================= */
const TOKEN = "admin_token";
const ADMIN = "admin_info";

function getToken() { return localStorage.getItem(TOKEN); }
function getAdmin() { try { return JSON.parse(localStorage.getItem(ADMIN)) || {}; } catch { return {}; } }
function logout() {
  localStorage.removeItem(TOKEN);
  localStorage.removeItem(ADMIN);
  location.href = "login.html";
}

async function adminApi(path, options = {}) {
  if (!getToken()) throw new Error("Chưa đăng nhập");
  const init = { method: options.method || "GET", headers: { Authorization: "Bearer " + getToken() } };
  if (options.formData) init.body = options.formData;
  else if (options.body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(options.body);
  }
  const res = await fetch(path, init);
  const data = await res.json().catch(() => null);
  if (res.status === 401) { logout(); throw new Error("Phiên đăng nhập đã hết hạn"); }
  if (!res.ok) throw new Error((data && data.detail) || "Có lỗi xảy ra (" + res.status + ")");
  return data;
}

const MENU = [
  ["Tổng quan", [["dashboard", "index.html", "Dashboard"]]],
  ["Vận hành", [["movies", "movies.html", "Quản lý phim"], ["showtimes", "showtimes.html", "Quản lý suất chiếu"],
                ["bookings", "bookings.html", "Vé đã bán"], ["comments", "comments.html", "Bình luận và đánh giá"]]],
  ["Báo cáo", [["revenue", "revenue.html", "Báo cáo doanh thu"], ["occupancy", "occupancy.html", "Tỷ lệ lấp đầy"]]],
];

/** Gọi ở đầu mỗi trang quản trị. Trả về false nếu chưa đăng nhập. */
function adminLayout(active, title) {
  if (!getToken()) { location.href = "login.html"; return false; }
  const admin = getAdmin();
  document.body.classList.add("admin");
  const shell = document.getElementById("shell");
  const content = shell.innerHTML;
  shell.className = "admin-shell";
  shell.innerHTML = `
    <aside class="sidebar" id="sidebar">
      <a class="logo" href="index.html">CINEMA <span style="color:#fb7185">ADMIN</span></a>
      ${MENU.map(([group, items]) => `
        <div class="group">${group}</div>
        ${items.map(([k, href, label]) => `<a href="${href}" class="${k === active ? "active" : ""}">${label}</a>`).join("")}`).join("")}
      <div class="group">Khác</div>
      <a href="/" target="_blank" rel="noopener">Xem trang khách hàng</a>
    </aside>
    <div class="admin-main">
      <div class="topbar">
        <div class="toolbar"><button class="btn btn-outline menu-btn" id="menu-btn">Menu</button><h1>${esc(title)}</h1></div>
        <div class="user">
          <span><strong>${esc(admin.full_name || admin.username || "")}</strong> <span class="badge">${admin.role === "admin" ? "Quản trị viên" : "Nhân viên"}</span></span>
          <button class="btn btn-outline" id="logout" style="height:34px">Đăng xuất</button>
        </div>
      </div>
      <div class="admin-content">${content}</div>
    </div>`;
  document.getElementById("logout").addEventListener("click", logout);
  document.getElementById("menu-btn").addEventListener("click", () => document.getElementById("sidebar").classList.toggle("open"));
  // Xác minh token với server (token sai / hết hạn -> adminApi tự đăng xuất)
  adminApi("/api/admin/me").then((me) => localStorage.setItem(ADMIN, JSON.stringify(me))).catch(() => {});
  return true;
}

function isAdminRole() { return getAdmin().role === "admin"; }

function compactMoney(n) {
  n = Number(n || 0);
  if (n >= 1e9) return (n / 1e9).toFixed(1).replace(".0", "") + " tỷ";
  if (n >= 1e6) return (n / 1e6).toFixed(1).replace(".0", "") + " tr";
  if (n >= 1e3) return Math.round(n / 1e3) + "k";
  return String(n);
}

/**
 * Biểu đồ cột dọc một chuỗi số liệu.
 * data: [{label, value, tip}] ; options.format(value) để hiển thị trục Y.
 */
function barChart(el, data, options = {}) {
  const fmt = options.format || ((v) => v);
  const W = 720, H = 260, L = 56, R = 8, T = 12, B = 34;
  const max = Math.max(1, ...data.map((d) => d.value));
  const nice = niceMax(max);
  const step = (W - L - R) / Math.max(1, data.length);
  const barW = Math.max(2, Math.min(40, step - 2));     // khoảng cách 2px giữa các cột
  const y = (v) => T + (H - T - B) * (1 - v / nice);
  const labelEvery = Math.ceil(data.length / 12);
  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(options.title || "Biểu đồ")}"><g class="grid axis">`;
  for (let i = 0; i <= 4; i++) {
    const v = (nice / 4) * i;
    svg += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${fmt(v)}</text>`;
  }
  svg += `</g><g class="axis">`;
  data.forEach((d, i) => {
    if (i % labelEvery === 0) svg += `<text x="${L + step * i + step / 2}" y="${H - 12}" text-anchor="middle">${esc(d.label)}</text>`;
  });
  svg += `</g><g>`;
  data.forEach((d, i) => {
    const x = L + step * i + (step - barW) / 2, top = y(d.value), h = Math.max(0, H - B - top);
    const r = Math.min(4, barW / 2, h);
    // Cột có góc bo 4px ở đầu, đáy vuông nằm trên trục
    svg += h > 0
      ? `<path class="bar" data-i="${i}" d="M${x},${H - B} V${top + r} Q${x},${top} ${x + r},${top} H${x + barW - r} Q${x + barW},${top} ${x + barW},${top + r} V${H - B} Z"/>`
      : "";
    svg += `<rect class="hit" data-i="${i}" x="${L + step * i}" y="${T}" width="${step}" height="${H - B - T}"/>`;
  });
  svg += `</g></svg><div class="chart-tip"></div>`;
  el.classList.add("chart");
  el.innerHTML = svg;
  const tip = el.querySelector(".chart-tip");
  el.querySelectorAll(".hit").forEach((hit) => {
    hit.addEventListener("mouseenter", () => {
      const d = data[hit.dataset.i];
      el.querySelectorAll(".bar").forEach((b) => b.classList.toggle("dim", b.dataset.i !== hit.dataset.i));
      tip.innerHTML = `<strong>${esc(d.label)}</strong>${d.tip || fmt(d.value)}`;
      const box = el.getBoundingClientRect(), hb = hit.getBoundingClientRect();
      tip.style.left = hb.left - box.left + hb.width / 2 + "px";
      tip.style.top = (y(d.value) / H) * box.height + "px";
      tip.style.opacity = 1;
    });
    hit.addEventListener("mouseleave", () => {
      tip.style.opacity = 0;
      el.querySelectorAll(".bar").forEach((b) => b.classList.remove("dim"));
    });
  });
}

function niceMax(v) {
  const p = Math.pow(10, Math.floor(Math.log10(v)));
  for (const m of [1, 2, 2.5, 5, 10]) if (m * p >= v) return m * p;
  return 10 * p;
}

/** Biểu đồ thanh ngang so sánh phần trăm (ví dụ tỷ lệ lấp đầy giữa các phim). */
function hbarChart(el, rows) {
  el.innerHTML = rows.map((r) => `
    <div style="display:grid;grid-template-columns:minmax(120px,220px) 1fr 64px;gap:12px;align-items:center;margin:8px 0;font-size:14px">
      <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(r.label)}">${esc(r.label)}</span>
      <div class="progress" style="height:14px" title="${esc(r.tip || "")}"><i style="width:${Math.min(100, r.value)}%"></i></div>
      <strong class="num" style="text-align:right">${r.value.toFixed(1)}%</strong>
    </div>`).join("") || '<div class="empty">Không có dữ liệu</div>';
}

function statusBadge(status) {
  return status === "booked" ? '<span class="badge badge-ok">Đã đặt</span>' : '<span class="badge badge-danger">Đã hủy</span>';
}

/** Đổ danh sách phim vào thẻ <select> để lọc. */
async function fillMovieSelect(select, firstLabel = "Tất cả phim") {
  const data = await adminApi("/api/admin/movies?page_size=100");
  select.innerHTML = `<option value="">${firstLabel}</option>` +
    data.items.sort((a, b) => a.title.localeCompare(b.title, "vi")).map((m) => `<option value="${m.id}">${esc(m.title)}</option>`).join("");
}

function todayStr(offsetDays = 0) {
  const d = new Date(Date.now() + 7 * 3600 * 1000 + offsetDays * 86400000); // giờ Việt Nam
  return d.toISOString().slice(0, 10);
}
