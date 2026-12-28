// صفحة تحليل المشاعر. النصوص كلها في i18n.js.

// شكل كل تصنيف (الاسم بيتترجم من i18n.js: label.Positive ...)
const LABELS = {
  Positive: { emoji: "😊", cls: "pos" },
  Neutral: { emoji: "😐", cls: "neu" },
  Negative: { emoji: "😠", cls: "neg" },
};

// ترتيب أعمدة النسب.
const BAR_ORDER = ["Positive", "Neutral", "Negative"];

const form = document.getElementById("form");
const textBox = document.getElementById("text");
const submitBtn = document.getElementById("submit");
const errorBox = document.getElementById("error");
const resultBox = document.getElementById("result");
const verdict = document.getElementById("verdict");
const bars = document.getElementById("bars");
const cleaned = document.getElementById("cleaned");


// ================= حد التجربة المجانية للزائر =================
// الزائر (من غير حساب) يحلل FREE_TRIES مرة بس، وبعدها يظهر له توست يطلب منه يسجّل.
// لتغيير العدد: غيّر الرقم تحت. لإلغاء الحد خالص: خليه 999999.
const FREE_TRIES = 5;
const TRIES_KEY = "guestTries";

// لما تربط الدخول الحقيقي: رجّع true لو اليوزر مسجّل دخوله (الحد بيتلغي له).
function isLoggedIn() {
  try { return !!(localStorage.getItem("token") || localStorage.getItem("user")); }
  catch (e) { return false; }
}

let memoryTries = 0; // احتياطي لو التخزين مش متاح
function getTries() {
  try { return Number(localStorage.getItem(TRIES_KEY)) || 0; }
  catch (e) { return memoryTries; }
}
function addTry() {
  memoryTries += 1;
  try { localStorage.setItem(TRIES_KEY, String(getTries() + 1)); } catch (e) {}
}
const limitReached = () => !isLoggedIn() && getTries() >= FREE_TRIES;

let modalEl = null, lastFocus = null;
function hideToast() {
  if (!modalEl) return;
  const el = modalEl;
  modalEl = null;
  document.removeEventListener("keydown", onModalKey);
  document.body.classList.remove("modal-open");
  el.classList.add("leaving");
  setTimeout(() => el.remove(), 220);
  if (lastFocus && lastFocus.focus) lastFocus.focus();
}
function onModalKey(e) {
  if (e.key === "Escape") { hideToast(); return; }
  if (e.key === "Tab" && modalEl) { // الفوكس يفضل جوه النافذة
    const items = modalEl.querySelectorAll("a, button");
    const first = items[0], last = items[items.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }
}
// نافذة دخول في نص الشاشة بعد انتهاء التجربة المجانية (إيميل + باسورد، وتحتها رابط إنشاء حساب)
function showToast() {
  if (modalEl) return;
  lastFocus = document.activeElement;
  modalEl = document.createElement("div");
  modalEl.className = "modal-backdrop";
  modalEl.innerHTML =
    '<div class="modal" tabindex="-1" role="dialog" aria-modal="true" aria-labelledby="modal-title">' +
      '<button type="button" class="modal-close" data-i18n-aria="toast.close"></button>' +
      '<h2 id="modal-title" data-i18n="nav.login"></h2>' +
      '<p class="modal-sub" data-i18n="toast.title"></p>' +
      '<form id="modal-form" novalidate>' +
        '<div class="field"><label for="m-identity" data-i18n="f.identity"></label>' +
          '<input id="m-identity" type="text" dir="auto" autocomplete="username" data-i18n-placeholder="ph.identity"></div>' +
        '<div class="field"><label for="m-password" data-i18n="f.password"></label>' +
          '<div class="pw-wrap"><input id="m-password" type="password" autocomplete="current-password" data-i18n-placeholder="ph.passwordLogin">' +
          '<button type="button" class="pw-toggle" data-i18n="pw.show"></button></div></div>' +
        '<p class="modal-error" id="m-error" role="alert" hidden></p>' +
        '<button type="submit" class="modal-btn" id="m-submit" data-i18n="nav.login"></button>' +
      '</form>' +
      '<p class="modal-alt"><span data-i18n="login.noaccount"></span><a href="register.html" data-i18n="modal.make"></a></p>' +
    '</div>';
  modalEl.addEventListener("click", (e) => { if (e.target === modalEl) hideToast(); });
  modalEl.querySelector(".modal-close").addEventListener("click", hideToast);
  document.body.appendChild(modalEl);
  document.body.classList.add("modal-open");
  I18N.apply(modalEl);
  document.addEventListener("keydown", onModalKey);

  const idInput = modalEl.querySelector("#m-identity"), pwInput = modalEl.querySelector("#m-password");
  const errEl = modalEl.querySelector("#m-error"), submitEl = modalEl.querySelector("#m-submit");
  const toggle = modalEl.querySelector(".pw-toggle");

  toggle.addEventListener("click", () => {
    const show = pwInput.type === "password";
    pwInput.type = show ? "text" : "password";
    toggle.dataset.i18n = show ? "pw.hide" : "pw.show";
    I18N.apply(toggle);
  });

  const fail = (key) => { errEl.dataset.i18n = key; errEl.textContent = I18N.t(key); errEl.hidden = false; };

  modalEl.querySelector("#modal-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    errEl.hidden = true;
    const identity = idInput.value.trim(), password = pwInput.value;
    if (!identity || !password) { fail("modal.empty"); (identity ? pwInput : idInput).focus(); return; }
    submitEl.disabled = true;
    try {
      const res = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ identity, password, remember: true }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) { fail(res.status === 401 ? "modal.wrong" : "msg.generic"); return; }
      try {
        localStorage.setItem("token", data.token);
        localStorage.setItem("user", JSON.stringify(data.user || {}));
      } catch (err) {}
      hideToast();
      document.dispatchEvent(new Event("authchange")); // الشريط العلوي يعرض الحساب
      if (textBox.value.trim()) analyze(); // يكمّل تحليل الجملة اللي كانت مكتوبة
    } catch (err) {
      fail("msg.network");
    } finally {
      submitEl.disabled = false;
    }
  });

  idInput.focus();
}
// ==============================================================

let lastResult = null; // عشان نعيد عرض النتيجة لما اللغة تتغير

const labelName = (name) => (I18N.has("label." + name) ? I18N.t("label." + name) : name);

// message: مفتاح ترجمة، أو نص جاهز جاي من السيرفر
function showError(message) {
  if (I18N.has(message)) {
    errorBox.dataset.i18n = message;
    errorBox.textContent = I18N.t(message);
  } else {
    delete errorBox.dataset.i18n;
    errorBox.textContent = message;
  }
  errorBox.hidden = false;
  resultBox.hidden = true;
  if (window.Face3D) Face3D.reset();
}

function renderResult(data) {
  lastResult = data;
  if (window.Face3D) Face3D.set(data.scores);
  const main = LABELS[data.label] || { emoji: "", cls: "neu" };

  resultBox.className = "card result " + main.cls;
  let verdictText = (labelName(data.label) + " " + main.emoji).trim();
  if (data.sarcasm) {
    const spct = typeof data.sarcasm_score === "number" ? " " + Math.round(data.sarcasm_score * 100) + "%" : "";
    const tag = (typeof I18N !== "undefined" && I18N.lang === "en") ? "Sarcasm" : "سخرية";
    verdictText += " (" + tag + spct + ")";
  }
  verdict.textContent = verdictText;
  cleaned.textContent = data.cleaned_text;

  bars.replaceChildren();
  const order = BAR_ORDER.filter((name) => name in data.scores);
  for (const name of order) {
    const info = LABELS[name] || { cls: "neu" };
    const percent = data.scores[name] * 100;

    const row = document.createElement("li");

    const label = document.createElement("span");
    label.textContent = labelName(name);

    const track = document.createElement("span");
    track.className = "track";
    const fill = document.createElement("span");
    fill.className = "fill " + info.cls;
    track.appendChild(fill);

    const value = document.createElement("span");
    value.className = "pct";
    value.textContent = percent.toFixed(1) + "%";

    row.append(label, track, value);
    bars.appendChild(row);

    // نظبط العرض في الفريم الجاي عشان العمود يتحرك من الصفر.
    requestAnimationFrame(() => { fill.style.width = percent + "%"; });
  }

  resultBox.hidden = false;
}

function setBusy(busy) {
  if (window.Face3D) Face3D.thinking(busy);
  submitBtn.disabled = busy;
  submitBtn.dataset.i18n = busy ? "index.loading" : "index.submit";
  I18N.apply(submitBtn);
}

async function analyze() {
  const text = textBox.value.trim();
  if (!text) {
    showError("err.empty");
    textBox.focus();
    return;
  }

  if (limitReached()) {   // جرّب قبل كده: لازم يسجّل
    showToast();
    return;
  }

  errorBox.hidden = true;
  setBusy(true);

  try {
    // لو اليوزر داخل، نبعت التوكن عشان التحليل يتسجّل في "آخر التحليلات".
    const headers = { "Content-Type": "application/json" };
    try { const token = localStorage.getItem("token"); if (token) headers.Authorization = "Bearer " + token; } catch (e) {}
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers,
      body: JSON.stringify({ text }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      showError(typeof data.detail === "string" ? data.detail : "err.analyze");
      return;
    }
    renderResult(data);
    if (!isLoggedIn()) addTry();   // نحسب التجربة بعد ما التحليل ينجح بس
  } catch (err) {
    showError("err.server");
  } finally {
    setBusy(false);
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  analyze();
});

// Enter بيحلل على طول، وShift+Enter بينزل سطر جديد.
textBox.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    analyze();
  }
});

// الخانة بتكبر مع الكتابة (من غير مقبض السحب).
function fitBox() {
  textBox.style.height = "auto";
  textBox.style.height = Math.min(textBox.scrollHeight + 2, 260) + "px";
}
textBox.addEventListener("input", fitBox);

// أزرار الأمثلة بتملا الخانة وتحلل على طول.
document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    textBox.value = chip.dataset.text;
    fitBox();
    analyze();
  });
});

// جاي من صفحة آخر التحليلات (index.html?q=...): نملا الخانة بالجملة من غير ما نحلل.
try {
  const q = new URLSearchParams(location.search).get("q");
  if (q) { textBox.value = q.slice(0, 1000); fitBox(); textBox.focus(); history.replaceState(null, "", location.pathname); }
} catch (e) {}

// لما اللغة تتغير: نعيد رسم النتيجة بأسماء التصنيفات باللغة الجديدة.
document.addEventListener("langchange", () => {
  if (lastResult && !resultBox.hidden) renderResult(lastResult);
});
