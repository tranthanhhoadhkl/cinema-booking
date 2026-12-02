// Quản lý phim: danh sách, tìm kiếm, thêm, sửa, xóa, tải poster
const filter = document.getElementById("filter");
const dlg = document.getElementById("dlg");
const form = document.getElementById("movie-form");
let page = 1;
let editingId = null;
let cache = [];

async function load() {
  const qs = new URLSearchParams({ q: filter.q.value.trim(), genre: filter.genre.value, page, page_size: 10 });
  const data = await adminApi("/api/admin/movies?" + qs);
  cache = data.items;
  document.getElementById("rows").innerHTML = data.items.map((m) => `
    <tr>
      <td>${m.poster ? `<img class="thumb" src="${esc(m.poster)}" alt="">` : '<div class="thumb"></div>'}</td>
      <td><strong>${esc(m.title)}</strong><div class="muted small">#${m.id}</div></td>
      <td>${esc(m.genre)}</td>
      <td class="num">${m.duration} phút</td>
      <td class="num">${m.showtime_count}<div class="muted small">${m.upcoming_count} sắp chiếu</div></td>
      <td class="actions">
        <button class="btn btn-outline" data-edit="${m.id}">Sửa</button>
        ${isAdminRole() ? `<button class="btn btn-danger" data-del="${m.id}">Xóa</button>` : ""}
      </td>
    </tr>`).join("") || '<tr><td colspan="6" class="empty">Không có phim phù hợp</td></tr>';
  document.getElementById("count").textContent = `${data.total} phim`;
  renderPagination(document.getElementById("pages"), data.page, data.total_pages, (p) => { page = p; load(); });
  document.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () => openForm(Number(b.dataset.edit))));
  document.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", () => remove(Number(b.dataset.del), b)));
}

async function loadGenres() {
  const genres = await api("/api/genres");
  filter.genre.innerHTML += genres.map((g) => `<option value="${esc(g)}">${esc(g)}</option>`).join("");
}

function openForm(id = null) {
  editingId = id;
  form.reset();
  showAlert(document.getElementById("form-msg"), "");
  document.getElementById("dlg-title").textContent = id ? "Sửa phim" : "Thêm phim";
  if (id) {
    const m = cache.find((x) => x.id === id);
    ["title", "genre", "duration", "description", "poster"].forEach((k) => (form[k].value = m[k] ?? ""));
  }
  dlg.showModal();
}

form.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const msg = document.getElementById("form-msg");
  try {
    // Nếu có chọn file ảnh: tải lên trước, lấy đường dẫn ảnh đưa vào ô poster
    const file = document.getElementById("poster-file").files[0];
    if (file) {
      const fd = new FormData();
      fd.append("file", file);
      const up = await adminApi("/api/admin/uploads/poster", { method: "POST", formData: fd });
      form.poster.value = up.url;
    }
    const body = {
      title: form.title.value, genre: form.genre.value, duration: Number(form.duration.value),
      description: form.description.value, poster: form.poster.value,
    };
    if (editingId) await adminApi(`/api/admin/movies/${editingId}`, { method: "PUT", body });
    else await adminApi("/api/admin/movies", { method: "POST", body });
    dlg.close();
    showAlert(document.getElementById("msg"), editingId ? "Đã cập nhật phim." : "Đã thêm phim mới.", "success");
    load();
  } catch (e) {
    showAlert(msg, e.message);
  }
});

async function remove(id, btn) {
  // Bấm hai lần để xác nhận xóa
  if (!btn.dataset.confirm) { btn.dataset.confirm = 1; btn.textContent = "Xác nhận xóa"; return; }
  try {
    await adminApi(`/api/admin/movies/${id}`, { method: "DELETE" });
    showAlert(document.getElementById("msg"), "Đã xóa phim.", "success");
    load();
  } catch (e) {
    showAlert(document.getElementById("msg"), e.message);
    btn.textContent = "Xóa";
    delete btn.dataset.confirm;
  }
}

dlg.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => dlg.close()));
document.getElementById("add").addEventListener("click", () => openForm());
filter.addEventListener("submit", (ev) => { ev.preventDefault(); page = 1; load(); });
loadGenres().catch(() => {});
load().catch((e) => showAlert(document.getElementById("msg"), e.message));
