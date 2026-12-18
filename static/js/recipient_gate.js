(() => {
  const gate = window.__WRAPPED_GATE__;
  if (!gate) return;
  const { safeJson, setStatus: setElStatus, startCooldown: runCooldown } = window.UIHelpers;

  const countdownPanel = document.getElementById("countdown-panel");
  const armedPanel = document.getElementById("armed-panel");
  const otpPanel = document.getElementById("otp-gate-panel");
  const otpEarlyHint = document.getElementById("otp-early-hint");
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
  const cooldownEl = document.getElementById("recipient-cooldown");
  const statusEl = document.getElementById("recipient-gate-status");

  let unlockedUI = false;
  let cooldownTimer = null;

  const setStatus = (msg, err = false) => setElStatus(statusEl, msg, err);

  function parseLocalTarget(isoStr) {
    const [datePart, timePart = "00:00:00"] = String(isoStr || "").split("T");
    const [y, m, d] = datePart.split("-").map(Number);
    const [hh, mm, ss = 0] = timePart.split(":").map(Number);
    return new Date(y, (m || 1) - 1, d || 1, hh || 0, mm || 0, ss || 0, 0);
  }

  function getUtcOffsetMinutes() {
    // Convention: -getTimezoneOffset() -> IST +330, EST -300, AEDT +660
    return -new Date().getTimezoneOffset();
  }

  function showOtpOnly() {
    if (unlockedUI) return;
    unlockedUI = true;
    countdownPanel?.classList.add("hidden");
    armedPanel?.classList.add("hidden");
    otpPanel?.classList.remove("hidden");
    if (otpEarlyHint) otpEarlyHint.textContent = "UNLOCK WINDOW OPEN";
  }

  const targetDate = gate.unlock_utc_at ? new Date(gate.unlock_utc_at) : parseLocalTarget(gate.unlock_local_dt);

  function updateCountdown() {
    if (unlockedUI) return;
    if (gate.instant_unlock) {
      showOtpOnly();
      return;
    }
    const diffMs = targetDate.getTime() - Date.now();
    if (diffMs <= 0) {
      if (gate.is_armed) {
        unlockedUI = true;
        window.location.reload();
        return;
      }
      showOtpOnly();
      return;
    }
    const totalSec = Math.floor(diffMs / 1000);
    const days = Math.floor(totalSec / 86400);
    const hours = Math.floor((totalSec % 86400) / 3600);
    const mins = Math.floor((totalSec % 3600) / 60);
    const secs = totalSec % 60;

    if (daysEl) daysEl.textContent = String(days).padStart(2, "0");
    if (hoursEl) hoursEl.textContent = String(hours).padStart(2, "0");
    if (minsEl) minsEl.textContent = String(mins).padStart(2, "0");
    if (secsEl) secsEl.textContent = String(secs).padStart(2, "0");
  }

  updateCountdown();
  const countdownInterval = setInterval(() => {
    updateCountdown();
    if (unlockedUI) clearInterval(countdownInterval);
  }, 500);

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

  verifyForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const email = (emailInput?.value || "").trim();
    const code = (codeInput?.value || "").trim();
    if (verifyBtn) verifyBtn.disabled = true;
    setStatus("Verifying unlock code...", false);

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
      window.location.href = data.redirect || `/w/${encodeURIComponent(gate.slug)}`;
    } catch (err) {
      if (verifyBtn) verifyBtn.disabled = false;
      setStatus(err?.message || "Network error while verifying code.", true);
    }
  });
})();
