/* UCAB shared client: REST API calls with JWT, auth/session helpers,
   WebSocket helper, navbar, toasts and formatting utilities. */
const UCAB = (() => {
  const ACCESS = "ucab_access", REFRESH = "ucab_refresh", USER = "ucab_user";

  // ---------------------------------------------------------------- storage
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode */ } },
    del(k) { try { localStorage.removeItem(k); } catch { /* ignore */ } },
  };

  function user() {
    try { return JSON.parse(store.get(USER) || "null"); } catch { return null; }
  }
  function saveSession(data) {
    if (data.access) store.set(ACCESS, data.access);
    if (data.refresh) store.set(REFRESH, data.refresh);
    if (data.user) store.set(USER, JSON.stringify(data.user));
  }
  function setUser(u) { store.set(USER, JSON.stringify(u)); }
  function logout() {
    [ACCESS, REFRESH, USER].forEach(store.del);
    window.location.href = "/login/";
  }

  // ---------------------------------------------------------------- HTTP
  function errorText(data, fallback) {
    if (!data) return fallback;
    if (typeof data === "string") return data;
    if (data.detail) return data.detail;
    const first = Object.entries(data)[0];
    if (first) {
      const [field, val] = first;
      const msg = Array.isArray(val) ? val[0] : (typeof val === "object" ? errorText(val, fallback) : val);
      return field === "non_field_errors" ? msg : `${field.replace(/_/g, " ")}: ${msg}`;
    }
    return fallback;
  }

  async function refreshToken() {
    const refresh = store.get(REFRESH);
    if (!refresh) return false;
    const res = await fetch("/api/auth/token/refresh/", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh }),
    });
    if (!res.ok) return false;
    saveSession(await res.json());
    return true;
  }

  async function api(path, { method = "GET", body, auth = true, retry = true } = {}) {
    const headers = { "Content-Type": "application/json" };
    const token = store.get(ACCESS);
    if (auth && token) headers.Authorization = `Bearer ${token}`;
    const res = await fetch(`/api${path}`, {
      method, headers, body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    if (res.status === 401 && auth && retry && await refreshToken()) {
      return api(path, { method, body, auth, retry: false });
    }
    let data = null;
    const text = await res.text();
    try { data = text ? JSON.parse(text) : null; } catch { data = text; }
    if (res.status === 401 && auth) { logout(); throw new Error("Session expired. Please log in again."); }
    if (!res.ok) throw new Error(errorText(data, `Request failed (${res.status})`));
    return data;
  }

  // ---------------------------------------------------------------- roles
  const HOME = { user: "/dashboard/", driver: "/driver/", admin: "/admin-panel/" };
  const homeFor = (role) => HOME[role] || "/";

  function guard() {
    const roles = (document.body.dataset.roles || "").split(",").filter(Boolean);
    if (!roles.length) return user();
    const u = user();
    if (!u || !store.get(ACCESS)) {
      window.location.replace(`/login/?next=${encodeURIComponent(location.pathname)}`);
      throw new Error("redirecting");
    }
    if (!roles.includes(u.role)) {
      window.location.replace(homeFor(u.role));
      throw new Error("redirecting");
    }
    return u;
  }

  // ---------------------------------------------------------------- websockets
  function socket(path, onEvent, { onOpen, onClose } = {}) {
    let ws, closedByUs = false, delay = 1000;
    const connect = () => {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(`${proto}://${location.host}${path}?token=${encodeURIComponent(store.get(ACCESS) || "")}`);
      ws.onopen = () => { delay = 1000; onOpen && onOpen(); };
      ws.onmessage = (e) => { try { const m = JSON.parse(e.data); onEvent(m.type, m.data); } catch { /* ignore */ } };
      ws.onclose = (e) => {
        onClose && onClose(e);
        if (closedByUs || e.code === 4401 || e.code === 4403) return;
        setTimeout(connect, delay); delay = Math.min(delay * 2, 15000);
      };
    };
    connect();
    return {
      send(obj) { if (ws && ws.readyState === 1) ws.send(JSON.stringify(obj)); },
      close() { closedByUs = true; ws && ws.close(); },
    };
  }

  // ---------------------------------------------------------------- UI helpers
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const money = (v) => `₹${Number(v || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  const dateTime = (v) => v ? new Date(v).toLocaleString("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" }) : "—";
  const STATUS_LABEL = { requested: "Requested", accepted: "Accepted", in_progress: "In progress", completed: "Completed", cancelled: "Cancelled" };
  const statusBadge = (s) => `<span class="badge-status st-${esc(s)}">${esc(STATUS_LABEL[s] || s)}</span>`;
  const VEHICLE_ICON = { bike: "🏍️", auto: "🛺", sedan: "🚗", suv: "🚙" };
  // "Palace Road, Fair Field Layout, High Grounds, ..." -> first three parts
  const shortAddr = (a) => String(a || "").split(",").slice(0, 3).join(",").trim();
  const initials =(name) => (name || "?").split(/\s+/).map((p) => p[0]).join("").slice(0, 2).toUpperCase();

  function toast(message, type = "info") {
    const box = document.getElementById("toasts");
    if (!box) return alert(message);
    const el = document.createElement("div");
    el.className = `toast-ucab ${type}`;
    el.textContent = message;
    box.appendChild(el);
    setTimeout(() => el.remove(), 4500);
  }

  async function withButton(btn, fn) {
    const label = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>${label}`;
    try { return await fn(); }
    catch (e) { toast(e.message, "error"); }
    finally { btn.disabled = false; btn.innerHTML = label; }
  }

  function rideCard(r, { link } = {}) {
    const who = r.driver ? `${esc(r.driver.name)} · ${esc(r.driver.vehicle_number)}` : "Not assigned";
    return `
      <div class="glass glass-hover p-3 mb-3">
        <div class="d-flex justify-content-between align-items-center mb-2">
          <div><span class="me-2">${VEHICLE_ICON[r.vehicle_type] || "🚗"}</span>${statusBadge(r.status)}</div>
          <small class="text-2">🕒 ${dateTime(r.created_at)}</small>
        </div>
        <div class="small text-2">PICKUP</div>
        <div class="mb-1"><span class="dot-pick me-2"></span>${esc(shortAddr(r.pickup_address))}</div>
        <div class="small text-2">DROP-OFF</div>
        <div class="mb-2"><span class="dot-drop me-2"></span>${esc(shortAddr(r.drop_address))}</div>
        <div class="d-flex justify-content-between align-items-center">
          <small class="text-2">Driver: ${who} · ${esc(r.distance_km)} km</small>
          <div class="d-flex align-items-center gap-3">
            ${link ? `<a href="${link}" class="small">View</a>` : ""}
            <strong style="color:var(--primary-light)">${money(r.fare)}</strong>
          </div>
        </div>
      </div>`;
  }

  // ---------------------------------------------------------------- navbar
  const LINKS = {
    user: [["/dashboard/", "Dashboard"], ["/book/", "Book Ride"], ["/history/", "History"], ["/help/", "Help"]],
    driver: [["/driver/", "Dashboard"], ["/driver/earnings/", "Earnings"], ["/help/", "Help"]],
    admin: [["/admin-panel/", "Dashboard"]],
  };
  function renderNav() {
    const u = user();
    const links = document.getElementById("nav-links");
    const mobile = document.getElementById("nav-links-mobile");
    const right = document.getElementById("nav-user");
    if (!links || !right) return;
    if (!u) {
      links.innerHTML = `<a class="nav-link-ucab" href="/help/">Help</a>`;
      right.innerHTML = `<a href="/login/" class="btn btn-ghost btn-sm">Login</a>
                         <a href="/register/" class="btn btn-ucab btn-sm">Register</a>`;
      return;
    }
    const html = (LINKS[u.role] || []).map(([href, label]) =>
      `<a class="nav-link-ucab ${location.pathname === href ? "active" : ""}" href="${href}">${label}</a>`).join("");
    links.innerHTML = html;
    if (mobile) mobile.innerHTML = html;
    const profile = u.role === "user" ? "/profile/" : homeFor(u.role);
    right.innerHTML = `
      <a href="${profile}" class="d-flex align-items-center gap-2 text-decoration-none" style="color:var(--text)">
        <span class="avatar">${esc(initials(u.name))}</span><span class="d-none d-sm-inline fw-semibold">${esc(u.name.split(" ")[0])}</span>
      </a>
      <button class="btn btn-ghost btn-sm" id="logout-btn">Logout</button>`;
    document.getElementById("logout-btn").onclick = logout;
  }

  // ---------------------------------------------------------------- maps
  function makeMap(id, center = [12.9716, 77.5946], zoom = 12) {
    const map = L.map(id).setView(center, zoom);
    // Standard OpenStreetMap tiles, darkened with a CSS filter (.dark-tiles)
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 19, className: "dark-tiles",
    }).addTo(map);
    return map;
  }
  const pin = (color, label) => L.divIcon({
    className: "",
    html: `<div style="background:${color};width:30px;height:30px;border-radius:50%;display:grid;place-items:center;border:3px solid #fff;box-shadow:0 0 12px ${color};font-size:14px">${label}</div>`,
    iconSize: [30, 30], iconAnchor: [15, 15],
  });
  const ICONS = {
    pickup: () => pin("#00e676", "A"),
    drop: () => pin("#ff5252", "B"),
    car: () => pin("#6c63ff", "🚗"),
  };

  // OpenStreetMap Nominatim geocoding (free; please keep requests light)
  async function geocode(q) {
    const url = `https://nominatim.openstreetmap.org/search?format=json&limit=5&countrycodes=in&q=${encodeURIComponent(q)}`;
    const res = await fetch(url, { headers: { "Accept-Language": "en" } });
    return res.ok ? res.json() : [];
  }
  async function reverseGeocode(lat, lng) {
    const url = `https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lng}`;
    try {
      const res = await fetch(url, { headers: { "Accept-Language": "en" } });
      const d = await res.json();
      return d.display_name || `${lat.toFixed(5)}, ${lng.toFixed(5)}`;
    } catch { return `${lat.toFixed(5)}, ${lng.toFixed(5)}`; }
  }

  document.addEventListener("DOMContentLoaded", renderNav);

  return {
    api, user, setUser, saveSession, logout, guard, homeFor, socket,
    esc, money, dateTime, statusBadge, toast, withButton, rideCard, initials, shortAddr,
    VEHICLE_ICON, makeMap, ICONS, geocode, reverseGeocode, renderNav,
  };
})();
