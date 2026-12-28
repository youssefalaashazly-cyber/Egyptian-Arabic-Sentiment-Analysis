// رسايل الخطأ والنجاح بتنزل من فوق زي نوتيفيكيشن، الصفحة بتتهز مع الخطأ،
// وبعد كام ثانية بتختفي بأنيميشن (أو بالضغط عليها).
(function () {
  const SHOW_MS = 5500, LEAVE_MS = 350;
  const els = Array.from(document.querySelectorAll(".error, .success"));
  if (!els.length) return;
  const timers = new WeakMap();
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function shake() {
    if (reduced) return;
    const targets = document.querySelectorAll(".wrap");
    targets.forEach((t) => { t.classList.remove("page-shake"); void t.offsetWidth; t.classList.add("page-shake"); });
    setTimeout(() => targets.forEach((t) => t.classList.remove("page-shake")), 600);
  }

  function hide(el) {
    if (el.hidden) return;
    el.classList.add("leaving");
    setTimeout(() => { el.classList.remove("leaving", "toast-live"); el.hidden = true; }, reduced ? 0 : LEAVE_MS);
  }

  function show(el) {
    el.classList.remove("leaving", "toast-live");
    void el.offsetWidth; // يعيد تشغيل الأنيميشن لو الرسالة اتغيّرت وهي ظاهرة
    el.classList.add("toast-live");
    if (el.classList.contains("error")) shake();
    clearTimeout(timers.get(el));
    timers.set(el, setTimeout(() => hide(el), SHOW_MS));
  }

  els.forEach((el) => {
    document.body.appendChild(el); // برّه أي كارت عشان يتثبّت فوق الشاشة صح
    el.addEventListener("click", () => { clearTimeout(timers.get(el)); hide(el); });
    new MutationObserver((muts) => {
      if (el.hidden) { clearTimeout(timers.get(el)); return; }
      // نتجاهل تغيير الكلاسات اللي إحنا بنعملها
      if (muts.every((m) => m.type === "attributes" && m.attributeName === "class")) return;
      show(el);
    }).observe(el, { attributes: true, attributeFilter: ["hidden"], childList: true, characterData: true, subtree: true });
    if (!el.hidden) show(el);
  });
})();
