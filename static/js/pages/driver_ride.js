/* Driver ride view: OTP verification, start/complete/cancel and live
   location sharing over the ride's WebSocket. */
(() => {
  UCAB.guard();
  const rideId = Number(location.pathname.split("/")[3]);
  const $ = (id) => document.getElementById(id);
  const map = UCAB.makeMap("map");
  let ride = null, socket = null, me = null, watchId = null, lastSent = 0, drawn = false;

  function drawRoute() {
    if (drawn) return;
    drawn = true;
    L.marker([ride.pickup_lat, ride.pickup_lng], { icon: UCAB.ICONS.pickup() }).addTo(map).bindPopup("Pickup");
    L.marker([ride.drop_lat, ride.drop_lng], { icon: UCAB.ICONS.drop() }).addTo(map).bindPopup("Drop-off");
    const line = L.polyline([[ride.pickup_lat, ride.pickup_lng], [ride.drop_lat, ride.drop_lng]],
      { color: "#6c63ff", weight: 4, dashArray: "8 8" }).addTo(map);
    map.fitBounds(line.getBounds(), { padding: [60, 60] });
  }

  function shareLocation(on) {
    if (!navigator.geolocation) { $("gps-note").textContent = "Location sharing is not supported in this browser."; return; }
    if (on && watchId === null) {
      watchId = navigator.geolocation.watchPosition((pos) => {
        const { latitude: lat, longitude: lng } = pos.coords;
        if (!me) me = L.marker([lat, lng], { icon: UCAB.ICONS.car() }).addTo(map).bindPopup("You");
        else me.setLatLng([lat, lng]);
        if (socket && Date.now() - lastSent > 5000) {
          lastSent = Date.now();
          socket.send({ type: "update_location", lat, lng });
        }
      }, () => { $("gps-note").textContent = "Allow location access so the passenger can track you."; },
      { enableHighAccuracy: true });
    } else if (!on && watchId !== null) {
      navigator.geolocation.clearWatch(watchId); watchId = null;
    }
  }

  function render() {
    $("ride-no").textContent = `#${ride.id}`;
    drawRoute();
    const p = ride.passenger;
    let actions = "";
    if (ride.status === "accepted") {
      actions = `
        <h6 class="mt-3">Enter the passenger's OTP to start</h6>
        <div class="d-flex gap-2 justify-content-center mb-3" id="otp">
          ${[0, 1, 2, 3].map((i) => `<input class="form-control otp-input" maxlength="1" inputmode="numeric" data-i="${i}" aria-label="OTP digit ${i + 1}">`).join("")}
        </div>
        <button class="btn btn-ucab w-100 mb-2" id="start-btn">Verify OTP &amp; Start Ride</button>
        <button class="btn btn-danger-ucab w-100" id="cancel-btn">Cancel Ride</button>`;
    } else if (ride.status === "in_progress") {
      actions = `<div class="glass p-3 text-center my-3">🛣️ Ride in progress</div>
                 <button class="btn btn-ucab w-100" id="complete-btn">Complete Ride</button>`;
    } else if (ride.status === "completed") {
      actions = `<div class="text-center my-3"><h5 style="color:var(--success)">✅ Ride completed</h5>
                   <div class="text-2 small">Payment: ${UCAB.esc(ride.payment_method)} · ${UCAB.esc(ride.payment_status)}</div></div>
                 <a class="btn btn-ucab w-100" href="/driver/">Back to dashboard</a>`;
    } else if (ride.status === "cancelled") {
      actions = `<div class="text-center my-3"><h5 style="color:var(--danger)">Ride cancelled</h5>
                   <div class="text-2 small">${UCAB.esc(ride.cancel_reason)}</div></div>
                 <a class="btn btn-ucab w-100" href="/driver/">Back to dashboard</a>`;
    }
    $("panel").innerHTML = `
      <div class="glass p-4">
        <div class="d-flex justify-content-between align-items-center mb-3">${UCAB.statusBadge(ride.status)}
          <strong style="color:var(--success)">${UCAB.money(ride.fare)}</strong></div>
        <div class="d-flex align-items-center gap-3 mb-3">
          <span class="avatar" style="width:44px;height:44px">${UCAB.esc(UCAB.initials(p.name))}</span>
          <div><div class="fw-semibold">${UCAB.esc(p.name)}</div>
            ${p.phone ? `<a class="small" href="tel:${UCAB.esc(p.phone)}">📞 ${UCAB.esc(p.phone)}</a>` : ""}</div>
        </div>
        <div class="small text-2">PICKUP</div><div class="mb-2"><span class="dot-pick me-2"></span>${UCAB.esc(ride.pickup_address)}</div>
        <div class="small text-2">DROP-OFF</div><div class="mb-2"><span class="dot-drop me-2"></span>${UCAB.esc(ride.drop_address)}</div>
        <div class="small text-2">${UCAB.esc(ride.distance_km)} km · ~${ride.duration_min} min · ${UCAB.esc(ride.payment_method)}</div>
        ${actions}
      </div>`;
    bind();
    shareLocation(["accepted", "in_progress"].includes(ride.status));
  }

  function bind() {
    const boxes = [...document.querySelectorAll("#otp input")];
    boxes.forEach((b, i) => {
      b.oninput = () => { b.value = b.value.replace(/\D/g, ""); if (b.value && boxes[i + 1]) boxes[i + 1].focus(); };
      b.onkeydown = (e) => { if (e.key === "Backspace" && !b.value && boxes[i - 1]) boxes[i - 1].focus(); };
    });
    const start = $("start-btn");
    if (start) start.onclick = () => {
      const otp = boxes.map((b) => b.value).join("");
      if (otp.length !== 4) return UCAB.toast("Enter all 4 digits of the OTP.", "warning");
      UCAB.withButton(start, async () => {
        update(await UCAB.api(`/rides/${rideId}/start/`, { method: "PUT", body: { otp } }));
        UCAB.toast("OTP verified – ride started.", "success");
      });
    };
    const complete = $("complete-btn");
    if (complete) complete.onclick = () => {
      if (!confirm("Mark this ride as completed?")) return;
      UCAB.withButton(complete, async () => { update(await UCAB.api(`/rides/${rideId}/complete/`, { method: "PUT" })); });
    };
    const cancel = $("cancel-btn");
    if (cancel) cancel.onclick = () => {
      const reason = prompt("Reason for cancelling (optional):", "");
      if (reason === null) return;
      UCAB.withButton(cancel, async () => {
        update(await UCAB.api(`/rides/${rideId}/cancel/`, { method: "PUT", body: { reason } }));
      });
    };
  }

  function update(data) { ride = { ...ride, ...data }; render(); }

  UCAB.api(`/rides/${rideId}/`).then((data) => {
    ride = data;
    render();
    socket = UCAB.socket(`/ws/rides/${rideId}/`, (type, payload) => {
      if (type === "ride_updated") update(payload);
      else if (type === "ride_status_changed" && payload.status === "cancelled") UCAB.toast("The passenger cancelled this ride.", "warning");
    }, {
      onOpen: () => { $("live").innerHTML = `<span style="color:var(--success)">● live</span>`; },
      onClose: () => { $("live").textContent = "● reconnecting…"; },
    });
  }).catch((e) => { $("panel").innerHTML = `<div class="glass empty">${UCAB.esc(e.message)}</div>`; });
})();
