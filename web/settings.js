// صفحة الإعدادات: اللغة، المظهر (محفوظ في المتصفح)، الخصوصية والأمان (محفوظ في حسابك على السيرفر).
const errorBox = $("form-error"), successBox = $("form-success");
const saved = () => Auth.show(successBox, "st.saved");

// ---------- اللغة ----------
const langSel = $("lang-select");
langSel.value = I18N.lang;
langSel.addEventListener("change", () => I18N.setLang(langSel.value));
document.addEventListener("langchange", () => { langSel.value = I18N.lang; });

// ---------- المظهر ----------
const seg = $("font-seg");
function paintSize() {
  const size = Prefs.get().fontSize;
  seg.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.size === size)));
}
seg.addEventListener("click", (e) => {
  const b = e.target.closest("button[data-size]");
  if (!b) return;
  Prefs.set({ fontSize: b.dataset.size });
  paintSize();
  saved();
});
paintSize();

const face = $("face-switch"), motion = $("motion-switch");
face.checked = Prefs.get().face3d;
motion.checked = Prefs.get().reduceMotion;
face.addEventListener("change", () => { Prefs.set({ face3d: face.checked }); saved(); });
motion.addEventListener("change", () => { Prefs.set({ reduceMotion: motion.checked }); saved(); });

// ---------- الخصوصية (بتتخزّن على السيرفر) ----------
const hist = $("history-switch");
hist.disabled = true;
Acct.api("GET", "/api/settings")
  .then((r) => { if (r.ok) hist.checked = !!r.data.save_history; })
  .catch(() => {})
  .finally(() => { hist.disabled = false; });

hist.addEventListener("change", async () => {
  const want = hist.checked;
  try {
    const r = await Acct.api("POST", "/api/settings", { save_history: want });
    if (!r.ok) throw new Error("save failed");
    saved();
  } catch (e) {
    hist.checked = !want; // رجّع الزرار زي ما كان لو الحفظ فشل
    Auth.show(errorBox, e instanceof TypeError ? "msg.network" : "msg.generic");
  }
});

$("clear-history").addEventListener("click", () => {
  UI.confirm({
    title: "cf.clearTitle", body: "cf.clearBody", ok: "st.clearHistory", danger: true,
    onOk: async () => {
      try { const r = await Acct.api("DELETE", "/api/history"); return r.ok ? null : "msg.generic"; }
      catch (e) { return "msg.network"; }
    },
  }).then((done) => { if (done) Auth.show(successBox, "st.cleared"); });
});

// ---------- الأمان ----------
$("logout-all").addEventListener("click", async () => {
  try {
    const r = await Acct.api("POST", "/api/logout-all");
    if (!r.ok) { Auth.show(errorBox, "msg.generic"); return; }
    Acct.write("token", r.data.token); // الجهاز ده بياخد جلسة جديدة
    Auth.show(successBox, "st.logoutAllDone");
  } catch (e) { Auth.show(errorBox, "msg.network"); }
});

$("delete-account").addEventListener("click", () => {
  UI.confirm({
    title: "cf.deleteTitle", body: "cf.deleteBody", ok: "cf.deleteBtn", danger: true, password: true,
    onOk: async (password) => {
      try {
        const r = await Acct.api("POST", "/api/delete-account", { password });
        if (r.status === 403) return "acc.wrong";
        return r.ok ? null : "msg.generic";
      } catch (e) { return "msg.network"; }
    },
  }).then((done) => {
    if (!done) return;
    Acct.drop();
    window.location.href = "index.html";
  });
});
