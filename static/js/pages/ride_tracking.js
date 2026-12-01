/* Passenger ride tracking: status timeline, OTP, live driver location,
   cancel, payment and rating. */
(() => {
  UCAB.guard();
  const rideId = Number(location.pathname.split("/")[2]);
  const $ = (id) => document.getElementById(id);
  const map = UCAB.makeMap("map");
  let ride = null, otp = null, driverMarker = null, drawn = false, stars = 0;

  const STEPS = [["requested", "Requested"], ["accepted", "Driver assigned"],
                 ["in_progress", "On the way"], ["completed", "Completed"]];

  function drawRoute() {
    if (drawn) return;
    drawn = true;
    L.marker([ride.pickup_lat, ride.pickup_lng], { icon: UCAB.ICONS.pickup() }).addTo(map).bindPopup("Pickup");
    L.marker([ride.drop_lat, ride.drop_lng], { icon: UCAB.ICONS.drop() }).addTo(map).bindPopup("Drop-off");
    const line = L.polyline([[ride.pickup_lat, ride.pickup_lng], [ride.drop_lat, ride.drop_lng]],
      { color: "#6c63ff", weight: 4, dashArray: "8 8" }).addTo(map);
    map.fitBounds(line.getBounds(), { padding: [60, 60] });
  }

  function moveDriver(lat, lng) {
    if (lat == null || lng == null) return;
    if (!driverMarker) driverMarker = L.marker([lat, lng], { icon: UCAB.ICONS.car() }).addTo(map).bindPopup("Your driver");
    else driverMarker.setLatLng([lat, lng]);
  }

  function renderTimeline() {
    const idx = STEPS.findIndex(([s]) => s === ride.status);
    $("timeline").innerHTML = ride.status === "cancelled"
      ? `<div class="w-100 text-center">${UCAB.statusBadge("cancelled")} <span class="ms-2 text-2">${UCAB.esc(ride.cancel_reason)}</span></div>`
      : STEPS.map(([, label], i) => `
          <div class="tl-step ${i < idx || ride.status === "completed" ? "done" : i === idx ? "current" : ""}">
            <div class="tl-dot"></div>${label}</div>`).join("");
  }

  function driverBlock() {
    const d = ride.driver;
    if (!d) return "";
    return `
      <div class="d-flex align-items-center gap-3 mb-3">
        <span class="avatar" style="width:48px;height:48px">${UCAB.esc(UCAB.initials(d.name))}</span>
        <div>
          <div class="fw-semibold">${UCAB.esc(d.name)} · ⭐ ${UCAB.esc(d.rating)}</div>
          <div class="small text-2">${UCAB.VEHICLE_ICON[d.vehicle_type] || ""} ${UCAB.esc(d.vehicle_color)} ${UCAB.esc(d.vehicle_name)} · <strong>${UCAB.esc(d.vehicle_number)}</strong></div>
          ${d.phone ? `<div class="small"><a href="tel:${UCAB.esc(d.phone)}">📞 ${UCAB.esc(d.phone)}</a></div>` : ""}
        </div>
      </div>`;
  }

  function render() {
    $("ride-no").textContent = `#${ride.id}`;
    renderTimeline();
    drawRoute();
    if (ride.driver) moveDriver(ride.driver.current_lat, ride.driver.current_lng);

    let body = "";
    if (ride.status === "requested") {
      body = `<div class="text-center py-3"><div class="spinner-ucab"></div>
                <h5>Looking for a nearby ${UCAB.esc(ride.vehicle_type)}…</h5>
                <p class="text-2 small mb-0">Drivers are being notified in real time.</p></div>`;
    } else if (ride.status === "accepted") {
      body = `${driverBlock()}
        <div class="text-center mb-2 text-2 small">Share this OTP with your driver after boarding</div>
        <div class="text-center mb-3"><span class="otp-box">${UCAB.esc(otp || "----")}</span></div>`;
    } else if (ride.status === "in_progress") {
      body = `${driverBlock()}<div class="glass p-3 text-center">🛣️ Enjoy your ride! You are on the way to your destination.</div>`;
    } else if (ride.status === "completed") {
      body = `${driverBlock()}<h5 class="text-center mb-3" style="color:var(--success)">✅ Ride completed</h5>`;
      if (ride.payment_status !== "completed") {
        body += `
          <div class="glass p-3 mb-3">
            <h6>Payment · ${UCAB.money(ride.fare)}</h6>
            <div class="d-flex gap-2">
              <select class="form-select" id="pay-method">
                <option value="cash" ${ride.payment_method === "cash" ? "selected" : ""}>💵 Cash</option>
                <option value="card" ${ride.payment_method === "card" ? "selected" : ""}>💳 Card</option>
                <option value="wallet" ${ride.payment_method === "wallet" ? "selected" : ""}>👛 Wallet</option>
              </select>
              <button class="btn btn-ucab" id="pay-btn">Pay</button>
            </div>
          </div>`;
      } else {
        body += `<div class="text-center small text-2 mb-3">Paid by ${UCAB.esc(ride.payment_method)} ✔</div>`;
      }
      if (!ride.rating) {
        body += `
          <div class="glass p-3">
            <h6>Rate your driver</h6>
            <div class="stars mb-2" id="stars">${[1, 2, 3, 4, 5].map((n) => `<button data-n="${n}" class="${n <= stars ? "on" : ""}">★</button>`).join("")}</div>
            <textarea class="form-control mb-2" id="review" rows="2" maxlength="500" placeholder="Share your experience (optional)"></textarea>
            <button class="btn btn-ucab w-100" id="rate-btn">Submit Rating</button>
          </div>`;
      } else {
        body += `<div class="text-center">Your rating: <span style="color:#ffd700">${"★".repeat(ride.rating)}</span></div>`;
      }
    } else if (ride.status === "cancelled") {
      body = `<div class="text-center py-3"><h5>Ride cancelled</h5><a class="btn btn-ucab mt-2" href="/book/">Book another ride</a></div>`;
    }

    const cancellable = ["requested", "accepted"].includes(ride.status);
    $("panel").innerHTML = `
      <div class="glass p-4">
        ${body}
        <hr class="border-secondary">
        <div class="small text-2">PICKUP</div><div class="mb-2"><span class="dot-pick me-2"></span>${UCAB.esc(ride.pickup_address)}</div>
        <div class="small text-2">DROP-OFF</div><div class="mb-3"><span class="dot-drop me-2"></span>${UCAB.esc(ride.drop_address)}</div>
        <div class="d-flex justify-content-between small text-2 mb-1"><span>Base fare</span><span>${UCAB.money(ride.base_fare)}</span></div>
        <div class="d-flex justify-content-between small text-2 mb-1"><span>Distance (${UCAB.esc(ride.distance_km)} km)</span><span>${UCAB.money(ride.distance_fare)}</span></div>
        <div class="d-flex justify-content-between small text-2 mb-2"><span>Time (~${ride.duration_min} min)</span><span>${UCAB.money(ride.time_fare)}</span></div>
        <div class="d-flex justify-content-between fw-bold"><span>Total</span><span style="color:var(--primary-light)">${UCAB.money(ride.fare)}</span></div>
        ${cancellable ? `<button class="btn btn-danger-ucab w-100 mt-3" id="cancel-btn">Cancel Ride</button>` : ""}
      </div>`;
    bind();
  }

  function bind() {
    const cancel = $("cancel-btn");
    if (cancel) cancel.onclick = () => {
      if (!confirm("Cancel this ride?")) return;
      UCAB.withButton(cancel, async () => { update(await UCAB.api(`/rides/${rideId}/cancel/`, { method: "PUT", body: {} })); });
    };
    const pay = $("pay-btn");
    if (pay) pay.onclick = () => UCAB.withButton(pay, async () => {
      update(await UCAB.api(`/rides/${rideId}/pay/`, { method: "PUT", body: { method: $("pay-method").value } }));
      UCAB.toast("Payment recorded. Thank you!", "success");
      UCAB.api("/auth/me/").then(UCAB.setUser).catch(() => {});
    });
    document.querySelectorAll("#stars button").forEach((b) => b.onclick = () => {
      stars = Number(b.dataset.n);
      document.querySelectorAll("#stars button").forEach((x) => x.classList.toggle("on", Number(x.dataset.n) <= stars));
    });
    const rate = $("rate-btn");
    if (rate) rate.onclick = () => {
      if (!stars) return UCAB.toast("Please choose a star rating.", "warning");
      UCAB.withButton(rate, async () => {
        update(await UCAB.api(`/rides/${rideId}/rate/`, { method: "PUT", body: { rating: stars, review: $("review").value } }));
        UCAB.toast("Thanks for your feedback!", "success");
      });
    };
  }

  function update(data) {
    if (data.otp) otp = data.otp;
    ride = { ...ride, ...data };
    render();
  }

  let lastAnnounced = null;
  UCAB.api(`/rides/${rideId}/`).then((data) => {
    update(data);
    lastAnnounced = data.status;
    UCAB.socket(`/ws/rides/${rideId}/`, (type, payload) => {
      if (type === "ride_updated") update(payload);
      else if (type === "driver_location") moveDriver(payload.lat, payload.lng);
      else if (type === "ride_status_changed" && payload.status !== lastAnnounced) {
        lastAnnounced = payload.status;
        const msg = { accepted: "A driver accepted your ride!", in_progress: "Your ride has started.",
                      completed: "You have reached your destination.", cancelled: "The ride was cancelled." }[payload.status];
        if (msg) UCAB.toast(msg, payload.status === "cancelled" ? "warning" : "success");
      }
    }, {
      onOpen: () => { $("live").innerHTML = `<span style="color:var(--success)">● live</span>`; },
      onClose: () => { $("live").textContent = "● reconnecting…"; },
    });
  }).catch((e) => { $("panel").innerHTML = `<div class="glass empty">${UCAB.esc(e.message)}</div>`; });
})();
