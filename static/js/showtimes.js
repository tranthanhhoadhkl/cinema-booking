// Lịch chiếu: chọn ngày, danh sách suất sắp xếp theo giờ, nhóm theo phim
const movieId = param("movie_id");
let currentDate = param("date");

async function load() {
  const qs = new URLSearchParams();
  if (movieId) qs.set("movie_id", movieId);
  try {
    // Lần đầu: lấy danh sách ngày có suất chiếu
    const first = await api("/api/showtimes?" + qs.toString());
    if (!first.dates.length) {
      document.getElementById("list").innerHTML = '<div class="card empty">Hiện chưa có suất chiếu nào.</div>';
      return;
    }
    if (!currentDate || !first.dates.includes(currentDate)) currentDate = first.dates[0];
    if (movieId && first.items[0]) {
      document.getElementById("title").textContent = "Lịch chiếu: " + first.items[0].movie_title;
      document.getElementById("crumb").innerHTML =
        `<a href="movies.html">Phim</a> / <a href="movie.html?id=${movieId}">${esc(first.items[0].movie_title)}</a> / Lịch chiếu`;
    }
    renderDates(first.dates);
    await loadDay();
  } catch (e) {
    showAlert(document.getElementById("msg"), e.message);
  }
}

function renderDates(dates) {
  const el = document.getElementById("dates");
  el.innerHTML = dates.map((d) => {
    const p = parts(d + "T00:00");
    return `<button class="date-tab ${d === currentDate ? "active" : ""}" data-d="${d}"><span>${WEEKDAYS[p.weekday]}</span><strong>${pad(p.day)}/${pad(p.m)}</strong></button>`;
  }).join("");
  el.querySelectorAll(".date-tab").forEach((b) => b.addEventListener("click", () => {
    currentDate = b.dataset.d;
    el.querySelectorAll(".date-tab").forEach((x) => x.classList.toggle("active", x === b));
    loadDay();
  }));
}

async function loadDay() {
  const qs = new URLSearchParams({ date: currentDate });
  if (movieId) qs.set("movie_id", movieId);
  history.replaceState(null, "", "?" + qs.toString());
  const data = await api("/api/showtimes?" + qs.toString());
  // Nhóm theo phim, giữ thứ tự giờ chiếu tăng dần (server đã sắp xếp)
  const groups = new Map();
  data.items.forEach((s) => {
    if (!groups.has(s.movie_id)) groups.set(s.movie_id, { title: s.movie_title, duration: s.duration, items: [] });
    groups.get(s.movie_id).items.push(s);
  });
  const list = document.getElementById("list");
  if (!groups.size) { list.innerHTML = '<div class="card empty">Không có suất chiếu trong ngày này.</div>'; return; }
  list.innerHTML = [...groups.entries()].map(([id, g]) => `
    <div class="card showtime-group"><div class="card-body">
      <h3><a href="movie.html?id=${id}">${esc(g.title)}</a> <span class="muted small">${g.duration} phút</span></h3>
      <div class="showtime-list">
        ${g.items.map((s) => `
          <a class="showtime ${s.started || s.available_seats <= 0 ? "disabled" : ""}" href="seats.html?showtime_id=${s.id}">
            <strong>${fmtTime(s.start_time)}</strong>
            <span>Phòng ${esc(s.room_code)} · Kết thúc ${fmtTime(s.end_time)}</span>
            <span>${s.started ? "Đã bắt đầu" : s.available_seats <= 0 ? "Hết ghế" : "Còn " + s.available_seats + " ghế"}</span>
          </a>`).join("")}
      </div>
    </div></div>`).join("");
}

load();
