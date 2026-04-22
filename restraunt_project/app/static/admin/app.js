const STORAGE_KEY = "pos_access_token";

const els = {
  sessionStatus: document.getElementById("sessionStatus"),
  openLoginBtn: document.getElementById("openLoginBtn"),
  refreshBtn: document.getElementById("refreshBtn"),
  wsStatus: document.getElementById("wsStatus"),
  toast: document.getElementById("toast"),

  mRevenueToday: document.getElementById("mRevenueToday"),
  mRevenueWeek: document.getElementById("mRevenueWeek"),
  mOrdersToday: document.getElementById("mOrdersToday"),
  mGrowth: document.getElementById("mGrowth"),
  mAovToday: document.getElementById("mAovToday"),
  mPendingPayments: document.getElementById("mPendingPayments"),
  mPendingCount: document.getElementById("mPendingCount"),

  insights: document.getElementById("insights"),
  recentOrders: document.getElementById("recentOrders"),

  loginDialog: document.getElementById("loginDialog"),
  loginForm: document.getElementById("loginForm"),
  closeLoginBtn: document.getElementById("closeLoginBtn"),
  emailInput: document.getElementById("emailInput"),
  passwordInput: document.getElementById("passwordInput"),
  tokenInput: document.getElementById("tokenInput"),
  saveTokenBtn: document.getElementById("saveTokenBtn"),
};

/** @type {WebSocket | null} */
let ws = null;
let reconnectTimer = null;

/** @type {Map<number, any>} */
const recent = new Map();

let chartHour = null;
let chartTop = null;
let chartPay = null;

function getToken() {
  return localStorage.getItem(STORAGE_KEY) || "";
}

function setToken(token) {
  if (token) localStorage.setItem(STORAGE_KEY, token);
  else localStorage.removeItem(STORAGE_KEY);
}

function money(n) {
  const v = Number(n || 0);
  return v.toLocaleString(undefined, { style: "currency", currency: "PKR" });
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

async function apiFetch(path) {
  const token = getToken();
  const headers = token ? { Authorization: `Bearer ${token}` } : {};
  const res = await fetch(path, { headers });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(data?.detail || res.statusText || "Request failed");
  return data;
}

function pill(status) {
  const s = String(status || "pending");
  const cls =
    s === "pending"
      ? "pill pill--pending"
      : s === "preparing"
        ? "pill pill--preparing"
        : s === "ready"
          ? "pill pill--ready"
          : s === "completed"
            ? "pill pill--completed"
            : "pill";
  return `<span class="${cls}">${s.toUpperCase()}</span>`;
}

function wsUrl() {
  const token = encodeURIComponent(getToken());
  const proto = location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${location.host}/ws/orders?token=${token}`;
}

function scheduleReconnect() {
  if (reconnectTimer) return;
  reconnectTimer = setTimeout(() => {
    reconnectTimer = null;
    connectWs();
  }, 1200);
}

function connectWs() {
  const token = getToken();
  if (!token) {
    els.wsStatus.textContent = "No token";
    return;
  }

  if (ws) {
    try {
      ws.close();
    } catch {
      // ignore
    }
    ws = null;
  }

  els.wsStatus.textContent = "Connecting…";
  ws = new WebSocket(wsUrl());
  ws.onopen = () => (els.wsStatus.textContent = "LIVE");
  ws.onclose = () => {
    els.wsStatus.textContent = "Disconnected";
    scheduleReconnect();
  };
  ws.onerror = () => (els.wsStatus.textContent = "Disconnected");
  ws.onmessage = (evt) => {
    let msg = null;
    try {
      msg = JSON.parse(evt.data);
    } catch {
      return;
    }
    if (!msg?.order_id) return;
    if (msg.type !== "new_order" && msg.type !== "order_updated") return;

    recent.set(msg.order_id, msg);
    // keep only last ~20 orders
    const keys = Array.from(recent.keys()).sort((a, b) => b - a);
    for (const k of keys.slice(20)) recent.delete(k);
    renderRecent();
  };
}

function renderRecent() {
  const rows = Array.from(recent.values()).sort((a, b) => (b.order_id ?? 0) - (a.order_id ?? 0));
  els.recentOrders.innerHTML = "";
  for (const o of rows) {
    const tr = document.createElement("tr");
    const ts = o.timestamp ? new Date(o.timestamp) : null;
    const time = ts ? ts.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "—";
    tr.innerHTML = `
      <td>${o.order_number || `#${o.order_id}`}</td>
      <td>${pill(o.status)}</td>
      <td>${String(o.payment_status || "unpaid").toUpperCase()}</td>
      <td>${money(o.total_amount)}</td>
      <td>${time}</td>
    `;
    els.recentOrders.appendChild(tr);
  }
}

function renderInsights(items) {
  els.insights.innerHTML = "";
  for (const it of items || []) {
    const div = document.createElement("div");
    const sev = it.severity || "info";
    div.className = `insight ${
      sev === "success" ? "insight--success" : sev === "warning" ? "insight--warning" : sev === "danger" ? "insight--danger" : ""
    }`;
    div.innerHTML = `<div class="insight__title">${it.title}</div><div class="insight__detail">${it.detail || ""}</div>`;
    els.insights.appendChild(div);
  }
}

function upsertChartHour(points) {
  const labels = Array.from({ length: 24 }, (_, i) => `${String(i).padStart(2, "0")}:00`);
  const map = new Map((points || []).map((p) => [Number(p.hour), Number(p.revenue)]));
  const data = labels.map((_, i) => map.get(i) || 0);

  const ctx = document.getElementById("chartHour").getContext("2d");
  if (chartHour) chartHour.destroy();
  chartHour = new Chart(ctx, {
    type: "bar",
    data: { labels, datasets: [{ label: "Revenue", data, backgroundColor: "rgba(45,107,255,0.55)" }] },
    options: { plugins: { legend: { display: false } }, scales: { y: { ticks: { color: "#cbd5ff" } }, x: { ticks: { color: "#cbd5ff" } } } },
  });
}

function upsertChartTop(items) {
  const labels = (items || []).map((i) => i.name);
  const data = (items || []).map((i) => Number(i.quantity));
  const ctx = document.getElementById("chartTop").getContext("2d");
  if (chartTop) chartTop.destroy();
  chartTop = new Chart(ctx, {
    type: "bar",
    data: { labels, datasets: [{ label: "Qty", data, backgroundColor: "rgba(31,191,117,0.55)" }] },
    options: { indexAxis: "y", plugins: { legend: { display: false } }, scales: { y: { ticks: { color: "#cbd5ff" } }, x: { ticks: { color: "#cbd5ff" } } } },
  });
}

function upsertChartPayments(summary) {
  const by = summary?.by_method || {};
  const labels = Object.keys(by);
  const data = labels.map((k) => Number(by[k] || 0));
  const ctx = document.getElementById("chartPayments").getContext("2d");
  if (chartPay) chartPay.destroy();
  chartPay = new Chart(ctx, {
    type: "pie",
    data: {
      labels,
      datasets: [{ data, backgroundColor: ["rgba(45,107,255,0.6)", "rgba(31,191,117,0.6)", "rgba(255,176,32,0.6)"] }],
    },
    options: { plugins: { legend: { labels: { color: "#cbd5ff" } } } },
  });
}

async function loadAll() {
  const token = getToken();
  if (!token) {
    els.sessionStatus.textContent = "No token";
    return;
  }

  const me = await apiFetch("/auth/me");
  if (me.role !== "admin") throw new Error("Forbidden (admin only)");

  els.sessionStatus.textContent = `Signed in as ${me.email}`;

  const [rev, insights, byHour, top, paySummary, recentOrders] = await Promise.all([
    apiFetch("/analytics/revenue"),
    apiFetch("/analytics/insights"),
    apiFetch("/analytics/sales-by-hour?days=14"),
    apiFetch("/analytics/top-items?days=30&limit=10"),
    apiFetch("/payments/summary"),
    apiFetch("/orders"),
  ]);

  els.mRevenueToday.textContent = money(rev.total_revenue.today);
  els.mRevenueWeek.textContent = `Week: ${money(rev.total_revenue.week)} · Month: ${money(rev.total_revenue.month)}`;
  els.mOrdersToday.textContent = String(rev.orders_today ?? 0);
  els.mGrowth.textContent =
    rev.revenue_growth_week_percent == null
      ? "Growth: —"
      : `Growth WoW: ${rev.revenue_growth_week_percent >= 0 ? "+" : ""}${rev.revenue_growth_week_percent.toFixed(1)}%`;
  els.mAovToday.textContent = rev.aov_today == null ? "—" : money(rev.aov_today);
  els.mPendingPayments.textContent = money(rev.pending_payments_amount);
  els.mPendingCount.textContent = `Unpaid orders: ${paySummary.pending_orders_count}`;

  renderInsights(insights);
  upsertChartHour(byHour);
  upsertChartTop(top);
  upsertChartPayments(paySummary);

  // seed recent orders table
  for (const o of (recentOrders || []).slice(0, 20)) {
    recent.set(o.id, {
      type: "order_snapshot",
      order_id: o.id,
      order_number: o.order_number,
      status: o.status,
      payment_status: o.payment_status,
      total_amount: String(o.total_amount),
      timestamp: new Date(o.created_at).toISOString(),
    });
  }
  renderRecent();

  connectWs();
}

function openLogin() {
  els.tokenInput.value = getToken();
  els.loginDialog.showModal();
}
function closeLogin() {
  els.loginDialog.close();
}

async function login(email, password) {
  const res = await fetch("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(data?.detail || "Login failed");
  setToken(data.access_token);
}

// Wire UI
els.openLoginBtn.addEventListener("click", () => openLogin());
els.closeLoginBtn.addEventListener("click", () => closeLogin());
els.refreshBtn.addEventListener("click", async () => {
  try {
    await loadAll();
    toast("Refreshed.", "success");
  } catch (e) {
    toast(e.message || "Refresh failed.", "danger");
  }
});

els.saveTokenBtn.addEventListener("click", async () => {
  const token = (els.tokenInput.value || "").trim();
  setToken(token);
  closeLogin();
  try {
    await loadAll();
    toast("Signed in.", "success");
  } catch (e) {
    toast(e.message || "Unauthorized.", "danger");
  }
});

els.loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    await login((els.emailInput.value || "").trim(), els.passwordInput.value || "");
    closeLogin();
    await loadAll();
    toast("Signed in.", "success");
  } catch (e2) {
    toast(e2.message || "Login failed.", "danger");
  }
});

(async () => {
  try {
    await loadAll();
  } catch (e) {
    els.sessionStatus.textContent = "Sign in required";
    toast(e.message || "Sign in required.", "danger");
  }
})();

