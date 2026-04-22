const STORAGE_KEY = "pos_access_token"; // shared with POS for convenience

const els = {
  ordersGrid: document.getElementById("ordersGrid"),
  emptyState: document.getElementById("emptyState"),
  toast: document.getElementById("toast"),
  connStatus: document.getElementById("connStatus"),
  openLoginBtn: document.getElementById("openLoginBtn"),
  loginDialog: document.getElementById("loginDialog"),
  closeLoginBtn: document.getElementById("closeLoginBtn"),
  loginForm: document.getElementById("loginForm"),
  emailInput: document.getElementById("emailInput"),
  passwordInput: document.getElementById("passwordInput"),
  tokenInput: document.getElementById("tokenInput"),
  saveTokenBtn: document.getElementById("saveTokenBtn"),
};

/** @type {Map<number, any>} */
const orders = new Map();

/** @type {WebSocket | null} */
let ws = null;
let reconnectTimer = null;

function getToken() {
  return localStorage.getItem(STORAGE_KEY) || "";
}

function setToken(token) {
  if (token) localStorage.setItem(STORAGE_KEY, token);
  else localStorage.removeItem(STORAGE_KEY);
}

function toast(msg, type = "info") {
  els.toast.textContent = msg;
  els.toast.style.color =
    type === "success"
      ? "rgba(31,191,117,0.95)"
      : type === "danger"
        ? "rgba(255,59,92,0.95)"
        : "rgba(238,242,255,0.85)";
}

function apiHeaders() {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function apiFetch(path, { method = "GET", body } = {}) {
  const headers = { "Content-Type": "application/json", ...apiHeaders() };
  const res = await fetch(path, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  let data = null;
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) data = await res.json().catch(() => null);

  if (!res.ok) {
    const detail = data?.detail || res.statusText || "Request failed";
    const code = data?.code ? ` (${data.code})` : "";
    throw new Error(`${detail}${code}`);
  }
  return data;
}

function wsUrl() {
  const token = encodeURIComponent(getToken());
  const proto = location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${location.host}/ws/orders?token=${token}`;
}

function statusClass(status) {
  if (status === "pending") return "pill pill--pending";
  if (status === "preparing") return "pill pill--preparing";
  if (status === "ready") return "pill pill--ready";
  return "pill";
}

function displayTime(tsIso) {
  try {
    const d = new Date(tsIso);
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  } catch {
    return "";
  }
}

function beep() {
  // Short oscillator beep (no external sound file).
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const o = ctx.createOscillator();
    const g = ctx.createGain();
    o.type = "sine";
    o.frequency.value = 880;
    g.gain.value = 0.0001;
    o.connect(g);
    g.connect(ctx.destination);
    o.start();
    const now = ctx.currentTime;
    g.gain.exponentialRampToValueAtTime(0.25, now + 0.01);
    g.gain.exponentialRampToValueAtTime(0.0001, now + 0.18);
    o.stop(now + 0.19);
    o.onended = () => ctx.close();
  } catch {
    // ignore
  }
}

function upsertOrder(payload) {
  const id = payload.order_id;
  const existing = orders.get(id) || {};
  orders.set(id, { ...existing, ...payload });
}

function render() {
  const now = Date.now();
  const score = (o) => {
    const ts = Date.parse(o.timestamp || "") || now;
    const ageMin = Math.max(0, (now - ts) / 60000);
    const statusWeight = o.status === "pending" ? 0 : o.status === "preparing" ? 1 : o.status === "ready" ? 2 : 3;
    // prioritize older orders first within each status bucket
    return statusWeight * 1_000_000 - ageMin;
  };
  const list = Array.from(orders.values()).sort((a, b) => score(a) - score(b));

  els.ordersGrid.innerHTML = "";
  for (const o of list) {
    const card = document.createElement("div");
    card.className = "card";

    // urgency indicator (older pending orders pulse)
    const ts = Date.parse(o.timestamp || "") || Date.now();
    const ageMin = Math.max(0, (Date.now() - ts) / 60000);
    if (o.status === "pending" && ageMin >= 7) card.style.borderColor = "rgba(255,59,92,0.55)";
    if (o.status === "pending" && ageMin >= 12) card.style.boxShadow = "0 0 0 2px rgba(255,59,92,0.16), var(--shadow)";

    const top = document.createElement("div");
    top.className = "card__top";
    top.innerHTML = `<div class="orderNo">${o.order_number || `#${o.order_id}`}</div><div class="time">${displayTime(
      o.timestamp,
    )}</div>`;

    const pill = document.createElement("div");
    pill.className = statusClass(o.status);
    pill.textContent = `${(o.status || "pending").toUpperCase()} · ${Math.round(ageMin)}m`;

    const items = document.createElement("div");
    items.className = "items";
    const its = Array.isArray(o.items) ? o.items : [];
    for (const it of its) {
      const row = document.createElement("div");
      row.className = "item";
      row.innerHTML = `<div class="item__name">${it.name || `Item ${it.menu_item_id}`}</div><div class="item__qty">× ${
        it.quantity
      }</div>`;
      items.appendChild(row);
    }

    const actions = document.createElement("div");
    actions.className = "actions";

    const startBtn = document.createElement("button");
    startBtn.className = "btn btn--yellow";
    startBtn.type = "button";
    startBtn.textContent = "Start Preparing";
    startBtn.disabled = o.status !== "pending";
    startBtn.addEventListener("click", () => setStatus(o.order_id, "preparing"));

    const readyBtn = document.createElement("button");
    readyBtn.className = "btn btn--green";
    readyBtn.type = "button";
    readyBtn.textContent = "Mark Ready";
    readyBtn.disabled = !(o.status === "preparing" || o.status === "pending");
    readyBtn.addEventListener("click", () => setStatus(o.order_id, "ready"));

    actions.appendChild(startBtn);
    actions.appendChild(readyBtn);

    card.appendChild(top);
    card.appendChild(pill);
    card.appendChild(items);
    card.appendChild(actions);

    els.ordersGrid.appendChild(card);
  }

  els.emptyState.style.display = list.length ? "none" : "grid";
}

async function setStatus(orderId, status) {
  try {
    await apiFetch(`/orders/${orderId}/status`, { method: "PATCH", body: { status } });
    toast(`Updated #${orderId} → ${status}`, "success");
    // No polling: UI will update via websocket broadcast.
  } catch (e) {
    toast(e.message || "Failed to update status.", "danger");
  }
}

async function loadInitialOrders() {
  // One-time snapshot so kitchen isn’t blank on refresh.
  const data = await apiFetch("/orders");
  for (const o of data) {
    upsertOrder({
      order_id: o.id,
      order_number: o.order_number,
      status: o.status,
      payment_status: o.payment_status,
      total_amount: String(o.total_amount),
      created_by_id: o.created_by_id,
      items: (o.items || []).map((it) => ({ ...it, name: null })), // names will come from WS (joined) too
      timestamp: new Date().toISOString(),
    });
  }
  render();
}

function connectWs() {
  if (reconnectTimer) {
    clearTimeout(reconnectTimer);
    reconnectTimer = null;
  }

  const token = getToken();
  if (!token) {
    els.connStatus.textContent = "No token";
    return;
  }

  try {
    ws = new WebSocket(wsUrl());
  } catch (e) {
    toast("WebSocket failed to start.", "danger");
    return;
  }

  els.connStatus.textContent = "Connecting…";

  ws.onopen = () => {
    els.connStatus.textContent = "LIVE";
    toast("Connected.", "success");
  };

  ws.onclose = () => {
    els.connStatus.textContent = "Disconnected";
    scheduleReconnect();
  };

  ws.onerror = () => {
    els.connStatus.textContent = "Disconnected";
  };

  ws.onmessage = (evt) => {
    let msg = null;
    try {
      msg = JSON.parse(evt.data);
    } catch {
      return;
    }

    if (msg?.type === "new_order") {
      upsertOrder(msg);
      render();
      beep();
      toast(`New order ${msg.order_number}`, "success");
      return;
    }

    if (msg?.type === "order_updated") {
      upsertOrder(msg);
      render();
      return;
    }
  };
}

function scheduleReconnect() {
  if (reconnectTimer) return;
  reconnectTimer = setTimeout(() => {
    reconnectTimer = null;
    connectWs();
  }, 1200);
}

function openLogin() {
  els.tokenInput.value = getToken();
  els.loginDialog.showModal();
}

function closeLogin() {
  els.loginDialog.close();
}

async function login(email, password) {
  const data = await apiFetch("/auth/login", { method: "POST", body: { email, password } });
  if (!data?.access_token) throw new Error("Login failed (no token returned).");
  setToken(data.access_token);
}

async function assertKitchenRole() {
  const me = await apiFetch("/auth/me");
  if (!me?.role) throw new Error("Invalid session.");
  if (me.role !== "kitchen" && me.role !== "admin") throw new Error("Forbidden (kitchen role required).");
}

// Wire UI
els.openLoginBtn.addEventListener("click", () => openLogin());
els.closeLoginBtn.addEventListener("click", () => closeLogin());

els.saveTokenBtn.addEventListener("click", async () => {
  const token = (els.tokenInput.value || "").trim();
  setToken(token);
  closeLogin();
  try {
    await assertKitchenRole();
    toast("Signed in.", "success");
    await loadInitialOrders();
    connectWs();
  } catch (e) {
    toast(e.message || "Unauthorized.", "danger");
  }
});

els.loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const email = (els.emailInput.value || "").trim();
  const password = els.passwordInput.value || "";
  try {
    await login(email, password);
    await assertKitchenRole();
    toast("Signed in.", "success");
    closeLogin();
    await loadInitialOrders();
    connectWs();
  } catch (err) {
    toast(err.message || "Login failed.", "danger");
  }
});

// Auto start if token exists
(async () => {
  const token = getToken();
  if (!token) {
    toast("Sign in as kitchen to go LIVE.");
    els.connStatus.textContent = "No token";
    return;
  }
  try {
    await assertKitchenRole();
    await loadInitialOrders();
    connectWs();
  } catch (e) {
    toast(e.message || "Unauthorized.", "danger");
    els.connStatus.textContent = "Unauthorized";
  }
})();

