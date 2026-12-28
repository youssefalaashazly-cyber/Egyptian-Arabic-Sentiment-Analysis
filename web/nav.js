// الشريط العلوي: لو اليوزر مسجّل دخوله بيختفي "تسجيل الدخول / إنشاء حساب"
// ويظهر مكانهم دايرة الحساب (صورته أو أول حرف من الاسم) وقايمة: البروفايل، آخر التحليلات، الإعدادات، تسجيل الخروج.
(function () {
  const links = document.querySelector(".nav-links");
  if (!links) return;

  const read = (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const drop = () => { try { localStorage.removeItem("token"); localStorage.removeItem("user"); } catch (e) {} };
  const page = location.pathname.split("/").pop() || "index.html";
  const guestPages = ["login.html", "register.html"];

  const guestLinks = () => links.querySelectorAll('a[href="login.html"], a[href="register.html"]');
  const setGuestLinks = (show) => guestLinks().forEach((a) => { a.hidden = !show; });

  let box = null;

  function close() {
    if (!box) return;
    box.querySelector(".acct-menu").hidden = true;
    box.querySelector(".acct-btn").setAttribute("aria-expanded", "false");
  }

  async function logout() {
    const token = read("token");
    try {
      if (token) await fetch("/api/logout", { method: "POST", headers: { Authorization: "Bearer " + token } });
    } catch (e) { /* حتى لو السيرفر مش شغال، بنخرّج اليوزر من الجهاز */ }
    drop();
    window.location.href = "index.html";
  }

  const ICONS = {
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-8 8-8s8 3.6 8 8"/>',
    recent: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    settings: '<path d="M4 6h8M18 6h2M4 12h2M12 12h8M4 18h10M20 18h0"/><circle cx="15" cy="6" r="2.2"/><circle cx="9" cy="12" r="2.2"/><circle cx="17" cy="18" r="2.2"/>',
    logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
  };
  const icon = (name) =>
    '<svg class="mi" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + ICONS[name] + "</svg>";
  const item = (href, name, key) =>
    '<a role="menuitem" href="' + href + '"' + (page === href ? ' aria-current="page"' : "") + ">" + icon(name) + '<span data-i18n="' + key + '"></span></a>';

  function paint(el, user) {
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

  function render(user) {
    const name = (user && user.username) || "";
    if (box) box.remove();

    box = document.createElement("div");
    box.className = "acct";
    box.innerHTML =
      '<button type="button" class="acct-btn" aria-haspopup="true" aria-expanded="false" data-i18n-aria="nav.account"></button>' +
      '<div class="acct-menu" role="menu" hidden>' +
        '<div class="acct-head"><span class="acct-menu-avatar"></span><div><strong></strong><span></span></div></div>' +
        item("account.html", "user", "nav.profile") +
        item("history.html", "recent", "nav.recent") +
        item("settings.html", "settings", "nav.settings") +
        '<button type="button" role="menuitem" class="acct-logout">' + icon("logout") + '<span data-i18n="nav.logout"></span></button>' +
      "</div>";
    paint(box.querySelector(".acct-btn"), user);
    paint(box.querySelector(".acct-menu-avatar"), user);
    box.querySelector(".acct-head strong").textContent = name;
    box.querySelector(".acct-head div > span").textContent = (user && user.email) || "";
    links.appendChild(box);
    if (typeof I18N !== "undefined") I18N.apply(box);

    const btn = box.querySelector(".acct-btn"), menu = box.querySelector(".acct-menu");
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = menu.hidden;
      menu.hidden = !open;
      btn.setAttribute("aria-expanded", String(open));
    });
    menu.addEventListener("click", (e) => e.stopPropagation());
    box.querySelector(".acct-logout").addEventListener("click", logout);
  }

  document.addEventListener("click", close);
  // صفحة البروفايل بتبلّغنا لما الاسم أو الصورة يتغيّروا.
  document.addEventListener("userchange", (e) => { if (e.detail && read("token")) render(e.detail); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });

  async function init() {
    const token = read("token");
    if (!token) { setGuestLinks(true); return; }

    // أول ما الصفحة تفتح نعرض الحساب من المخزّن، وبعدها نتأكد من السيرفر.
    let cached = null;
    try { cached = JSON.parse(read("user") || "null"); } catch (e) {}
    setGuestLinks(false);
    if (cached) render(cached);

    try {
      const res = await fetch("/api/me", { headers: { Authorization: "Bearer " + token } });
      if (res.status === 401) { drop(); if (box) box.remove(); box = null; setGuestLinks(true); return; }
      if (res.ok) {
        const { user } = await res.json();
        try { localStorage.setItem("user", JSON.stringify(user)); } catch (e) {}
        render(user);
        // مسجّل دخوله بالفعل: مالوش لازمة صفحات الدخول والتسجيل.
        if (guestPages.includes(page)) window.location.replace("index.html");
      }
    } catch (e) { /* السيرفر مش متاح: نكمل بالبيانات المخزّنة */ }
  }

  document.addEventListener("authchange", init);
  init();
})();
