// صفحة الباسورد الجديد: بتفتح من الرابط اللي في الإيميل  reset.html?token=XXXX
// (للحل 3: إيميل حقيقي). للتجربة في DEMO افتحها بـ  reset.html?token=demo
const RESET_URL = "/api/reset-password";
const LOGIN_PAGE = "login.html";

const NAMES = ["password", "confirm"];
const form = $("reset-form"), submitBtn = $("submit");
const errorBox = $("form-error"), successBox = $("form-success");
const token = new URLSearchParams(window.location.search).get("token");

if (!token) {                       // من غير token يبقى الرابط غلط أو ناقص
  form.hidden = true;
  Auth.show(errorBox, "reset.invalid", true);
}

Auth.bind(NAMES);

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  Auth.hide(errorBox, successBox);
  if (!Auth.validateAll(NAMES)) return;

  Auth.busy(submitBtn, true, "reset.submit", "reset.loading");
  try {
    const { ok, status } = await Auth.post(RESET_URL, { token, password: $("password").value });

    if (ok) {
      form.hidden = true;
      Auth.show(successBox, "reset.done");
      Auth.redirect(LOGIN_PAGE);
    } else if (status === 400 || status === 410) {
      Auth.show(errorBox, "reset.expired", true);
    } else {
      Auth.show(errorBox, status === 404 ? "msg.noserver" : "msg.generic");
    }
  } catch (err) {
    Auth.show(errorBox, "msg.network");
  } finally {
    Auth.busy(submitBtn, false, "reset.submit", "reset.loading");
  }
});
