/* =========================================================
   common.js: hàm dùng chung cho mọi trang khách hàng.
   Luồng dữ liệu: trang HTML gọi api() -> fetch gửi request tới FastAPI
   -> FastAPI truy vấn MySQL -> trả JSON -> JavaScript vẽ lại giao diện.
   ========================================================= */

/** Gọi REST API. Nếu server trả lỗi, ném Error với thông báo tiếng Việt từ server. */
async function api(path, options = {}) {
  const init = { method: options.method || "GET", headers: {} };
  if (options.body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(options.body);
  }
  let res;
  try {
    res = await fetch(path, init);
  } catch (e) {
    throw new Error("Không kết nối được máy chủ. Vui lòng kiểm tra mạng.");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const err = new Error((data && data.detail) || "Có lỗi xảy ra (" + res.status + ")");
    err.status = res.status;
    throw err;
  }
  return data;
}

/** Chống chèn mã độc: luôn escape dữ liệu người dùng trước khi đưa vào innerHTML. */
function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function param(name) {
  return new URLSearchParams(location.search).get(name);
}

function money(n) {
  return Number(n || 0).toLocaleString("vi-VN") + " đ";
}

const WEEKDAYS = ["Chủ nhật", "Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy"];

/**
 * Server trả thời gian dạng "2026-12-02T16:30:00+07:00" (giờ Việt Nam).
 * Ta đọc trực tiếp các con số trong chuỗi để hiển thị đúng giờ Việt Nam
 * bất kể máy người xem đặt múi giờ nào.
 */
function parts(iso) {
  const [d, t] = String(iso).split("T");
  const [y, m, day] = d.split("-").map(Number);
  const [hh, mm] = (t || "00:00").split(":");
  const weekday = new Date(Date.UTC(y, m - 1, day)).getUTCDay();
  return { y, m, day, hh, mm, weekday, date: d };
}
const pad = (n) => String(n).padStart(2, "0");
function fmtTime(iso) { const p = parts(iso); return `${p.hh}:${p.mm}`; }
function fmtDate(iso) { const p = parts(iso); return `${pad(p.day)}/${pad(p.m)}/${p.y}`; }
function fmtDateTime(iso) { const p = parts(iso); return `${p.hh}:${p.mm}, ${WEEKDAYS[p.weekday]} ${pad(p.day)}/${pad(p.m)}/${p.y}`; }
function fmtDuration(min) { const h = Math.floor(min / 60), m = min % 60; return h ? `${h} giờ ${m ? m + " phút" : ""}`.trim() : `${m} phút`; }

function stars(avg, count) {
  if (!count) return '<span class="muted small">Chưa có đánh giá</span>';
  return `<span class="rating">${Number(avg).toFixed(1)} / 5</span> <span class="muted small">(${count} đánh giá)</span>`;
}

function posterImg(movie) {
  return movie.poster
    ? `<img src="${esc(movie.poster)}" alt="Poster ${esc(movie.title)}" loading="lazy">`
    : "";
}

function showAlert(el, message, type = "error") {
  el.innerHTML = message ? `<div class="alert alert-${type}">${esc(message)}</div>` : "";
}

/** Vẽ nút phân trang. onPage(page) được gọi khi bấm. */
function renderPagination(el, page, totalPages, onPage) {
  if (totalPages <= 1) { el.innerHTML = ""; return; }
  let html = `<button ${page <= 1 ? "disabled" : ""} data-p="${page - 1}">Trước</button>`;
  for (let i = 1; i <= totalPages; i++) {
    if (i === 1 || i === totalPages || Math.abs(i - page) <= 1) {
      html += `<button class="${i === page ? "active" : ""}" data-p="${i}">${i}</button>`;
    } else if (Math.abs(i - page) === 2) {
      html += `<button disabled>...</button>`;
    }
  }
  html += `<button ${page >= totalPages ? "disabled" : ""} data-p="${page + 1}">Sau</button>`;
  el.innerHTML = html;
  el.querySelectorAll("button[data-p]").forEach((b) => b.addEventListener("click", () => onPage(Number(b.dataset.p))));
}

function movieCard(m) {
  return `
    <article class="movie-card">
      <a class="poster" href="movie.html?id=${m.id}">${posterImg(m)}</a>
      <div class="info">
        <h3><a href="movie.html?id=${m.id}">${esc(m.title)}</a></h3>
        <div class="meta">${esc(m.genre)} · ${m.duration} phút</div>
        <div>${stars(m.avg_rating, m.rating_count)}</div>
        <p class="desc">${esc(m.description)}</p>
        <div class="actions">
          <a class="btn btn-outline" href="movie.html?id=${m.id}">Chi tiết</a>
          <a class="btn btn-primary" href="showtimes.html?movie_id=${m.id}">Đặt vé</a>
        </div>
      </div>
    </article>`;
}

/** Header và footer chung, chèn vào mọi trang. */
function renderLayout(active) {
  const links = [
    ["index", "index.html", "Trang chủ"],
    ["movies", "movies.html", "Phim"],
    ["showtimes", "showtimes.html", "Lịch chiếu"],
    ["lookup", "lookup.html", "Tra cứu vé"],
  ];
  const header = document.getElementById("site-header");
  if (header) {
    header.className = "site-header";
    header.innerHTML = `
      <div class="container">
        <a class="logo" href="index.html">CINEMA <span>BOOKING</span></a>
        <button class="nav-toggle" type="button">Menu</button>
        <nav class="nav">
          ${links.map(([k, href, label]) => `<a href="${href}" class="${k === active ? "active" : ""}">${label}</a>`).join("")}
        </nav>
      </div>`;
    header.querySelector(".nav-toggle").addEventListener("click", () => header.querySelector(".nav").classList.toggle("open"));
  }
  const footer = document.getElementById("site-footer");
  if (footer) {
    footer.className = "site-footer";
    footer.innerHTML = `
      <div class="container">
        <span>Website đặt vé xem phim. Giá vé: ghế thường 80.000 đ, ghế VIP 120.000 đ (hàng E, F).</span>
        <a href="/admin/">Khu vực quản trị</a>
      </div>`;
  }
}
