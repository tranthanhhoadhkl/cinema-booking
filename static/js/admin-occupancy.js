// Báo cáo tỷ lệ lấp đầy theo phim / suất chiếu / ngày
const filter = document.getElementById("filter");

const COLUMNS = {
  movie: ["Phim", "Số suất"],
  showtime: ["Suất chiếu", "Phòng"],
  date: ["Ngày chiếu", "Số suất"],
};

async function load() {
  const qs = new URLSearchParams({ group: filter.group.value });
  ["from", "to", "movie_id"].forEach((k) => filter[k].value && qs.set(k, filter[k].value));
  try {
    const r = await adminApi("/api/admin/reports/occupancy?" + qs);
    showAlert(document.getElementById("msg"), "");
    const s = r.summary;
    document.getElementById("kpis").innerHTML = `
      <div class="kpi"><span>Tổng ghế có thể bán</span><strong>${s.capacity}</strong></div>
      <div class="kpi"><span>Ghế đã bán</span><strong>${s.sold}</strong></div>
      <div class="kpi"><span>Ghế còn trống</span><strong>${s.empty}</strong></div>
      <div class="kpi"><span>Tỷ lệ lấp đầy</span><strong>${s.occupancy_rate}%</strong></div>`;

    // Biểu đồ so sánh giữa các phim: luôn lấy theo phim với cùng khoảng thời gian
    const byMovie = r.group === "movie" ? r : await adminApi("/api/admin/reports/occupancy?" + new URLSearchParams({ ...Object.fromEntries(qs), group: "movie" }));
    hbarChart(document.getElementById("chart"), byMovie.rows.map((m) => ({
      label: m.movie_title, value: m.occupancy_rate, tip: `${m.sold} / ${m.capacity} ghế`,
    })));

    const [c1, c2] = COLUMNS[r.group];
    document.getElementById("table-title").textContent = "Chi tiết theo " + { movie: "phim", showtime: "suất chiếu", date: "ngày" }[r.group];
    document.getElementById("thead").innerHTML =
      `<tr><th>${c1}</th><th>${c2}</th><th class="num">Tổng ghế</th><th class="num">Đã bán</th><th class="num">Còn trống</th><th>Tỷ lệ lấp đầy</th></tr>`;
    document.getElementById("rows").innerHTML = r.rows.map((row) => {
      const first = r.group === "movie" ? esc(row.movie_title)
        : r.group === "date" ? fmtDate(row.show_date + "T00:00")
        : `${esc(row.movie_title)}<div class="muted small">${fmtTime(row.start_time)} ${fmtDate(row.start_time)}</div>`;
      const second = r.group === "showtime" ? esc(row.room_code) : row.showtimes;
      return `<tr><td>${first}</td><td>${second}</td><td class="num">${row.capacity}</td><td class="num">${row.sold}</td><td class="num">${row.empty}</td>
        <td><div style="display:flex;align-items:center;gap:10px"><div class="progress" style="flex:1"><i style="width:${row.occupancy_rate}%"></i></div><strong class="num">${Number(row.occupancy_rate).toFixed(1)}%</strong></div></td></tr>`;
    }).join("") || '<tr><td colspan="6" class="empty">Không có dữ liệu</td></tr>';
  } catch (e) {
    showAlert(document.getElementById("msg"), e.message);
  }
}

filter.addEventListener("submit", (ev) => { ev.preventDefault(); load(); });
fillMovieSelect(filter.movie_id).then(load).catch((e) => showAlert(document.getElementById("msg"), e.message));
