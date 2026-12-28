// صفحة آخر التحليلات: الجمل اللي حلّلتها، مع إحصائية سريعة، ومسح واحدة أو الكل.
const errorBox = $("form-error"), successBox = $("form-success");
const PAGE = 20;
const EMOJI = { Positive: "😊", Neutral: "😐", Negative: "😠" };
const CLS = { Positive: "pos", Neutral: "neu", Negative: "neg" };

const list = $("hs-list");
let items = [];
let total = 0;
let saveOn = true;
let filter = "";      // "" = الكل، أو Positive / Neutral / Negative
let allTotal = 0;     // عدد كل التحليلات (من غير فلتر)
let stats = {};

const labelName = (n) => (I18N.has("label." + n) ? I18N.t("label." + n) : n);

function renderStats() {
  $("st-total").textContent = Acct.number(stats.total || 0);
  $("st-pos").textContent = Acct.number(stats.Positive || 0);
  $("st-neu").textContent = Acct.number(stats.Neutral || 0);
  $("st-neg").textContent = Acct.number(stats.Negative || 0);
  document.querySelectorAll(".hs-tile").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.filter === filter)));
}

function row(it) {
  const li = document.createElement("li");
  li.className = "hs-item " + (CLS[it.label] || "neu");
  li.dataset.id = it.id;

  const badge = document.createElement("span");
  badge.className = "hs-badge";
  badge.textContent = (EMOJI[it.label] || "") + " " + labelName(it.label);

  const conf = document.createElement("span");
  conf.className = "hs-conf";
  const top = it.scores[it.label];
  if (typeof top === "number") conf.textContent = I18N.t("hs.conf") + " " + Math.round(top * 100) + "%";

  const time = document.createElement("time");
  time.className = "hs-time";
  time.dateTime = it.created_at;
  time.textContent = Acct.timeAgo(it.created_at);
  time.title = new Date(it.created_at).toLocaleString(I18N.lang === "ar" ? "ar-EG" : "en-US");

  const meta = document.createElement("div");
  meta.className = "hs-meta";
  meta.append(badge, conf, time);

  const text = document.createElement("p");
  text.className = "hs-text";
  text.dir = "auto";
  text.textContent = it.text;

  const again = document.createElement("a");
  again.className = "ghost as-link small";
  again.href = "index.html?q=" + encodeURIComponent(it.text);
  again.textContent = I18N.t("hs.again");
  again.dataset.i18n = "hs.again";

  const del = document.createElement("button");
  del.type = "button";
  del.className = "ghost danger small";
  del.dataset.i18n = "hs.delete";
  del.textContent = I18N.t("hs.delete");
  del.addEventListener("click", () => remove(it.id));

  const actions = document.createElement("div");
  actions.className = "hs-actions";
  actions.append(again, del);

  li.append(meta, text, actions);
  return li;
}

function render() {
  list.replaceChildren(...items.map(row));
  const empty = items.length === 0;
  $("hs-stats").hidden = allTotal === 0;
  $("hs-empty").hidden = !empty;
  $("hs-foot").hidden = empty;
  $("hs-more").hidden = items.length >= total;
  if (empty) {
    const filtered = allTotal > 0 && filter;   // في تحليلات، بس مفيش من النوع ده
    const key = filtered ? "hs.noneKind" : saveOn ? "hs.empty" : "hs.emptyOff";
    const t = $("hs-empty-text"), l = $("hs-empty-link");
    t.dataset.i18n = key; t.textContent = I18N.t(key);
    l.hidden = !!filtered;
    l.href = saveOn ? "index.html" : "settings.html";
    l.dataset.i18n = saveOn ? "hs.analyze" : "hs.settings";
    l.textContent = I18N.t(l.dataset.i18n);
  }
}

async function load(more) {
  try {
    const r = await Acct.api("GET", "/api/history?limit=" + PAGE + "&offset=" + (more ? items.length : 0) +
      (filter ? "&label=" + filter : ""));
    if (!r.ok) { Auth.show(errorBox, "msg.generic"); return; }
    items = more ? items.concat(r.data.items) : r.data.items;
    stats = r.data.stats;
    allTotal = stats.total || 0;
    total = filter ? (stats[filter] || 0) : allTotal;
    renderStats();
    render();
  } catch (e) { Auth.show(errorBox, "msg.network"); }
}

async function remove(id) {
  try {
    const r = await Acct.api("DELETE", "/api/history/" + id);
    if (!r.ok && r.status !== 404) { Auth.show(errorBox, "msg.generic"); return; }
    await load(false);
    Auth.show(successBox, "hs.deleted");
  } catch (e) { Auth.show(errorBox, "msg.network"); }
}

// الضغط على مربع من فوق بيعرض التحليلات من النوع ده بس (والضغط على "الكل" بيرجّعها كلها)
$("hs-stats").addEventListener("click", (e) => {
  const b = e.target.closest(".hs-tile");
  if (!b || b.dataset.filter === filter) return;
  filter = b.dataset.filter;
  load(false);
});

$("hs-more").addEventListener("click", () => load(true));
$("hs-clear").addEventListener("click", () => {
  UI.confirm({
    title: "cf.clearTitle", body: "cf.clearBody", ok: "hs.clear", danger: true,
    onOk: async () => {
      try { const r = await Acct.api("DELETE", "/api/history"); return r.ok ? null : "msg.generic"; }
      catch (e) { return "msg.network"; }
    },
  }).then((done) => { if (done) { Auth.show(successBox, "st.cleared"); load(false); } });
});

document.addEventListener("langchange", render);

Acct.api("GET", "/api/settings").then((r) => { if (r.ok) { saveOn = !!r.data.save_history; render(); } }).catch(() => {});
load(false);
