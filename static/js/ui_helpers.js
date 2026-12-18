(() => {
  async function safeJson(res) {
    const text = await res.text();
    try {
      return JSON.parse(text);
    } catch (_) {
      return { detail: text || `HTTP ${res.status}` };
    }
  }

  function setStatus(el, message, isError = false) {
    if (!el) return;
    el.textContent = message;
    el.classList.remove(
      "hidden",
      "border-astrophage/70",
      "bg-astrophage/15",
      "text-ivory",
      "border-tau-emerald/60",
      "bg-tau-emerald/10",
      "text-champagne"
    );
    el.classList.add(
      ...(isError
        ? ["border-astrophage/70", "bg-astrophage/15", "text-ivory"]
        : ["border-tau-emerald/60", "bg-tau-emerald/10", "text-champagne"])
    );
  }

  function startCooldown(seconds, { resendBtn, sendBtn, cooldownEl, prefix = "Resend in " }) {
    let left = seconds;
    if (resendBtn) resendBtn.disabled = true;
    if (sendBtn) sendBtn.disabled = true;

    const tick = () => {
      if (left <= 0) {
        if (resendBtn) resendBtn.disabled = false;
        if (sendBtn) sendBtn.disabled = false;
        if (cooldownEl) cooldownEl.textContent = "";
        return true;
      }
      if (cooldownEl) cooldownEl.textContent = `${prefix}${left}s`;
      left -= 1;
      return false;
    };

    if (tick()) return null;
    const timer = setInterval(() => {
      if (tick()) clearInterval(timer);
    }, 1000);
    return timer;
  }

  window.UIHelpers = { safeJson, setStatus, startCooldown };
})();
