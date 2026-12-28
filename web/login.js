// صفحة تسجيل الدخول. التحقق والرسايل والترجمة في auth.js و i18n.js.
const LOGIN_URL = "/api/login";
const HOME_PAGE = "index.html";

const form = $("login-form"), submitBtn = $("submit");
const errorBox = $("form-error"), successBox = $("form-success");

Auth.bind(["identity", "password"]);

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  Auth.hide(errorBox, successBox);
  const identity = $("identity").value.trim(), password = $("password").value;
  Auth.setError("identity", identity ? "" : "e.identity.required");
  Auth.setError("password", password ? "" : "e.password.required");
  if (!identity || !password) { (identity ? $("password") : $("identity")).focus(); return; }

  Auth.busy(submitBtn, true, "nav.login", "modal.loading");
  try {
    const { ok, status, data } = await Auth.post(LOGIN_URL, { identity, password, remember: $("remember").checked });
    if (ok) {
      try {
        localStorage.setItem("token", data.token);
        localStorage.setItem("user", JSON.stringify(data.user || {}));
      } catch (e) {}
      Auth.redirect(HOME_PAGE, 300);
    } else {
      Auth.show(errorBox, status === 401 ? "modal.wrong" : "msg.generic");
    }
  } catch (err) {
    Auth.show(errorBox, "msg.network");
  } finally {
    Auth.busy(submitBtn, false, "nav.login", "modal.loading");
  }
});
