// تفضيلات العرض (حجم الخط، تقليل الحركة، الوش ثلاثي الأبعاد). بتتحفظ في المتصفح وبتتطبّق على كل الصفحات.
// الملف ده بيتحمّل في <head> عشان التفضيل يتطبّق قبل ما الصفحة تتعرض (من غير وميض).
const Prefs = (() => {
  const KEY = "prefs";
  const DEFAULTS = { fontSize: "md", reduceMotion: false, face3d: true };
  const SIZES = ["sm", "md", "lg"];

  function get() {
    let saved = {};
    try { saved = JSON.parse(localStorage.getItem(KEY) || "{}") || {}; } catch (e) {}
    const p = { ...DEFAULTS, ...saved };
    if (!SIZES.includes(p.fontSize)) p.fontSize = DEFAULTS.fontSize;
    return p;
  }

  function apply(p = get()) {
    const root = document.documentElement;
    root.dataset.font = p.fontSize;
    if (p.reduceMotion) root.dataset.motion = "reduce"; else delete root.dataset.motion;
    if (!p.face3d) root.dataset.face = "off"; else delete root.dataset.face;
  }

  function set(patch) {
    const next = { ...get(), ...patch };
    try { localStorage.setItem(KEY, JSON.stringify(next)); } catch (e) {}
    apply(next);
    return next;
  }

  apply();
  return { get, set, apply };
})();
