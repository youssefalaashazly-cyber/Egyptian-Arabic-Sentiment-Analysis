// أدوات مشتركة لصفحات البروفايل والإعدادات وآخر التحليلات (لازم تتحمّل بعد auth.js).
const Acct = (() => {
  const read = (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const write = (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} };
  const drop = () => { try { localStorage.removeItem("token"); localStorage.removeItem("user"); } catch (e) {} };

  // مفيش توكن = مش داخل: نودّيه لصفحة الدخول.
  if (!read("token")) window.location.replace("login.html");

  const toLogin = () => { drop(); window.location.replace("login.html"); };

  // بيرجّع { ok, status, data }. 401 معناها الجلسة خلصت فنحوّله للدخول.
  async function api(method, url, body) {
    const headers = { Authorization: "Bearer " + read("token") };
    const init = { method, headers };
    if (body !== undefined) { headers["Content-Type"] = "application/json"; init.body = JSON.stringify(body); }
    const res = await fetch(url, init);
    const data = await res.json().catch(() => ({}));
    if (res.status === 401) toLogin();
    return { ok: res.ok, status: res.status, data };
  }

  // بيحفظ بيانات اليوزر ويبلّغ الشريط العلوي يحدّث نفسه.
  function setUser(user) {
    write("user", JSON.stringify(user));
    document.dispatchEvent(new CustomEvent("userchange", { detail: user }));
  }

  // cb بتتنادى بالبيانات المخزّنة فورًا، وبعدها بالبيانات المحدّثة من السيرفر.
  function onUser(cb) {
    try { const u = JSON.parse(read("user") || "null"); if (u) cb(u); } catch (e) {}
    api("GET", "/api/me").then((r) => { if (r.ok && r.data.user) { setUser(r.data.user); cb(r.data.user); } }).catch(() => {});
  }

  // الدايرة: صورة لو في، أو أول حرف من الاسم.
  function paintAvatar(el, user) {
    el.replaceChildren();
    if (user && user.avatar) {
      const img = document.createElement("img");
      img.src = user.avatar;
      img.alt = "";
      el.appendChild(img);
    } else {
      el.textContent = (Array.from((user && user.username) || "?")[0] || "?").toUpperCase();
    }
  }

  const locale = () => (I18N.lang === "ar" ? "ar-EG" : "en-US");
  // السيرفر بيرجّع وقت UTC بصيغة 2026-12-19T10:00:00Z
  const toDate = (iso) => new Date(iso);
  const dateText = (iso) => new Intl.DateTimeFormat(locale(), { year: "numeric", month: "long", day: "numeric" }).format(toDate(iso));
  function timeAgo(iso) {
    const secs = Math.round((toDate(iso).getTime() - Date.now()) / 1000);
    if (Math.abs(secs) < 45) return I18N.t("hs.now");
    const rtf = new Intl.RelativeTimeFormat(locale(), { numeric: "auto" });
    for (const [unit, size] of [["minute", 60], ["hour", 3600], ["day", 86400]]) {
      const v = Math.round(secs / size);
      if (Math.abs(secs) < size * (unit === "minute" ? 60 : unit === "hour" ? 24 : 7)) return rtf.format(v, unit);
    }
    return new Intl.DateTimeFormat(locale(), { year: "numeric", month: "short", day: "numeric" }).format(toDate(iso));
  }
  const number = (n) => new Intl.NumberFormat(locale()).format(n);

  return { read, write, drop, api, setUser, onUser, paintAvatar, dateText, timeAgo, number };
})();
