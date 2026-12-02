// Dashboard: số liệu tổng hợp, biểu đồ doanh thu, phim doanh thu cao
async function loadDashboard() {
  const group = document.getElementById("group").value;
  const d = await adminApi("/api/admin/dashboard?group=" + group);
  const t = d.totals;
  document.getElementById("kpis").innerHTML = `
    <div class="kpi"><span>Tổng doanh thu</span><strong>${money(t.total_revenue)}</strong><small>Chỉ tính vé còn hiệu lực</small></div>
    <div class="kpi"><span>Vé đã bán</span><strong>${t.tickets_sold}</strong><small>${t.seats_sold} ghế</small></div>
    <div class="kpi"><span>Vé đã hủy</span><strong>${t.tickets_cancelled}</strong><small>Không tính vào doanh thu</small></div>
    <div class="kpi"><span>Tỷ lệ lấp đầy</span><strong>${t.occupancy_rate}%</strong><small>${t.seats_sold} / ${t.total_capacity} ghế</small></div>
    <div class="kpi"><span>Tổng số phim</span><strong>${t.total_movies}</strong></div>
    <div class="kpi"><span>Tổng số suất chiếu</span><strong>${t.total_showtimes}</strong><small>${t.upcoming_showtimes} suất sắp chiếu</small></div>`;
  const series = d.revenue_chart.series;
  barChart(document.getElementById("chart"), series.map((s) => ({
    label: group === "day" ? s.period.slice(8, 10) + "/" + s.period.slice(5, 7) : s.period.slice(5, 7) + "/" + s.period.slice(0, 4),
    value: s.revenue,
    tip: `${money(s.revenue)}<br>${s.bookings} vé, ${s.seats} ghế`,
  })), { format: compactMoney, title: "Biểu đồ doanh thu" });
  document.getElementById("top").innerHTML = d.top_movies.map((m) => `
    <tr><td>${esc(m.title)}</td><td class="num">${m.seats}</td><td class="num">${money(m.revenue)}</td></tr>`).join("")
    || '<tr><td colspan="3" class="empty">Chưa có dữ liệu</td></tr>';
}
document.getElementById("group").addEventListener("change", loadDashboard);
loadDashboard().catch((e) => alertTop(e));
function alertTop(e) { document.getElementById("kpis").innerHTML = `<div class="alert alert-error" style="grid-column:1/-1">${esc(e.message)}</div>`; }
