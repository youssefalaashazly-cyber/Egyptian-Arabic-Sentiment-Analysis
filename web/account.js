// صفحة البروفايل: الصورة + الاسم + تغيير الباسورد.
const errorBox = $("form-error"), successBox = $("form-success");
let me = null;

// ---------- عرض البيانات ----------
function fill(user) {
  me = user;
  Acct.paintAvatar($("pf-avatar"), user);
  $("pf-name").textContent = user.username || "";
  $("pf-email").textContent = user.email || "";
  $("pf-since").textContent = user.created_at ? Acct.dateText(user.created_at) : "—";
  $("pf-remove").hidden = !user.avatar;
  // ما نكتبش فوق اللي اليوزر بيكتبه دلوقتي
  if (document.activeElement !== $("username")) $("username").value = user.username || "";
  $("email").value = user.email || "";
}
Acct.onUser(fill);
document.addEventListener("langchange", () => { if (me) fill(me); });

Acct.api("GET", "/api/history?limit=1")
  .then((r) => { if (r.ok) $("pf-count").textContent = Acct.number(r.data.stats.total || 0); })
  .catch(() => {});

// ---------- الصورة ----------
const MAX_FILE = 8 * 1024 * 1024;

// بنصغّر الصورة لمربع 256px (قص من النص) ونحوّلها JPEG، فالسيرفر مش بياخد ملفات كبيرة.
function toAvatar(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      const size = 256, side = Math.min(img.naturalWidth, img.naturalHeight);
      if (!side) { URL.revokeObjectURL(url); reject(new Error("empty")); return; }
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = size;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#ffffff"; // الصور الشفافة تاخد خلفية بيضا بدل الأسود
      ctx.fillRect(0, 0, size, size);
      ctx.drawImage(img, (img.naturalWidth - side) / 2, (img.naturalHeight - side) / 2, side, side, 0, 0, size, size);
      URL.revokeObjectURL(url);
      resolve(canvas.toDataURL("image/jpeg", 0.86));
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("bad image")); };
    img.src = url;
  });
}

const fileInput = $("pf-file");
$("pf-cam").addEventListener("click", () => fileInput.click());

fileInput.addEventListener("change", async () => {
  const file = fileInput.files[0];
  fileInput.value = ""; // عشان نفس الملف يتختار تاني
  if (!file) return;
  Auth.hide(errorBox, successBox);
  if (!file.type.startsWith("image/") || file.size > MAX_FILE) { Auth.show(errorBox, "pf.photoBad"); return; }
  try {
    const image = await toAvatar(file);
    const r = await Acct.api("POST", "/api/avatar", { image });
    if (!r.ok) { Auth.show(errorBox, r.status === 422 ? "pf.photoBad" : "msg.generic"); return; }
    Acct.setUser(r.data.user);
    fill(r.data.user);
    Auth.show(successBox, "pf.photoSaved");
  } catch (e) {
    Auth.show(errorBox, e instanceof TypeError ? "msg.network" : "pf.photoBad");
  }
});

$("pf-remove").addEventListener("click", async () => {
  Auth.hide(errorBox, successBox);
  try {
    const r = await Acct.api("DELETE", "/api/avatar");
    if (!r.ok) { Auth.show(errorBox, "msg.generic"); return; }
    Acct.setUser(r.data.user);
    fill(r.data.user);
    Auth.show(successBox, "pf.photoRemoved");
  } catch (e) { Auth.show(errorBox, "msg.network"); }
});

// ---------- الاسم ----------
Auth.bind(["username"]);
$("name-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  Auth.hide(errorBox, successBox);
  if (!Auth.validateAll(["username"])) return;
  const username = $("username").value.trim();
  if (me && username === me.username) { Auth.show(successBox, "pf.nameSaved"); return; }

  const btn = $("name-submit");
  Auth.busy(btn, true, "pf.save", "pf.saving");
  try {
    const r = await Acct.api("POST", "/api/profile", { username });
    if (r.ok) {
      Acct.setUser(r.data.user);
      fill(r.data.user);
      Auth.show(successBox, "pf.nameSaved");
    } else if (r.status === 409) {
      Auth.setError("username", "e.username.taken");
      $("username").focus();
    } else if (r.status === 422) {
      Auth.setError("username", "e.username.chars");
    } else {
      Auth.show(errorBox, "msg.generic");
    }
  } catch (e) {
    Auth.show(errorBox, "msg.network");
  } finally {
    Auth.busy(btn, false, "pf.save", "pf.saving");
  }
});

// ---------- الباسورد ----------
const pwForm = $("pw-form"), pwBtn = $("submit");
Auth.bind(["password", "confirm"]);

pwForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  Auth.hide(errorBox, successBox);

  const current = $("current").value;
  Auth.setError("current", current ? "" : "e.password.required");
  const okNew = Auth.validateAll(["password", "confirm"]);
  if (!current) { $("current").focus(); return; }
  if (!okNew) return;

  Auth.busy(pwBtn, true, "acc.save", "acc.saving");
  try {
    const r = await Acct.api("POST", "/api/change-password", { current, password: $("password").value });
    if (r.ok) {
      Acct.write("token", r.data.token);
      Auth.show(successBox, "acc.saved");
      pwForm.reset();
      for (const id of ["current", "password", "confirm"]) $(id).removeAttribute("aria-invalid");
    } else if (r.status === 403) {
      Auth.setError("current", "acc.wrong");
      $("current").focus();
    } else {
      Auth.show(errorBox, "msg.generic");
    }
  } catch (e) {
    Auth.show(errorBox, "msg.network");
  } finally {
    Auth.busy(pwBtn, false, "acc.save", "acc.saving");
  }
});
