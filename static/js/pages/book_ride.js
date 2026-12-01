/* Book a Ride: Leaflet map + Nominatim autocomplete + live fare estimates. */
(() => {
  const me = UCAB.guard();
  const map = UCAB.makeMap("map");
  const state = { pickup: null, drop: null, vehicle: "sedan", estimate: null, wallet: 0 };
  const markers = {};
  let line = null;

  const $ = (id) => document.getElementById(id);
  const bookBtn = $("book-btn");

  // ---------------------------------------------------------------- points
  function setPoint(kind, lat, lng, address) {
    state[kind] = { lat, lng, address };
    $(kind).value = address;
    if (markers[kind]) map.removeLayer(markers[kind]);
    markers[kind] = L.marker([lat, lng], { icon: UCAB.ICONS[kind](), draggable: true }).addTo(map);
    markers[kind].on("dragend", async (e) => {
      const p = e.target.getLatLng();
      setPoint(kind, p.lat, p.lng, await UCAB.reverseGeocode(p.lat, p.lng));
    });
    refreshRoute();
  }

  async function refreshRoute() {
    if (line) { map.removeLayer(line); line = null; }
    const { pickup, drop } = state;
    if (!(pickup && drop)) {
      if (pickup || drop) map.setView([(pickup || drop).lat, (pickup || drop).lng], 14);
      return;
    }
    line = L.polyline([[pickup.lat, pickup.lng], [drop.lat, drop.lng]],
      { color: "#6c63ff", weight: 4, dashArray: "8 8" }).addTo(map);
    map.fitBounds(line.getBounds(), { padding: [50, 50] });
    try {
      state.estimate = await UCAB.api("/rides/estimate/", {
        method: "POST",
        body: { pickup_lat: pickup.lat, pickup_lng: pickup.lng, drop_lat: drop.lat, drop_lng: drop.lng },
      });
      renderVehicles();
    } catch (e) { UCAB.toast(e.message, "error"); }
  }

  function renderVehicles() {
    const est = state.estimate;
    $("trip-info").innerHTML = `📏 ${est.distance_km} km &nbsp;·&nbsp; ⏱️ ~${est.duration_min} min`;
    $("vehicles").innerHTML = est.options.map((o) => `
      <div class="col-6">
        <div class="glass vehicle-card ${o.vehicle_type === state.vehicle ? "selected" : ""}" data-v="${o.vehicle_type}">
          <div class="vehicle-icon">${o.icon}</div>
          <strong>${o.label}</strong>
          <div class="small text-2">${o.seats} seater · ${o.tagline}</div>
          <div class="fw-bold mt-1" style="color:var(--primary-light)">${UCAB.money(o.fare)}</div>
        </div>
      </div>`).join("");
    document.querySelectorAll(".vehicle-card").forEach((c) => c.onclick = () => {
      state.vehicle = c.dataset.v; renderVehicles();
    });
    bookBtn.disabled = false;
    walletNote();
  }

  function walletNote() {
    const opt = state.estimate && state.estimate.options.find((o) => o.vehicle_type === state.vehicle);
    const low = $("payment").value === "wallet" && opt && Number(state.wallet) < Number(opt.fare);
    $("wallet-note").innerHTML = `Wallet balance: ${UCAB.money(state.wallet)}` +
      (low ? ` – <span style="color:var(--danger)">not enough for this ride. <a href="/profile/">Top up</a></span>` : "");
  }
  $("payment").onchange = walletNote;

  // ---------------------------------------------------------------- autocomplete
  function autocomplete(kind) {
    const input = $(kind), list = $(`${kind}-list`);
    let timer;
    input.addEventListener("input", () => {
      clearTimeout(timer);
      const q = input.value.trim();
      if (q.length < 3) { list.classList.add("d-none"); return; }
      timer = setTimeout(async () => {
        const results = await UCAB.geocode(q);
        list.innerHTML = results.length
          ? results.map((r, i) => `<div class="ac-item" data-i="${i}">${UCAB.esc(r.display_name)}</div>`).join("")
          : `<div class="ac-item">No places found</div>`;
        list.classList.remove("d-none");
        list.querySelectorAll("[data-i]").forEach((el) => el.onclick = () => {
          const r = results[el.dataset.i];
          list.classList.add("d-none");
          setPoint(kind, parseFloat(r.lat), parseFloat(r.lon), r.display_name);
        });
      }, 450);
    });
    input.addEventListener("blur", () => setTimeout(() => list.classList.add("d-none"), 200));
  }
  autocomplete("pickup");
  autocomplete("drop");

  map.on("click", async (e) => {
    const kind = !state.pickup ? "pickup" : "drop";
    setPoint(kind, e.latlng.lat, e.latlng.lng, await UCAB.reverseGeocode(e.latlng.lat, e.latlng.lng));
  });

  $("locate").onclick = () => {
    if (!navigator.geolocation) return UCAB.toast("Location is not supported by this browser.", "error");
    navigator.geolocation.getCurrentPosition(async (pos) => {
      const { latitude: lat, longitude: lng } = pos.coords;
      setPoint("pickup", lat, lng, await UCAB.reverseGeocode(lat, lng));
    }, () => UCAB.toast("Could not get your location. Please allow location access.", "error"));
  };

  // ---------------------------------------------------------------- booking
  bookBtn.onclick = () => UCAB.withButton(bookBtn, async () => {
    const { pickup, drop } = state;
    const ride = await UCAB.api("/rides/book/", {
      method: "POST",
      body: {
        pickup_address: pickup.address.slice(0, 255), pickup_lat: pickup.lat, pickup_lng: pickup.lng,
        drop_address: drop.address.slice(0, 255), drop_lat: drop.lat, drop_lng: drop.lng,
        vehicle_type: state.vehicle, payment_method: $("payment").value,
      },
    });
    UCAB.toast("Ride booked! Looking for a driver…", "success");
    location.href = `/rides/${ride.id}/track/`;
  });

  UCAB.api("/rides/summary/").then((s) => {
    state.wallet = s.wallet_balance;
    walletNote();
    if (s.active_ride_id) {
      $("active-banner").innerHTML = `<div class="glass p-3 mb-3">🚕 You already have an active ride.
        <a href="/rides/${s.active_ride_id}/track/">Track it here</a>.</div>`;
    }
  }).catch(() => {});
})();
