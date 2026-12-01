/* Admin dashboard: platform stats, users, driver verification and rides. */
(() => {
  UCAB.guard();
  const content = document.getElementById("content");
  const { esc, money } = UCAB;
  let tab = "overview";

  const stat = (value, label, color) => `
    <div class="col-6 col-md-4"><div class="glass p-4">
      <div class="stat-value" style="color:${color}">${value}</div><div class="stat-label">${label}</div>
    </div></div>`;

  async function overview() {
    const s = await UCAB.api("/admin/stats/");
    content.innerHTML = `<div class="row g-3">
      ${stat(s.total_users, "Total Users", "var(--primary-light)")}
      ${stat(s.total_drivers, "Total Drivers", "var(--secondary)")}
      ${stat(s.active_rides, "Active Rides", "var(--success)")}
      ${stat(s.completed_rides, "Completed Rides", "var(--primary-light)")}
      ${stat(money(s.total_revenue), "Total Revenue", "var(--warning)")}
      ${stat(s.pending_verifications, "Pending Verifications", "var(--accent)")}
    </div>`;
  }

  async function users(q = "") {
    const data = await UCAB.api(`/admin/users/?page_size=50${q ? `&q=${encodeURIComponent(q)}` : ""}`);
    content.innerHTML = `
      <input class="form-control mb-3" id="search" placeholder="Search name, email or phone" value="${esc(q)}">
      <div class="glass p-2 table-responsive"><table class="table table-ucab table-hover mb-0">
        <thead><tr><th>Name</th><th>Email</th><th>Phone</th><th>Role</th><th>Wallet</th><th>Joined</th></tr></thead>
        <tbody>${data.results.map((u) => `<tr><td>${esc(u.name)}</td><td>${esc(u.email)}</td><td>${esc(u.phone)}</td>
          <td>${esc(u.role)}</td><td>${money(u.wallet_balance)}</td><td>${new Date(u.date_joined).toLocaleDateString("en-IN")}</td></tr>`).join("")
          || `<tr><td colspan="6" class="text-center text-2">No users found</td></tr>`}</tbody>
      </table></div>`;
    let t;
    const input = document.getElementById("search");
    input.oninput = () => { clearTimeout(t); t = setTimeout(() => users(input.value.trim()).then(() => {
      const el = document.getElementById("search"); el.focus(); el.setSelectionRange(el.value.length, el.value.length);
    }), 400); };
  }

  async function drivers() {
    const data = await UCAB.api("/admin/drivers/?page_size=50");
    content.innerHTML = `<div class="glass p-2 table-responsive"><table class="table table-ucab table-hover mb-0 align-middle">
      <thead><tr><th>Driver</th><th>Vehicle</th><th>Licence</th><th>Rating</th><th>Rides</th><th>Status</th><th></th></tr></thead>
      <tbody>${data.results.map((d) => `<tr>
        <td>${esc(d.name)}<div class="small text-2">${esc(d.email)}</div></td>
        <td>${UCAB.VEHICLE_ICON[d.vehicle_type] || ""} ${esc(d.vehicle_name)}<div class="small text-2">${esc(d.vehicle_number)} · ${esc(d.vehicle_color)}</div></td>
        <td>${esc(d.licence_number)}</td><td>⭐ ${esc(d.rating)}</td><td>${d.total_rides}</td>
        <td>${d.is_verified ? '<span class="badge-status st-completed">Verified</span>' : '<span class="badge-status st-requested">Pending</span>'}</td>
        <td class="text-end">${d.is_verified
          ? `<button class="btn btn-danger-ucab btn-sm" data-id="${d.id}" data-action="reject">Revoke</button>`
          : `<button class="btn btn-ucab btn-sm" data-id="${d.id}" data-action="verify">Verify</button>`}</td>
      </tr>`).join("") || `<tr><td colspan="7" class="text-center text-2">No drivers yet</td></tr>`}</tbody>
    </table></div>`;
    content.querySelectorAll("[data-action]").forEach((b) => b.onclick = () => UCAB.withButton(b, async () => {
      await UCAB.api(`/admin/drivers/${b.dataset.id}/verify/`, { method: "PUT", body: { action: b.dataset.action } });
      UCAB.toast(b.dataset.action === "verify" ? "Driver verified." : "Verification revoked.", "success");
      await drivers();
    }));
  }

  async function rides(status = "") {
    const data = await UCAB.api(`/admin/rides/?page_size=50${status ? `&status=${status}` : ""}`);
    const opts = [["", "All"], ["requested,accepted,in_progress", "Active"], ["completed", "Completed"], ["cancelled", "Cancelled"]];
    content.innerHTML = `
      <div class="seg mb-3" id="rfilter" style="max-width:480px">${opts.map(([v, l]) =>
        `<button data-s="${v}" class="${v === status ? "active" : ""}">${l}</button>`).join("")}</div>
      <div class="glass p-2 table-responsive"><table class="table table-ucab table-hover mb-0 align-middle">
        <thead><tr><th>#</th><th>Passenger</th><th>Driver</th><th>Route</th><th>Fare</th><th>Status</th><th>Date</th></tr></thead>
        <tbody>${data.results.map((r) => `<tr>
          <td>${r.id}</td><td>${esc(r.passenger.name)}</td><td>${r.driver ? esc(r.driver.name) : "—"}</td>
          <td class="small">${esc(r.pickup_address.split(",")[0])} → ${esc(r.drop_address.split(",")[0])}</td>
          <td>${money(r.fare)}</td><td>${UCAB.statusBadge(r.status)}</td><td class="small">${UCAB.dateTime(r.created_at)}</td>
        </tr>`).join("") || `<tr><td colspan="7" class="text-center text-2">No rides</td></tr>`}</tbody>
      </table></div>`;
    content.querySelectorAll("#rfilter button").forEach((b) => b.onclick = () => rides(b.dataset.s).catch(fail));
  }

  const fail = (e) => UCAB.toast(e.message, "error");
  const VIEWS = { overview, users, drivers, rides };

  function show(name) {
    tab = name;
    document.querySelectorAll("[data-tab]").forEach((el) => el.classList.toggle("active", el.dataset.tab === name));
    content.innerHTML = `<div class="spinner-ucab"></div>`;
    VIEWS[name]().catch(fail);
  }
  document.querySelectorAll("[data-tab]").forEach((el) => el.onclick = (e) => { e.preventDefault(); show(el.dataset.tab); });
  show(tab);
})();
