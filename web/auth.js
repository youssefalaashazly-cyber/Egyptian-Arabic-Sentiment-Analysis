// auth.js: الكود المشترك بين صفحات الحساب (تسجيل، نسيت الباسورد، باسورد جديد).
// وهو اللي هتستخدمه زينب في صفحة الدخول كمان.

// ================= الإعداد الوحيد المشترك =================
// DEMO = true  → الصفحات بتشتغل بشكلها كامل من غير سيرفر (ومفيش حاجة بتتخزن).
// DEMO = false → الصفحات بتكلّم السيرفر فعلًا.
const DEMO = false;
// ==========================================================

const $ = (id) => document.getElementById(id);

const Auth = {
  // ---------- قواعد التحقق: بترجّع مفتاح رسالة الخطأ، أو "" لو سليم ----------
  rules: {
    username(v) {
      if (!v) return "e.username.required";
      if (v.length < 3) return "e.username.short";
      // أي لغة (عربي/إنجليزي/غيره) + أرقام + _ ، ومسافة واحدة بين الكلمات. مفيش إيموجي ولا رموز.
      if (!/^[\p{L}\p{M}\p{N}_]+(?: [\p{L}\p{M}\p{N}_]+)*$/u.test(v)) return "e.username.chars";
      return "";
    },
    email(v) {
      if (!v) return "e.email.required";
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v)) return "e.email.invalid";
      return "";
    },
    password(v) {
      if (!v) return "e.password.required";
      if (v.length < 8) return "e.password.short";
      if (!/\p{L}/u.test(v) || !/\p{N}/u.test(v)) return "e.password.mix";
      return "";
    },
    confirm(v) {
      if (!v) return "e.confirm.required";
      if (v !== $("password").value) return "e.confirm.mismatch";
      return "";
    },
  },

  // ---------- عرض/مسح خطأ حقل (الرسالة بتتترجم لوحدها لو اللغة اتغيرت) ----------
  setError(name, key) {
    const input = $(name), el = $(name + "-error");
    if (key) {
      input.setAttribute("aria-invalid", "true");
      el.dataset.i18n = key;
      el.textContent = I18N.t(key);
      el.hidden = false;
    } else {
      if (input.value) input.setAttribute("aria-invalid", "false");
      else input.removeAttribute("aria-invalid");
      delete el.dataset.i18n;
      el.hidden = true;
    }
  },

  validate(name) {
    const rule = this.rules[name];
    if (!rule) return true; // حقل من غير قاعدة تحقق (زي الدخول بالإيميل أو الاسم)
    const raw = $(name).value;
    const key = rule.call(this.rules, name === "password" || name === "confirm" ? raw : raw.trim());
    this.setError(name, key);
    return !key;
  },

  // بتفحص كل الحقول، وتركّز على أول حقل غلط.
  validateAll(names) {
    const bad = names.filter((n) => !this.validate(n));
    if (bad.length) $(bad[0]).focus();
    return bad.length === 0;
  },

  // ---------- ربط الحقول: تحقق عند الخروج منها وأثناء الكتابة + زر إظهار الباسورد ----------
  bind(names) {
    for (const n of names) {
      const input = $(n);
      input.addEventListener("blur", () => { if (input.value) this.validate(n); });
      input.addEventListener("input", () => {
        if (input.getAttribute("aria-invalid") === "true") this.validate(n);
        if (n === "password" && names.includes("confirm") && $("confirm").value) this.validate("confirm");
      });
    }
  },

  // ---------- قوة الباسورد ----------
  strength(pw) {
    if (!pw) return 0;
    let score = 0;
    if (pw.length >= 8) score++;
    if (pw.length >= 12) score++;
    if (/[\p{Ll}\p{Lo}]/u.test(pw) && /\p{Lu}/u.test(pw)) score++;
    if (/\p{N}/u.test(pw) && /[^\p{L}\p{N}]/u.test(pw)) score++;
    if (pw.length < 8) score = Math.min(score, 1);
    return Math.max(score, 1);
  },

  updateStrength(fillEl, textEl, pw) {
    const score = this.strength(pw);
    fillEl.className = score ? "s" + score : "";
    if (score) {
      textEl.dataset.i18n = "strength." + score;
      textEl.textContent = I18N.t("strength." + score);
    } else {
      delete textEl.dataset.i18n;
      textEl.textContent = "";
    }
  },

  // ---------- رسايل أعلى النموذج ----------
  show(el, key, html) {
    el.removeAttribute("data-i18n");
    el.removeAttribute("data-i18n-html");
    el.setAttribute(html ? "data-i18n-html" : "data-i18n", key);
    I18N.apply(el);
    el.hidden = false;
  },
  hide(...els) { els.forEach((el) => { el.hidden = true; }); },

  // زر الإرسال: بيتقفل وبيعرض "جارٍ…" أثناء الانتظار
  busy(btn, on, idleKey, busyKey) {
    btn.disabled = on;
    btn.dataset.i18n = on ? busyKey : idleKey;
    I18N.apply(btn);
  },

  redirect(url, ms = 1500) { setTimeout(() => { window.location.href = url; }, ms); },

  // ---------- الإرسال للسيرفر (أو تمثيل الإرسال لو DEMO) ----------
  async post(url, payload) {
    if (DEMO) {
      await new Promise((r) => setTimeout(r, 600));
      return { ok: true, status: 200, data: {} };
    }
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    let data = await response.json().catch(() => ({}));
    if (data && data.detail && typeof data.detail === "object" && !Array.isArray(data.detail)) data = data.detail;
    return { ok: response.ok, status: response.status, data };
  },
};

// زرار إظهار/إخفاء الباسورد: مستمع واحد على الصفحة كلها، فبيشتغل مع أي زرار .pw-toggle
// (حتى لو اتضاف بعد تحميل الصفحة أو في خطوة كانت مخفية).
document.addEventListener("click", (event) => {
  const btn = event.target.closest(".pw-toggle");
  if (!btn) return;
  event.preventDefault();
  const input = $(btn.dataset.target);
  if (!input) return;
  const show = input.type === "password";
  input.type = show ? "text" : "password";
  btn.dataset.i18n = show ? "pw.hide" : "pw.show";
  btn.dataset.i18nAria = show ? "pw.hideAria" : "pw.showAria";
  I18N.apply(btn);
});
