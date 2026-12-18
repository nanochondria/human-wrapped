(() => {
  const gate = window.__WRAPPED_GATE__;
  if (!gate) return;

  const countdownPanel = document.getElementById("countdown-panel");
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
  const cooldownEl = document.getElementById("recipient-cooldown");
  const statusEl = document.getElementById("recipient-gate-status");

  let unlockedUI = false;
  let cooldownTimer = null;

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

  async function safeJson(res) {
    const text = await res.text();
    try {
      return JSON.parse(text);
    } catch (_) {
      return { detail: text || `HTTP ${res.status}` };
    }
  }

  function setStatus(message, isError = false) {
    if (!statusEl) return;
    statusEl.textContent = message;
    statusEl.classList.remove(
      "hidden",
      "border-astrophage/70",
      "bg-astrophage/15",
      "text-ivory",
      "border-tau-emerald/60",
      "bg-tau-emerald/10",
      "text-champagne"
    );
    statusEl.classList.add(
      ...(isError
        ? ["border-astrophage/70", "bg-astrophage/15", "text-ivory"]
        : ["border-tau-emerald/60", "bg-tau-emerald/10", "text-champagne"])
    );
  }

  function showOtpGate() {
    if (unlockedUI) return;
    unlockedUI = true;
    countdownPanel?.classList.add("hidden");
    otpPanel?.classList.remove("hidden");
  }

  const targetDate = parseLocalTarget(gate.unlock_local_dt);

  function updateCountdown() {
    if (unlockedUI) return;
    const diffMs = targetDate.getTime() - Date.now();
    if (diffMs <= 0) {
      showOtpGate();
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
    let left = seconds;
    if (resendBtn) resendBtn.disabled = true;
    if (sendBtn) sendBtn.disabled = true;

    const tick = () => {
      if (left <= 0) {
        clearInterval(cooldownTimer);
        if (resendBtn) resendBtn.disabled = false;
        if (sendBtn) sendBtn.disabled = false;
        if (cooldownEl) cooldownEl.textContent = "";
        return;
      }
      if (cooldownEl) cooldownEl.textContent = `Resend in ${left}s`;
      left -= 1;
    };
    tick();
    cooldownTimer = setInterval(tick, 1000);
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
