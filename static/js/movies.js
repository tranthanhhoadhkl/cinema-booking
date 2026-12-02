// Danh sách phim: tìm kiếm, lọc thể loại, phân trang phía server
const form = document.getElementById("filter");
const state = { q: param("q") || "", genre: param("genre") || "", page: Number(param("page")) || 1 };

async function loadGenres() {
  const genres = await api("/api/genres");
  form.genre.innerHTML += genres.map((g) => `<option value="${esc(g)}">${esc(g)}</option>`).join("");
  form.genre.value = state.genre;
}

async function loadMovies() {
  const query = new URLSearchParams({ q: state.q, genre: state.genre, page: state.page, page_size: 8 });
  history.replaceState(null, "", "?" + query.toString());
  const list = document.getElementById("movies");
  try {
    const data = await api("/api/movies?" + query.toString());
    list.innerHTML = data.items.map(movieCard).join("") || '<div class="empty" style="grid-column:1/-1">Không tìm thấy phim phù hợp.</div>';
    document.getElementById("result-count").textContent = `Tìm thấy ${data.total} phim`;
    renderPagination(document.getElementById("pagination"), data.page, data.total_pages, (p) => {
      state.page = p;
      loadMovies();
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  } catch (e) {
    showAlert(document.getElementById("msg"), e.message);
  }
}

form.q.value = state.q;
form.addEventListener("submit", (ev) => {
  ev.preventDefault();
  state.q = form.q.value.trim();
  state.genre = form.genre.value;
  state.page = 1;
  loadMovies();
});
form.genre.addEventListener("change", () => form.requestSubmit());
loadGenres().catch(() => {});
loadMovies();
