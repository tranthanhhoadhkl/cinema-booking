// Trang chủ: 8 phim đầu tiên và các suất chiếu còn lại trong hôm nay
(async function () {
  const moviesEl = document.getElementById("movies");
  try {
    const data = await api("/api/movies?page_size=8");
    moviesEl.innerHTML = data.items.map(movieCard).join("") || '<div class="empty">Chưa có phim.</div>';
    document.getElementById("hero-stats").innerHTML = `
      <div><strong>${data.total}</strong><span>phim đang có</span></div>
      <div><strong>2</strong><span>phòng chiếu</span></div>
      <div><strong>5 phút</strong><span>giữ ghế miễn phí</span></div>`;
  } catch (e) {
    moviesEl.innerHTML = `<div class="alert alert-error">${esc(e.message)}</div>`;
  }

  const todayEl = document.getElementById("today");
  try {
    const all = await api("/api/showtimes");
    const items = all.items.filter((s) => !s.started).slice(0, 12);
    if (!items.length) {
      todayEl.innerHTML = '<div class="card empty">Hiện chưa có suất chiếu sắp tới.</div>';
      return;
    }
    document.getElementById("today-label").textContent = "Các suất sắp bắt đầu, sắp xếp theo giờ chiếu.";
    todayEl.innerHTML = `<div class="showtime-list">${items.map((s) => `
      <a class="showtime" href="seats.html?showtime_id=${s.id}">
        <strong>${fmtTime(s.start_time)}</strong>
        <span>${fmtDate(s.start_time)} · ${esc(s.movie_title)}</span>
        <span>Phòng ${esc(s.room_code)} · Còn ${s.available_seats} ghế</span>
      </a>`).join("")}</div>`;
  } catch (e) {
    todayEl.innerHTML = `<div class="alert alert-error">${esc(e.message)}</div>`;
  }
})();
