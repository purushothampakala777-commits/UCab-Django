/* Driver dashboard: availability toggle, stats and live ride requests. */
(() => {
  UCAB.guard();
  const $ = (id) => document.getElementById(id);
  let driver = null, requests = [], socket = null, watchId = null, lastSent = 0;
  const hidden = new Set();

  function renderStats(s) {
    driver = s.driver;
    $("s-today").textContent = UCAB.money(s.today_earnings);
    $("s-rides").textContent = s.total_rides;
    $("s-rating").textContent = Number(s.rating).toFixed(1);
    $("s-total").textContent = UCAB.money(s.total_earnings);
    $("avail").checked = driver.is_available;
    $("avail").disabled = !driver.is_verified;
    $("avail-text").innerHTML = !driver.is_verified
      ? `<span style="color:var(--warning)">⏳ Awaiting admin verification</span>`
      : driver.is_available
        ? `<span style="color:var(--success)">● Online — ready for rides</span>`
        : `<span>○ Offline</span>`;
    $("notice").innerHTML = s.active_ride_id
      ? `<div class="glass p-3 mb-4 d-flex justify-content-between align-items-center" style="border-color:var(--primary)">
           <span>🚕 You have an active ride.</span>
           <a class="btn btn-ucab btn-sm" href="/driver/rides/${s.active_ride_id}/">Open ride</a></div>`
      : !driver.is_verified
        ? `<div class="glass p-3 mb-4">Your driver account (${UCAB.esc(driver.vehicle_number)}) is waiting for an administrator to verify it. You can go online once it is approved.</div>`
        : "";
  }

  function renderRequests() {
    const box = $("requests");
    if (!driver || !driver.is_verified) { box.innerHTML = ""; return; }
    if (!driver.is_available) {
      box.innerHTML = `<div class="glass empty">Go online to start receiving ride requests.</div>`;
      return;
    }
    const visible = requests.filter((r) => !hidden.has(r.id));
    box.innerHTML = visible.length ? visible.map((r) => `
      <div class="glass glass-hover p-3 mb-3">
        <div class="d-flex justify-content-between mb-2">
          <strong>${UCAB.VEHICLE_ICON[r.vehicle_type] || ""} ${UCAB.esc(r.passenger_name)}</strong>
          <strong style="color:var(--success)">${UCAB.money(r.fare)}</strong>
        </div>
        <div class="small"><span class="dot-pick me-2"></span>${UCAB.esc(UCAB.shortAddr(r.pickup_address))}</div>
        <div class="small mb-2"><span class="dot-drop me-2"></span>${UCAB.esc(UCAB.shortAddr(r.drop_address))}</div>
        <div class="d-flex justify-content-between align-items-center">
          <small class="text-2">${UCAB.esc(r.distance_km)} km · ~${r.duration_min} min · ${UCAB.esc(r.payment_method)}</small>
          <div class="d-flex gap-2">
            <button class="btn btn-danger-ucab btn-sm" data-reject="${r.id}">Reject</button>
            <button class="btn btn-ucab btn-sm" data-accept="${r.id}">Accept</button>
          </div>
        </div>
      </div>`).join("")
      : `<div class="glass empty"><div class="spinner-ucab"></div>Waiting for ride requests…</div>`;
    box.querySelectorAll("[data-reject]").forEach((b) => b.onclick = () => {
      hidden.add(Number(b.dataset.reject)); renderRequests();
    });
    box.querySelectorAll("[data-accept]").forEach((b) => b.onclick = () => UCAB.withButton(b, async () => {
      const ride = await UCAB.api(`/rides/${b.dataset.accept}/accept/`, { method: "PUT" });
      location.href = `/driver/rides/${ride.id}/`;
    }));
  }

  async function loadRequests() {
    requests = driver && driver.is_verified && driver.is_available ? await UCAB.api("/rides/available/") : [];
    renderRequests();
  }

  // share position while online so passengers can see nearby drivers
  function trackLocation(on) {
    if (!navigator.geolocation) return;
    if (on && watchId === null) {
      watchId = navigator.geolocation.watchPosition((pos) => {
        if (Date.now() - lastSent < 30000) return;
        lastSent = Date.now();
        UCAB.api("/drivers/location/", { method: "PUT", body: { lat: pos.coords.latitude, lng: pos.coords.longitude } }).catch(() => {});
      }, () => {}, { enableHighAccuracy: true });
    } else if (!on && watchId !== null) {
      navigator.geolocation.clearWatch(watchId); watchId = null;
    }
  }

  function connect() {
    if (socket || !driver.is_verified) return;
    socket = UCAB.socket("/ws/drivers/", (type, data) => {
      if (type === "new_ride_request" && !requests.some((r) => r.id === data.id)) {
        requests.unshift(data);
        if (driver.is_available) UCAB.toast(`New ride request: ${data.pickup_address.split(",")[0]} → ${data.drop_address.split(",")[0]}`, "success");
        renderRequests();
      } else if (type === "request_removed") {
        requests = requests.filter((r) => r.id !== data.ride_id);
        renderRequests();
      }
    }, {
      onOpen: () => { $("live").innerHTML = `<span style="color:var(--success)">● live</span>`; },
      onClose: () => { $("live").textContent = "● reconnecting…"; },
    });
  }

  $("avail").onchange = async (e) => {
    const want = e.target.checked;
    try {
      await UCAB.api("/drivers/availability/", { method: "PUT", body: { is_available: want } });
      await refresh();
      trackLocation(want);
    } catch (err) {
      e.target.checked = !want;
      UCAB.toast(err.message, "error");
    }
  };

  async function refresh() {
    renderStats(await UCAB.api("/drivers/stats/"));
    await loadRequests();
    connect();
    trackLocation(driver.is_available);
  }
  refresh().catch((e) => UCAB.toast(e.message, "error"));
})();
