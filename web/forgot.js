// نسيت الباسورد: 3 خطوات. الإيميل ← الكود (OTP تجريبي) ← الباسورد الجديد.
// ملحوظة: الكود تجريبي وثابت (1234) ومتحقق منه في المتصفح. لما يبقى فيه إيميل حقيقي
// لازم الكود يتبعت ويتتحقق منه من السيرفر.
const RESET_DIRECT_URL = "/api/reset-direct";
const LOGIN_PAGE = "login.html";
const DEMO_OTP = "1234";

const errorBox = $("form-error"), successBox = $("form-success");
const forms = { 1: $("form-email"), 2: $("form-otp"), 3: $("form-pass") };
const TEXT = {
  1: ["forgot.title", "forgot.sub"],
  2: ["forgot.otp.title", "forgot.otp.sub"],
  3: ["forgot.new.title", "forgot.new.sub"],
};
const dots = document.querySelectorAll(".steps span");
const otpBoxes = Array.from(document.querySelectorAll(".otp input"));
let email = "";

Auth.bind(["email", "password"]);
$("password").addEventListener("input", () => Auth.updateStrength($("strength-fill"), $("strength-text"), $("password").value));

function setStep(n) {
  Auth.hide(errorBox, successBox);
  for (const k of [1, 2, 3]) forms[k].hidden = k !== n;
  dots.forEach((d, i) => d.classList.toggle("on", i < n));
  $("page-title").dataset.i18n = TEXT[n][0];
  $("page-sub").dataset.i18n = TEXT[n][1];
  I18N.apply();
  const first = n === 1 ? $("email") : n === 2 ? otpBoxes[0] : $("password");
  setTimeout(() => first.focus(), 0);
}

// ---- 1: الإيميل ----
forms[1].addEventListener("submit", (e) => {
  e.preventDefault();
  if (!Auth.validate("email")) { $("email").focus(); return; }
  email = $("email").value.trim();
  $("sent-to").textContent = email;
  otpBoxes.forEach((b) => { b.value = ""; });
  setStep(2);
});

// ---- 2: الكود ----
const code = () => otpBoxes.map((b) => b.value).join("");

function checkCode() {
  if (code() === DEMO_OTP) { setStep(3); return; }
  Auth.show(errorBox, "forgot.otp.wrong");
  const group = document.querySelector(".otp");
  group.classList.remove("bad"); void group.offsetWidth; group.classList.add("bad");
  otpBoxes.forEach((b) => { b.value = ""; });
  otpBoxes[0].focus();
}

otpBoxes.forEach((box, i) => {
  box.addEventListener("input", () => {
    box.value = box.value.replace(/\D/g, "").slice(-1);
    if (box.value && i < otpBoxes.length - 1) otpBoxes[i + 1].focus();
    if (code().length === otpBoxes.length) checkCode();
  });
  box.addEventListener("keydown", (e) => {
    if (e.key === "Backspace" && !box.value && i > 0) { otpBoxes[i - 1].value = ""; otpBoxes[i - 1].focus(); }
    if (e.key === "ArrowLeft" && i > 0) otpBoxes[i - 1].focus();
    if (e.key === "ArrowRight" && i < otpBoxes.length - 1) otpBoxes[i + 1].focus();
  });
  box.addEventListener("paste", (e) => {
    const digits = (e.clipboardData.getData("text") || "").replace(/\D/g, "").slice(0, otpBoxes.length);
    if (!digits) return;
    e.preventDefault();
    digits.split("").forEach((d, k) => { otpBoxes[k].value = d; });
    otpBoxes[Math.min(digits.length, otpBoxes.length - 1)].focus();
    if (digits.length === otpBoxes.length) checkCode();
  });
});

forms[2].addEventListener("submit", (e) => {
  e.preventDefault();
  if (code().length < otpBoxes.length) { Auth.show(errorBox, "forgot.otp.wrong"); return; }
  checkCode();
});
$("back-email").addEventListener("click", () => setStep(1));

// ---- 3: الباسورد الجديد ----
forms[3].addEventListener("submit", async (e) => {
  e.preventDefault();
  Auth.hide(errorBox, successBox);
  if (!Auth.validate("password")) { $("password").focus(); return; }

  const btn = $("submit");
  Auth.busy(btn, true, "forgot.submit.direct", "forgot.loading");
  try {
    const { ok, status } = await Auth.post(RESET_DIRECT_URL, { email, password: $("password").value });
    if (ok) {
      forms[3].hidden = true;
      Auth.show(successBox, "forgot.done.direct");
      Auth.redirect(LOGIN_PAGE);
    } else if (status === 404) {
      setStep(1);
      Auth.setError("email", "e.email.notfound");
    } else {
      Auth.show(errorBox, "msg.generic");
    }
  } catch (err) {
    Auth.show(errorBox, "msg.network");
  } finally {
    Auth.busy(btn, false, "forgot.submit.direct", "forgot.loading");
  }
});
