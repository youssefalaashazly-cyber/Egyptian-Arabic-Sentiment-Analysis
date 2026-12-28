// نافذة تأكيد صغيرة (بتستخدم نفس شكل نافذة الدخول). لازم يتحمّل بعد i18n.js.
// UI.confirm({ title, body, ok, danger, password, onOk }) -> Promise<boolean>
//   title / body / ok: مفاتيح ترجمة.  password: true يضيف خانة باسورد.
//   onOk(password): دالة async ترجّع مفتاح خطأ (النافذة تفضل مفتوحة) أو null (تتقفل ويرجع true).
const UI = (() => {
  function confirm({ title, body, ok = "cf.ok", danger = false, password = false, onOk }) {
    return new Promise((resolve) => {
      const lastFocus = document.activeElement;
      const el = document.createElement("div");
      el.className = "modal-backdrop";
      el.innerHTML =
        '<div class="modal" tabindex="-1" role="alertdialog" aria-modal="true" aria-labelledby="cf-title" aria-describedby="cf-body">' +
          '<h2 id="cf-title" data-i18n="' + title + '"></h2>' +
          '<p id="cf-body" class="modal-sub" data-i18n="' + body + '"></p>' +
          (password
            ? '<div class="field"><div class="pw-wrap"><input id="cf-pw" type="password" autocomplete="current-password" data-i18n-placeholder="ph.passwordLogin">' +
              '<button type="button" class="pw-toggle" data-target="cf-pw" data-i18n="pw.show"></button></div></div>'
            : "") +
          '<p class="modal-error" id="cf-error" role="alert" hidden></p>' +
          '<div class="cf-actions">' +
            '<button type="button" class="cf-cancel" data-i18n="cf.cancel"></button>' +
            '<button type="button" class="cf-ok' + (danger ? " danger" : "") + '" data-i18n="' + ok + '"></button>' +
          "</div>" +
        "</div>";
      document.body.appendChild(el);
      document.body.classList.add("modal-open");
      I18N.apply(el);

      const okBtn = el.querySelector(".cf-ok"), cancelBtn = el.querySelector(".cf-cancel");
      const pw = el.querySelector("#cf-pw"), errEl = el.querySelector("#cf-error");

      function close(result) {
        document.removeEventListener("keydown", onKey);
        document.body.classList.remove("modal-open");
        el.classList.add("leaving");
        setTimeout(() => el.remove(), 200);
        if (lastFocus && lastFocus.focus) lastFocus.focus();
        resolve(result);
      }
      function onKey(e) {
        if (e.key === "Escape") close(false);
        if (e.key === "Tab") { // الفوكس يفضل جوه النافذة
          const items = Array.from(el.querySelectorAll("input, button")).filter((n) => !n.disabled);
          const first = items[0], last = items[items.length - 1];
          if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
          else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
        }
      }
      async function submit() {
        errEl.hidden = true;
        if (password && !pw.value) { errEl.dataset.i18n = "e.password.required"; errEl.textContent = I18N.t("e.password.required"); errEl.hidden = false; pw.focus(); return; }
        okBtn.disabled = true;
        try {
          const errKey = onOk ? await onOk(password ? pw.value : undefined) : null;
          if (errKey) { errEl.dataset.i18n = errKey; errEl.textContent = I18N.t(errKey); errEl.hidden = false; if (pw) pw.focus(); return; }
          close(true);
        } finally { okBtn.disabled = false; }
      }

      el.addEventListener("click", (e) => { if (e.target === el) close(false); });
      cancelBtn.addEventListener("click", () => close(false));
      okBtn.addEventListener("click", submit);
      if (pw) pw.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); submit(); } });
      document.addEventListener("keydown", onKey);
      (pw || cancelBtn).focus();
    });
  }
  return { confirm };
})();
