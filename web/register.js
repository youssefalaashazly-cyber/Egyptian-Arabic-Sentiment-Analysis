// صفحة إنشاء الحساب. التحقق والرسايل والترجمة كلها في auth.js و i18n.js.
// (للتجربة من غير سيرفر: DEMO = true في auth.js)
const REGISTER_URL = "/api/register";
const LOGIN_PAGE = "login.html";

const NAMES = ["username", "email", "password"];
const form = $("register-form"), submitBtn = $("submit");
const errorBox = $("form-error"), successBox = $("form-success");
const strengthFill = $("strength-fill"), strengthText = $("strength-text");

Auth.bind(NAMES);

// قوة الباسورد بتتحدّث وهو بيكتب.
$("password").addEventListener("input", () => {
  Auth.updateStrength(strengthFill, strengthText, $("password").value);
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  Auth.hide(errorBox, successBox);
  if (!Auth.validateAll(NAMES)) return;

  Auth.busy(submitBtn, true, "reg.submit", "reg.loading");
  try {
    const { ok, status, data } = await Auth.post(REGISTER_URL, {
      username: $("username").value.trim(),
      email: $("email").value.trim(),
      password: $("password").value,
    });

    if (ok) {
      Auth.show(successBox, "reg.success");
      form.reset();
      Auth.updateStrength(strengthFill, strengthText, "");
      Auth.redirect(LOGIN_PAGE);
    } else if (status === 409 && (data.field === "username" || data.field === "email")) {
      // الاسم أو الإيميل مستخدم: نعرض الرسالة تحت الحقل نفسه.
      Auth.setError(data.field, "e." + data.field + ".taken");
      $(data.field).focus();
    } else {
      Auth.show(errorBox, status === 404 ? "msg.noserver" : "msg.generic");
    }
  } catch (err) {
    Auth.show(errorBox, "msg.network");
  } finally {
    Auth.busy(submitBtn, false, "reg.submit", "reg.loading");
  }
});
