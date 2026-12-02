// Chi tiết phim + đánh giá + bình luận
const movieId = Number(param("id"));
let rating = 0;
let commentPage = 1;

async function loadMovie() {
  try {
    const m = await api(`/api/movies/${movieId}`);
    document.title = m.title + " - Chi tiết phim";
    document.getElementById("crumb").textContent = m.title;
    document.getElementById("detail").innerHTML = `
      <div class="movie-detail">
        <div class="poster">${posterImg(m)}</div>
        <div>
          <span class="badge badge-brand">${esc(m.genre)}</span>
          <h1 style="margin-top:10px">${esc(m.title)}</h1>
          <div>${stars(m.avg_rating, m.rating_count)}</div>
          <div class="facts">
            <div><span>Thời lượng</span><strong>${fmtDuration(m.duration)}</strong></div>
            <div><span>Thể loại</span><strong>${esc(m.genre)}</strong></div>
            <div><span>Suất gần nhất</span><strong>${m.next_showtime ? fmtTime(m.next_showtime) + " " + fmtDate(m.next_showtime) : "Chưa có"}</strong></div>
          </div>
          <h3>Nội dung</h3>
          <p class="muted" style="max-width:720px">${esc(m.description)}</p>
          <div class="toolbar" style="margin-top:20px">
            <a class="btn btn-primary btn-lg" href="showtimes.html?movie_id=${m.id}">Chọn suất chiếu</a>
            <a class="btn btn-outline btn-lg" href="movies.html">Xem phim khác</a>
          </div>
        </div>
      </div>`;
  } catch (e) {
    showAlert(document.getElementById("msg"), e.message);
  }
}

async function loadComments() {
  const data = await api(`/api/movies/${movieId}/comments?page=${commentPage}&page_size=5`);
  const max = Math.max(1, ...Object.values(data.distribution));
  document.getElementById("rating-summary").innerHTML = `
    <div class="score-big">${data.rating_count ? Number(data.avg_rating).toFixed(1) : "-"}<span class="muted" style="font-size:18px"> / 5</span></div>
    <p class="muted">${data.rating_count} lượt đánh giá</p>
    ${[5, 4, 3, 2, 1].map((s) => `
      <div class="dist-row"><span>${s} sao</span><div class="dist-bar"><i style="width:${(data.distribution[s] / max) * 100}%"></i></div><span>${data.distribution[s]}</span></div>`).join("")}`;
  document.getElementById("comments").innerHTML = data.items.length
    ? data.items.map((c) => `
      <div class="comment">
        <div class="comment-head"><strong>${esc(c.author_name)}</strong><span class="rating">${c.rating} / 5 sao</span></div>
        <div class="muted small">${fmtDateTime(c.created_at)}</div>
        <p>${esc(c.content)}</p>
      </div>`).join("")
    : '<div class="empty">Chưa có bình luận. Hãy là người đầu tiên.</div>';
  renderPagination(document.getElementById("comment-pages"), data.page, data.total_pages, (p) => { commentPage = p; loadComments(); });
}

function renderStars() {
  const box = document.getElementById("star-input");
  box.innerHTML = [1, 2, 3, 4, 5].map((s) => `<button type="button" class="${s <= rating ? "on" : ""}" data-s="${s}">${s}</button>`).join("");
  box.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => { rating = Number(b.dataset.s); renderStars(); }));
}

document.getElementById("comment-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const msg = document.getElementById("comment-msg");
  const author_name = document.getElementById("c-name").value.trim();
  const content = document.getElementById("c-content").value.trim();
  // Kiểm tra nhanh ở trình duyệt. Server vẫn kiểm tra lại, vì không được tin dữ liệu từ frontend.
  if (!rating) return showAlert(msg, "Vui lòng chọn số sao từ 1 đến 5");
  if (!author_name || !content) return showAlert(msg, "Vui lòng nhập tên và nội dung bình luận");
  try {
    await api(`/api/movies/${movieId}/comments`, { method: "POST", body: { author_name, rating, content } });
    showAlert(msg, "Cảm ơn bạn đã đánh giá.", "success");
    ev.target.reset();
    rating = 0;
    renderStars();
    commentPage = 1;
    loadComments();
    loadMovie();
  } catch (e) {
    showAlert(msg, e.message);
  }
});

renderStars();
loadMovie();
loadComments().catch((e) => showAlert(document.getElementById("msg"), e.message));
