const API_BASE = ""; // same-origin
const STORAGE_KEY = "pos_access_token";

const els = {
  menuGrid: document.getElementById("menuGrid"),
  menuHint: document.getElementById("menuHint"),
  menuSearch: document.getElementById("menuSearch"),
  reloadMenuBtn: document.getElementById("reloadMenuBtn"),
  categoryChips: document.getElementById("categoryChips"),

  orderList: document.getElementById("orderList"),
  totalAmount: document.getElementById("totalAmount"),
  orderCountBadge: document.getElementById("orderCountBadge"),

  payBtn: document.getElementById("payBtn"),
  clearBtn: document.getElementById("clearBtn"),

  toast: document.getElementById("toast"),

  sessionStatus: document.getElementById("sessionStatus"),
  openLoginBtn: document.getElementById("openLoginBtn"),
  loginDialog: document.getElementById("loginDialog"),
  closeLoginBtn: document.getElementById("closeLoginBtn"),
  loginForm: document.getElementById("loginForm"),
  emailInput: document.getElementById("emailInput"),
  passwordInput: document.getElementById("passwordInput"),
  tokenInput: document.getElementById("tokenInput"),
  saveTokenBtn: document.getElementById("saveTokenBtn"),
};

/** @type {Map<number, {id:number, name:string, price:number, category:string, is_available:boolean}>} */
const menuById = new Map();

/** @type {Map<number, {menu_item_id:number, name:string, unit_price:number, quantity:number}>} */
const order = new Map();

let activeCategory = "All";
let toastTimer = null;

/** @type {WebSocket | null} */
let ws = null;
let reconnectTimer = null;
let lastCreatedOrderId = null;

function getToken() {
  return localStorage.getItem(STORAGE_KEY) || "";
}

function setToken(token) {
  if (token) localStorage.setItem(STORAGE_KEY, token);
  else localStorage.removeItem(STORAGE_KEY);
  renderSession();
  if (token) connectWs();
}

function money(n) {
  const v = Number(n || 0);
  return v.toLocaleString(undefined, { style: "currency", currency: "USD" });
}

function toast(msg, type = "info") {
  els.toast.textContent = msg;
  els.toast.classList.add("is-visible");
  els.toast.style.color =
    type === "success"
      ? "rgba(31,191,117,0.95)"
      : type === "danger"
        ? "rgba(255,59,92,0.95)"
        : "rgba(231,236,255,0.92)";

  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => els.toast.classList.remove("is-visible"), 1800);
}

async function apiFetch(path, { method = "GET", body } = {}) {
  const headers = { "Content-Type": "application/json" };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, {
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

function computeOrderTotal() {
  let total = 0;
  for (const line of order.values()) total += line.unit_price * line.quantity;
  return total;
}

function renderSession() {
  const token = getToken();
  els.sessionStatus.textContent = token ? "Signed in" : "Not signed in";
  els.openLoginBtn.textContent = token ? "TOKEN" : "SIGN IN";
}

function renderMenu(filterText = "") {
  const q = filterText.trim().toLowerCase();

  const items = Array.from(menuById.values()).filter((it) => {
    if (!it.is_available) return false;
    if (activeCategory !== "All" && it.category !== activeCategory) return false;
    if (!q) return true;
    return `${it.name} ${it.category}`.toLowerCase().includes(q);
  });

  els.menuGrid.innerHTML = "";
  for (const it of items) {
    const card = document.createElement("div");
    card.className = "card";

    const name = document.createElement("div");
    name.className = "card__name";
    name.textContent = it.name;

    const meta = document.createElement("div");
    meta.className = "card__meta";
    meta.innerHTML = `<span>${it.category}</span><span class="card__price">${money(it.price)}</span>`;

    const btnRow = document.createElement("div");
    btnRow.className = "btnRow";
    const btn = document.createElement("button");
    btn.className = "btn btn--blue btn--lg";
    btn.type = "button";
    btn.textContent = "+";
    btn.addEventListener("click", () => addToOrder(it.id));
    btnRow.appendChild(btn);

    card.appendChild(name);
    card.appendChild(meta);
    card.appendChild(btnRow);
    els.menuGrid.appendChild(card);
  }

  els.menuHint.textContent = items.length ? "" : "No items found. Try clearing search or reload menu.";
}

function renderCategories() {
  const categories = Array.from(new Set(Array.from(menuById.values()).map((i) => i.category))).sort((a, b) =>
    a.localeCompare(b),
  );
  categories.unshift("All");

  els.categoryChips.innerHTML = "";
  for (const c of categories) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "chip";
    b.setAttribute("aria-pressed", String(c === activeCategory));
    b.textContent = c;
    b.addEventListener("click", () => {
      activeCategory = c;
      renderCategories();
      renderMenu(els.menuSearch.value);
    });
    els.categoryChips.appendChild(b);
  }
}

function renderOrder() {
  els.orderList.innerHTML = "";

  const lines = Array.from(order.values()).sort((a, b) => a.name.localeCompare(b.name));
  for (const line of lines) {
    const row = document.createElement("div");
    row.className = "line";

    const left = document.createElement("div");
    const name = document.createElement("div");
    name.className = "line__name";
    name.textContent = line.name;
    const sub = document.createElement("div");
    sub.className = "line__sub";
    sub.textContent = `${money(line.unit_price)} each`;
    left.appendChild(name);
    left.appendChild(sub);

    const controls = document.createElement("div");
    controls.className = "line__controls";

    const minus = document.createElement("button");
    minus.className = "iconBtn";
    minus.type = "button";
    minus.textContent = "−";
    minus.addEventListener("click", () => changeQty(line.menu_item_id, -1));

    const qty = document.createElement("div");
    qty.className = "qty";
    qty.textContent = String(line.quantity);

    const plus = document.createElement("button");
    plus.className = "iconBtn";
    plus.type = "button";
    plus.textContent = "+";
    plus.addEventListener("click", () => changeQty(line.menu_item_id, 1));

    const remove = document.createElement("button");
    remove.className = "iconBtn iconBtn--danger";
    remove.type = "button";
    remove.textContent = "✕";
    remove.addEventListener("click", () => removeLine(line.menu_item_id));

    controls.appendChild(minus);
    controls.appendChild(qty);
    controls.appendChild(plus);
    controls.appendChild(remove);

    row.appendChild(left);
    row.appendChild(controls);
    els.orderList.appendChild(row);
  }

  const total = computeOrderTotal();
  els.totalAmount.textContent = money(total);
  els.orderCountBadge.textContent = `${lines.reduce((n, l) => n + l.quantity, 0)} items`;
  els.payBtn.disabled = lines.length === 0 || !getToken();
}

function addToOrder(menuItemId) {
  const it = menuById.get(menuItemId);
  if (!it) return;
  const existing = order.get(menuItemId);
  if (existing) existing.quantity += 1;
  else {
    order.set(menuItemId, {
      menu_item_id: it.id,
      name: it.name,
      unit_price: Number(it.price),
      quantity: 1,
    });
  }
  renderOrder();
}

function changeQty(menuItemId, delta) {
  const line = order.get(menuItemId);
  if (!line) return;
  line.quantity += delta;
  if (line.quantity <= 0) order.delete(menuItemId);
  renderOrder();
}

function removeLine(menuItemId) {
  order.delete(menuItemId);
  renderOrder();
}

function clearOrder() {
  order.clear();
  renderOrder();
  toast("Order cleared.");
}

async function loadMenu() {
  els.reloadMenuBtn.disabled = true;
  try {
    // skeleton cards (fast perceived load)
    els.menuGrid.innerHTML = "";
    for (let i = 0; i < 12; i++) {
      const sk = document.createElement("div");
      sk.className = "card skeleton";
      sk.style.minHeight = "106px";
      els.menuGrid.appendChild(sk);
    }

    const items = await apiFetch("/menu-items?only_available=true");
    menuById.clear();
    for (const it of items) menuById.set(it.id, it);
    if (activeCategory !== "All" && !Array.from(menuById.values()).some((i) => i.category === activeCategory)) {
      activeCategory = "All";
    }
    renderCategories();
    renderMenu(els.menuSearch.value);
    toast(`Loaded ${items.length} items.`, "success");
  } catch (e) {
    toast(e.message || "Failed to load menu.", "danger");
  } finally {
    els.reloadMenuBtn.disabled = false;
  }
}

async function submitOrder() {
  const lines = Array.from(order.values());
  if (!lines.length) return;

  els.payBtn.disabled = true;
  try {
    const payload = {
      items: lines.map((l) => ({ menu_item_id: l.menu_item_id, quantity: l.quantity })),
    };
    const created = await apiFetch("/orders", { method: "POST", body: payload });
    lastCreatedOrderId = created.id;
    const paid = await apiFetch(`/orders/${created.id}/pay`, {
      method: "PATCH",
      body: { method: "cash" },
    });
    toast(`Paid: ${paid.order_number} (${money(paid.total_amount)})`, "success");
    clearOrder();
  } catch (e) {
    toast(e.message || "Failed to create order.", "danger");
  } finally {
    renderOrder();
  }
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
  if (!token) return;

  if (ws) {
    try {
      ws.close();
    } catch {
      // ignore
    }
    ws = null;
  }

  try {
    ws = new WebSocket(wsUrl());
  } catch {
    return;
  }

  ws.onclose = () => scheduleReconnect();
  ws.onerror = () => {};
  ws.onmessage = (evt) => {
    let msg = null;
    try {
      msg = JSON.parse(evt.data);
    } catch {
      return;
    }
    if (msg?.type === "order_updated" && lastCreatedOrderId && msg.order_id === lastCreatedOrderId) {
      toast(`Order update: ${msg.order_number} → ${String(msg.status || "").toUpperCase()}`, "success");
    }
  };
}

// Wire up UI
renderSession();
renderMenu("");
renderOrder();
renderCategories();

els.openLoginBtn.addEventListener("click", () => openLogin());
els.closeLoginBtn.addEventListener("click", () => closeLogin());
els.reloadMenuBtn.addEventListener("click", () => loadMenu());
els.menuSearch.addEventListener("input", () => renderMenu(els.menuSearch.value));
els.clearBtn.addEventListener("click", () => clearOrder());
els.payBtn.addEventListener("click", () => submitOrder());

// Keyboard shortcuts (power users)
document.addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const tag = (document.activeElement?.tagName || "").toLowerCase();
  const isTyping = tag === "input" || tag === "textarea";

  if (!isTyping && e.key === "/") {
    e.preventDefault();
    els.menuSearch.focus();
    return;
  }
  if (!isTyping && (e.key === "Enter" || e.key === "p" || e.key === "P")) {
    if (!els.payBtn.disabled) submitOrder();
    return;
  }
  if (!isTyping && (e.key === "Escape" || e.key === "c" || e.key === "C")) {
    clearOrder();
    return;
  }
});

els.saveTokenBtn.addEventListener("click", () => {
  const token = (els.tokenInput.value || "").trim();
  setToken(token);
  closeLogin();
  if (token) loadMenu();
});

els.loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const email = (els.emailInput.value || "").trim();
  const password = els.passwordInput.value || "";
  try {
    await login(email, password);
    toast("Signed in.", "success");
    closeLogin();
    await loadMenu();
  } catch (err) {
    toast(err.message || "Login failed.", "danger");
  }
});

// Try auto-load when token already exists
if (getToken()) {
  connectWs();
  loadMenu();
}

