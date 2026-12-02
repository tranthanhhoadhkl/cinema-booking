// Quản lý suất chiếu: lọc, thêm, sửa, xóa, kiểm tra trùng lịch (ở server)
const filter = document.getElementById("filter");
const dlg = document.getElementById("dlg");
const form = document.getElementById("st-form");
let page = 1;
let editingId = null;
let cache = [];

async function init() {
  await fillMovieSelect(filter.movie_id);
  form.movie_id.innerHTML = filter.movie_id.innerHTML.replace("Tất cả phim", "Chọn phim");
  const rooms = await adminApi("/api/admin/rooms");
  const opts = rooms.map((r) => `<option value="${esc(r.code)}">${esc(r.name)} (${r.seat_count} ghế)</option>`).join("");
  filter.room.innerHTML += opts;
  form.room_code.innerHTML = opts;
  filter.when.value = "upcoming";
  await load();
}

async function load() {
  const qs = new URLSearchParams({ page, page_size: 15, when: filter.when.value });
  ["movie_id", "room", "date"].forEach((k) => filter[k].value && qs.set(k, filter[k].value));
  const data = await adminApi("/api/admin/showtimes?" + qs);
  cache = data.items;
  document.getElementById("rows").innerHTML = data.items.map((s) => `
    <tr>
      <td class="muted">${s.id}</td>
      <td><strong>${esc(s.movie_title)}</strong></td>
      <td>${esc(s.room_code)}</td>
      <td>${fmtTime(s.start_time)} <span class="muted">${fmtDate(s.start_time)}</span></td>
      <td>${fmtTime(s.end_time)}</td>
      <td class="num">${s.sold_seats} / ${s.capacity}</td>
      <td>${s.started ? '<span class="badge">Đã chiếu</span>' : '<span class="badge badge-ok">Sắp chiếu</span>'}</td>
      <td class="actions">
        ${!s.started && s.sold_seats === 0 ? `<button class="btn btn-outline" data-edit="${s.id}">Sửa</button>` : ""}
        ${isAdminRole() && s.booking_count === 0 ? `<button class="btn btn-danger" data-del="${s.id}">Xóa</button>` : ""}
      </td>
    </tr>`).join("") || '<tr><td colspan="8" class="empty">Không có suất chiếu phù hợp</td></tr>';
  document.getElementById("count").textContent = `${data.total} suất chiếu`;
  renderPagination(document.getElementById("pages"), data.page, data.total_pages, (p) => { page = p; load(); });
  document.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () => openForm(Number(b.dataset.edit))));
  document.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", () => remove(Number(b.dataset.del), b)));
}

function openForm(id = null) {
  editingId = id;
  form.reset();
  showAlert(document.getElementById("form-msg"), "");
  document.getElementById("dlg-title").textContent = id ? `Sửa suất chiếu #${id}` : "Thêm suất chiếu";
  if (id) {
    const s = cache.find((x) => x.id === id);
    form.movie_id.value = s.movie_id;
    form.room_code.value = s.room_code;
    form.start_time.value = s.start_time.slice(0, 16);  // "2026-12-10T19:30"
  }
  dlg.showModal();
}

form.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const body = { movie_id: Number(form.movie_id.value), room_code: form.room_code.value, start_time: form.start_time.value };
  try {
    if (editingId) await adminApi(`/api/admin/showtimes/${editingId}`, { method: "PUT", body });
    else await adminApi("/api/admin/showtimes", { method: "POST", body });
    dlg.close();
    showAlert(document.getElementById("msg"), editingId ? "Đã cập nhật suất chiếu." : "Đã thêm suất chiếu.", "success");
    load();
  } catch (e) {
    showAlert(document.getElementById("form-msg"), e.message);
  }
});

async function remove(id, btn) {
  if (!btn.dataset.confirm) { btn.dataset.confirm = 1; btn.textContent = "Xác nhận xóa"; return; }
  try {
    await adminApi(`/api/admin/showtimes/${id}`, { method: "DELETE" });
    showAlert(document.getElementById("msg"), "Đã xóa suất chiếu.", "success");
    load();
  } catch (e) {
    showAlert(document.getElementById("msg"), e.message);
  }
}

dlg.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => dlg.close()));
document.getElementById("add").addEventListener("click", () => openForm());
filter.addEventListener("submit", (ev) => { ev.preventDefault(); page = 1; load(); });
init().catch((e) => showAlert(document.getElementById("msg"), e.message));
