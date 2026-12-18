(() => {
  const gate = window.__WRAPPED_GATE__;
  if (!gate) return;
  const { safeJson, setStatus: setElStatus, startCooldown: runCooldown } = window.UIHelpers;

  const countdownPanel = document.getElementById("countdown-panel");
  const prePanel = document.getElementById("pre-countdown-panel");
  const registerBox = document.getElementById("register-box");
  const registerForm = document.getElementById("register-email-form");
  const registerEmailInput = document.getElementById("register-email");
  const registerBtn = document.getElementById("register-submit-btn");
  const registerConfirmedBox = document.getElementById("register-confirmed-box");
  const registeredEmailDisplay = document.getElementById("registered-email-display");
  const changeEmailBtn = document.getElementById("change-registered-email-btn");
  const registerStatusEl = document.getElementById("register-status");

  const otpPanel = document.getElementById("otp-gate-panel");
  const daysEl = document.getElementById("cd-days");
  const hoursEl = document.getElementById("cd-hours");
  const minsEl = document.getElementById("cd-mins");
  const secsEl = document.getElementById("cd-secs");

  const reqForm = document.getElementById("recipient-otp-request-form");
  const verifyForm = document.getElementById("recipient-otp-verify-form");
  const emailInput = document.getElementById("recipient-email");
  const codeInput = document.getElementById("recipient-otp-code");
  const sendBtn = document.getElementById("recipient-send-btn");
  const verifyBtn = document.getElementById("recipient-verify-btn");
  const resendBtn = document.getElementById("recipient-resend-btn");
  const haveCodeBtn = document.getElementById("recipient-have-code-btn");
  const cooldownEl = document.getElementById("recipient-cooldown");
  const statusEl = document.getElementById("recipient-gate-status");

  const storageKey = `hw_pre_email_${gate.slug}`;
  let unlockedUI = false;
  let cooldownTimer = null;

  const setRegisterStatus = (msg, err = false) => setElStatus(registerStatusEl, msg, err);
  const setStatus = (msg, err = false) => setElStatus(statusEl, msg, err);

  function parseLocalTarget(isoStr) {
    const [datePart, timePart = "00:00:00"] = String(isoStr || "").split("T");
    const [y, m, d] = datePart.split("-").map(Number);
    const [hh, mm, ss = 0] = timePart.split(":").map(Number);
    return new Date(y, (m || 1) - 1, d || 1, hh || 0, mm || 0, ss || 0, 0);
  }

  function getUtcOffsetMinutes() {
    return -new Date().getTimezoneOffset();
  }

  function getSavedEmail() {
    try {
      return sessionStorage.getItem(storageKey) || "";
    } catch {
      return "";
    }
  }

  function setSavedEmail(email) {
    try {
      if (email) sessionStorage.setItem(storageKey, email);
      else sessionStorage.removeItem(storageKey);
    } catch {}
  }

  function showRegisteredState(email) {
    if (registeredEmailDisplay) registeredEmailDisplay.textContent = email;
    registerBox?.classList.add("hidden");
    registerConfirmedBox?.classList.remove("hidden");
    registerStatusEl?.classList.add("hidden");
  }

  function showRegisterForm() {
    registerConfirmedBox?.classList.add("hidden");
    registerBox?.classList.remove("hidden");
    registerEmailInput?.focus();
  }

  async function triggerPreRegisteredDispatch() {
    try {
      const res = await fetch(`/api/w/${encodeURIComponent(gate.slug)}/dispatch-ready`, {
        method: "POST",
      });
      const data = await safeJson(res);
      if (data.dispatched) {
        setStatus("6-digit code & direct link sent to your email. Enter the code below.", false);
      } else {
        setStatus("Enter your 6-digit unlock code below, or tap Resend code if you need a fresh one.", false);
      }
    } catch {
      setStatus("Enter your 6-digit unlock code below, or tap Resend code.", false);
    }
  }

  function openOtpGate(autoDispatchIfRegistered = true) {
    if (unlockedUI) return;
    unlockedUI = true;
    countdownPanel?.classList.add("hidden");
    prePanel?.classList.add("hidden");
    otpPanel?.classList.remove("hidden");

    const saved = getSavedEmail();
    if (saved) {
      if (emailInput && !emailInput.value) emailInput.value = saved;
      verifyForm?.classList.remove("hidden");
      codeInput?.focus();
      if (autoDispatchIfRegistered) triggerPreRegisteredDispatch();
    }
  }

  const unlockTargetMs = parseLocalTarget(gate.unlock_local_dt).getTime();

  function renderCountdown(remainingMs) {
    const totalSec = Math.max(0, Math.floor(remainingMs / 1000));
    const days = Math.floor(totalSec / 86400);
    const hours = Math.floor((totalSec % 86400) / 3600);
    const mins = Math.floor((totalSec % 3600) / 60);
    const secs = totalSec % 60;

    if (daysEl) daysEl.textContent = String(days).padStart(2, "0");
    if (hoursEl) hoursEl.textContent = String(hours).padStart(2, "0");
    if (minsEl) minsEl.textContent = String(mins).padStart(2, "0");
    if (secsEl) secsEl.textContent = String(secs).padStart(2, "0");
  }

  function updateCountdown() {
    if (unlockedUI) return;
    const remainingMs = unlockTargetMs - Date.now();
    if (gate.instant_unlock || remainingMs <= 0) {
      openOtpGate(true);
      return;
    }
    renderCountdown(remainingMs);
  }

  const existingSaved = getSavedEmail();
  if (existingSaved && gate.has_pre_registered) {
    showRegisteredState(existingSaved);
  }

  updateCountdown();
  const countdownInterval = setInterval(() => {
    updateCountdown();
    if (unlockedUI) clearInterval(countdownInterval);
  }, 500);

  registerForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const email = (registerEmailInput?.value || "").trim();
    if (!email) return;

    if (registerBtn) registerBtn.disabled = true;
    setRegisterStatus("Saving your email for 00:00 unlock...", false);

    try {
      const res = await fetch(`/api/w/${encodeURIComponent(gate.slug)}/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email,
          utc_offset_minutes: getUtcOffsetMinutes(),
        }),
      });
      const data = await safeJson(res);
      if (!res.ok) {
        if (registerBtn) registerBtn.disabled = false;
        setRegisterStatus(data.detail || `Registration failed (HTTP ${res.status}).`, true);
        return;
      }

      setSavedEmail(email);
      if (registerBtn) registerBtn.disabled = false;

      if (data.already_open) {
        if (emailInput) emailInput.value = email;
        openOtpGate(false);
        requestRecipientOtp();
        return;
      }
      showRegisteredState(email);
    } catch (err) {
      if (registerBtn) registerBtn.disabled = false;
      setRegisterStatus(err?.message || "Network error while saving your email.", true);
    }
  });

  changeEmailBtn?.addEventListener("click", () => {
    if (registerEmailInput) registerEmailInput.value = getSavedEmail();
    setSavedEmail("");
    showRegisterForm();
  });

  function startCooldown(seconds) {
    if (cooldownTimer) clearInterval(cooldownTimer);
    cooldownTimer = runCooldown(seconds, { resendBtn, sendBtn, cooldownEl, prefix: "Resend in " });
  }

  async function requestRecipientOtp() {
    const email = (emailInput?.value || "").trim();
    if (!email) return;

    if (sendBtn) sendBtn.disabled = true;
    if (resendBtn) resendBtn.disabled = true;
    setStatus("Sending 6-digit unlock code...", false);

    try {
      const res = await fetch(`/api/w/${encodeURIComponent(gate.slug)}/otp/request`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email,
          utc_offset_minutes: getUtcOffsetMinutes(),
        }),
      });
      const data = await safeJson(res);
      if (!res.ok) {
        if (sendBtn) sendBtn.disabled = false;
        if (resendBtn) resendBtn.disabled = false;
        setStatus(data.detail || `Failed to send unlock code (HTTP ${res.status}).`, true);
        return;
      }
      verifyForm?.classList.remove("hidden");
      codeInput?.focus();
      setStatus("6-digit unlock code sent to your email.", false);
      startCooldown(data.cooldown_seconds || 30);
    } catch (err) {
      if (sendBtn) sendBtn.disabled = false;
      if (resendBtn) resendBtn.disabled = false;
      setStatus(err?.message || "Network error while sending unlock code.", true);
    }
  }

  reqForm?.addEventListener("submit", (e) => {
    e.preventDefault();
    requestRecipientOtp();
  });

  resendBtn?.addEventListener("click", () => {
    requestRecipientOtp();
  });

  haveCodeBtn?.addEventListener("click", () => {
    verifyForm?.classList.remove("hidden");
    (emailInput?.value ? codeInput : emailInput)?.focus();
  });

  verifyForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (emailInput && !emailInput.reportValidity()) return;
    const email = (emailInput?.value || "").trim();
    const code = (codeInput?.value || "").trim();
    if (verifyBtn) verifyBtn.disabled = true;
    setStatus("Verifying code...", false);

    try {
      const res = await fetch(`/api/w/${encodeURIComponent(gate.slug)}/otp/verify`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email,
          code,
          utc_offset_minutes: getUtcOffsetMinutes(),
        }),
      });
      const data = await safeJson(res);
      if (!res.ok) {
        if (verifyBtn) verifyBtn.disabled = false;
        setStatus(data.detail || `Verification failed (HTTP ${res.status}).`, true);
        return;
      }
      setSavedEmail("");
      window.location.href = data.redirect || `/w/${encodeURIComponent(gate.slug)}`;
    } catch (err) {
      if (verifyBtn) verifyBtn.disabled = false;
      setStatus(err?.message || "Network error while verifying code.", true);
    }
  });
})();
