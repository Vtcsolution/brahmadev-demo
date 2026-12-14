// The demo page: a WhatsApp-style chat with the AI, and the dashboard the shop's team would see.
const $ = (id) => document.getElementById(id);
const qs = new URLSearchParams(location.search);
let visitor = qs.get("v") || localStorage.getItem("brahmadev-visitor") || "";
let intro = "", greeting = "", messages = [], busy = false, board = null;

const STATUS = { booked: "Booked", confirmed: "Confirmed", done: "Done" };
const ICON = {
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
  ticks: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12.5l4 4L15 7.5M10 15.5l1 1L20 7.5"/></svg>',
  person: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/></svg>',
};
const TRIES = ["I need a laptop for office work under Rs 60,000", "What does a 4 camera CCTV system cost?", "My laptop is not switching on",
  "Which printer is best for a small shop?", "I want 10 computers for my office", "Book a CCTV service visit"];
const CHIPS = ["Laptop under Rs 60,000", "CCTV price", "Book a repair visit", "Printer for a shop"];
const CHIP_TEXT = { "Laptop under Rs 60,000": TRIES[0], "CCTV price": TRIES[1], "Book a repair visit": TRIES[2], "Printer for a shop": TRIES[3] };

function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined && text !== null) n.textContent = text;
  return n;
}
function icon(name) { const s = el("span"); s.innerHTML = ICON[name]; return s.firstChild; }
async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : undefined);
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.detail || "error");
  return d;
}
function clock(iso) {
  const d = iso ? new Date(iso) : new Date();
  return isNaN(d) ? "" : d.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", hour12: false });
}
function when(day, slot) {
  const d = new Date(`${day}T12:00:00`);
  return `${isNaN(d) ? day : d.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" })}, ${slot}`;
}
function rows(pairs) {
  const dl = el("dl");
  for (const [k, v] of pairs) if (v) dl.append(el("dt", "", k), el("dd", "", String(v)));
  return dl;
}

// ---------------------------------------------------------------- the chat
function draw(m) {
  const d = m.data || {};
  if (m.kind === "booked") {
    const c = el("div", "cardmsg"), h = el("div", "ch");
    h.append(icon("check"), el("span", "", "Visit booked"), el("span", "ref", d.ref));
    c.append(h, rows([["Service", d.service_label], ["Name", d.name], ["Area", d.area], ["Address", d.address], ["When", when(d.day, d.slot)], ["Needed", d.details], ["Cost", d.estimate]]),
      el("p", "foot", "The technician calls before arriving."));
    return c;
  }
  if (m.kind === "lead") {
    const c = el("div", "cardmsg lead"), h = el("div", "ch");
    h.append(icon("person"), el("span", "", "Lead saved for the sales team"));
    c.append(h, rows([["Name", d.name], ["Wants", d.interest], ["Budget", d.budget], ["Quantity", d.quantity], ["Note", d.note]]));
    return c;
  }
  const b = el("div", `bubble ${m.from === "me" ? "me" : "them"}${m.kind === "notice" ? " notice" : ""}`);
  b.append(document.createTextNode(m.text));
  const meta = el("span", "meta", clock(m.at));
  if (m.from === "me") meta.append(icon("ticks"));
  b.append(meta);
  return b;
}
function renderChat() {
  const box = $("msgs"), nodes = [el("div", "day", "Today")];
  if (intro) nodes.push(draw({ from: "them", kind: "text", text: intro, at: "" }));
  if (greeting) nodes.push(draw({ from: "them", kind: "text", text: greeting, at: "" }));
  for (const m of messages) nodes.push(draw(m));
  if (busy) { const t = el("div", "bubble them typing"); t.append(el("i"), el("i"), el("i")); nodes.push(t); }
  box.replaceChildren(...nodes);
  box.scrollTop = box.scrollHeight;
}
async function send(text) {
  text = (text || "").trim();
  if (!text || busy || !visitor) return;
  const mine = { id: "sending", from: "me", kind: "text", text, at: new Date().toISOString() };
  messages.push(mine);
  busy = true;
  renderChat();
  try {
    const d = await api("/chat/send", { visitor, text });
    messages = messages.filter((m) => m !== mine);
    if (!(d.messages || []).some((m) => m.from === "me")) messages.push({ ...mine, id: `local-${Date.now()}` });
    for (const m of d.messages || []) if (!messages.some((x) => x.id === m.id)) messages.push(m);
  } catch {
    mine.id = `local-${Date.now()}`;
    messages.push({ id: `err-${Date.now()}`, from: "them", kind: "notice", text: "Could not send. Check your connection and try again.", at: new Date().toISOString() });
  }
  busy = false;
  renderChat();
  loadDashboard();
}
function ask(text) {
  if (window.innerWidth < 940) $("chat-col").scrollIntoView({ behavior: "smooth", block: "start" });
  send(text);
}
$("say").addEventListener("submit", (e) => { e.preventDefault(); const t = $("text").value; $("text").value = ""; send(t); });
$("chips").replaceChildren(...CHIPS.map((c) => { const b = el("button", "chip", c); b.type = "button"; b.addEventListener("click", () => send(CHIP_TEXT[c])); return b; }));
$("tries").replaceChildren(...TRIES.map((t) => { const b = el("button", "try", t); b.type = "button"; b.addEventListener("click", () => ask(t)); return b; }));

// ---------------------------------------------------------------- the dashboard
async function loadDashboard() {
  try { board = await api(`/api/dashboard?visitor=${encodeURIComponent(visitor)}`); } catch { return; }
  const s = board.stats;
  $("stats").replaceChildren(...[["Service visits", s.visits], ["Waiting to confirm", s.waiting], ["Sales leads", s.leads], ["Hot leads", s.hot]]
    .map(([k, v]) => { const c = el("div", "stat"); c.append(el("b", "", String(v)), el("span", "", k)); return c; }));
  $("visits").replaceChildren(...board.visits.map((v) => {
    const r = el("tr", v.yours ? "yours" : "");
    const ref = el("td", "c-ref", v.ref);
    if (v.yours) ref.append(" ", el("span", "tag", "Yours"));
    const cust = el("td", "c-cust", v.name);
    cust.append(el("span", "sub2", v.area));
    const st = el("td", "c-status");
    st.append(el("span", `pill ${v.status}`, STATUS[v.status] || v.status));
    r.append(ref, cust, el("td", "c-total", v.service_label), el("td", "c-items", v.details), el("td", "c-pickup", when(v.day, v.slot)), st);
    return r;
  }));
  $("leads").replaceChildren(...board.leads.map((x) => {
    const c = el("div", `lead-card${x.yours ? " yours" : ""}`), top = el("div", "top");
    top.append(el("span", `pill ${x.heat}`, x.heat === "hot" ? "Hot" : "Warm"));
    if (x.yours) top.append(el("span", "tag", "Yours"));
    c.append(top, el("b", "", x.name), el("p", "", [x.interest, x.quantity && `Qty ${x.quantity}`].filter(Boolean).join(" · ")),
      el("p", "", [x.budget, x.phone].filter(Boolean).join(" · ")));
    if (x.note) c.append(el("p", "", x.note));
    return c;
  }));
}
$("refresh").addEventListener("click", loadDashboard);

(async function boot() {
  renderChat();
  try {
    const cfg = await api("/api/config"), g = cfg.greatodeal || {};
    $("gd-wa").href = g.whatsapp ? `https://wa.me/${g.whatsapp}?text=${encodeURIComponent("Hello, I saw the AI assistant demo.")}` : (g.url || "#");
  } catch { /* the footer link stays empty */ }
  try {
    const d = await api("/chat/start", { visitor });
    visitor = d.visitor;
    localStorage.setItem("brahmadev-visitor", visitor);
    intro = d.intro || "";
    greeting = d.greeting;
    messages = d.messages || [];
  } catch { greeting = ""; }
  renderChat();
  loadDashboard();
})();
