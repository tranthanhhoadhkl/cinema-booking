// Bình luận: lọc, ẩn / hiện, xóa
const filter = document.getElementById("filter");
let page = 1;

async function load() {
  const qs = new URLSearchParams({ page, page_size: 15 });
  ["q", "movie_id", "status", "rating"].forEach((k) => filter[k].value && qs.set(k, filter[k].value.trim()));
  const data = await adminApi("/api/admin/comments?" + qs);
  document.getElementById("rows").innerHTML = data.items.map((c) => `
    <tr>
      <td>${esc(c.movie_title)}</td>
      <td>${esc(c.author_name)}</td>
      <td class="num">${c.rating}</td>
      <td style="white-space:pre-line">${esc(c.content)}</td>
      <td>${c.status === "visible" ? '<span class="badge badge-ok">Hiển thị</span>' : '<span class="badge">Đã ẩn</span>'}</td>
      <td class="small">${fmtTime(c.created_at)} ${fmtDate(c.created_at)}</td>
      <td class="actions">
        <button class="btn btn-outline" data-toggle="${c.id}" data-status="${c.status === "visible" ? "hidden" : "visible"}">${c.status === "visible" ? "Ẩn" : "Hiện"}</button>
        ${isAdminRole() ? `<button class="btn btn-danger" data-del="${c.id}">Xóa</button>` : ""}
      </td>
    </tr>`).join("") || '<tr><td colspan="7" class="empty">Không có bình luận phù hợp</td></tr>';
  document.getElementById("count").textContent = `${data.total} bình luận`;
  renderPagination(document.getElementById("pages"), data.page, data.total_pages, (p) => { page = p; load(); });
  document.querySelectorAll("[data-toggle]").forEach((b) => b.addEventListener("click", async () => {
    try {
      await adminApi(`/api/admin/comments/${b.dataset.toggle}`, { method: "PUT", body: { status: b.dataset.status } });
      load();
    } catch (e) { showAlert(document.getElementById("msg"), e.message); }
  }));
  document.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
    if (!b.dataset.confirm) { b.dataset.confirm = 1; b.textContent = "Xác nhận xóa"; return; }
    try {
      await adminApi(`/api/admin/comments/${b.dataset.del}`, { method: "DELETE" });
      showAlert(document.getElementById("msg"), "Đã xóa bình luận.", "success");
      load();
    } catch (e) { showAlert(document.getElementById("msg"), e.message); }
  }));
}

filter.addEventListener("submit", (ev) => { ev.preventDefault(); page = 1; load(); });
fillMovieSelect(filter.movie_id).then(load).catch((e) => showAlert(document.getElementById("msg"), e.message));
