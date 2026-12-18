(() => {
  const MAX_VIDEO_BYTES = 48 * 1024 * 1024;
  const MIN_VIDEO_SEC = 30;
  const MAX_VIDEO_SEC = 120;

  const TEMPLATE_META = {
    1: { name: "T1 — This Year Defines", photo: false, type: "words", maxWords: 10 },
    2: { name: "T2 — Our Core Memory", photo: true, type: "words", maxWords: 10 },
    3: { name: "T3 — Hail Mary Log 2026", photo: false, type: "logs" },
    4: { name: "T4 — Peak Chaos", photo: true, type: "words", maxWords: 10, fixedBadge: "PEAK CHAOS" },
    5: { name: "T5 — Something You Did That Mattered", photo: false, type: "words", maxWords: 20 },
    6: { name: "T6 — Our Unmatched Vibe", photo: true, type: "words", maxWords: 10 },
    7: { name: "T7 — Your 2026 Superlative", photo: false, type: "words", maxWords: 10 },
  };

  let wrappeds = Array.isArray(window.__INITIAL_WRAPPEDS__) ? window.__INITIAL_WRAPPEDS__ : [];
  const senderDefault = window.__SENDER_DEFAULT__ || "Commander";

  let editingId = null;
  let editingSlug = null;
  let builderSlides = [];
  let builderVideoUrl = "";
  let rawPhotoFiles = {}; // In-session uncropped File objects keyed by template_id

  const alertEl = document.getElementById("admin-alert");
  const rosterMobileCards = document.getElementById("wrappeds-mobile-cards");
  const rosterTbody = document.getElementById("wrappeds-tbody");
  const rosterCount = document.getElementById("roster-count");
  const emptyRoster = document.getElementById("empty-roster");

  const newWrappedBtn = document.getElementById("new-wrapped-btn");
  const builderPanel = document.getElementById("builder-panel");
  const builderHeading = document.getElementById("builder-heading");
  const builderError = document.getElementById("builder-error");
  const builderCancelBtn = document.getElementById("builder-cancel-btn");

  const recipientInput = document.getElementById("b-recipient-label");
  const senderInput = document.getElementById("b-sender-name");
  const unlockInput = document.getElementById("b-unlock-dt");
  const unlockNowBtn = document.getElementById("b-unlock-now");
  const unlockPlus5mBtn = document.getElementById("b-unlock-plus-5m");

  function localDatetimePlusMinutes(mins) {
    const d = new Date(Date.now() + mins * 60000);
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }
  const slidesCountEl = document.getElementById("slides-count");
  const addTemplateSelect = document.getElementById("add-template-select");
  const addSlideBtn = document.getElementById("add-slide-btn");
  const slidesContainer = document.getElementById("slides-container");

  const videoFileInput = document.getElementById("video-file-input");
  const chooseVideoBtn = document.getElementById("choose-video-btn");
  const removeVideoBtn = document.getElementById("remove-video-btn");
  const videoProgressWrap = document.getElementById("video-progress-wrap");
  const videoProgressLabel = document.getElementById("video-progress-label");
  const videoProgressPct = document.getElementById("video-progress-pct");
  const videoProgressBar = document.getElementById("video-progress-bar");
  const videoError = document.getElementById("video-error");
  const videoAttachedInfo = document.getElementById("video-attached-info");
  const videoMetaText = document.getElementById("video-meta-text");
  const videoPreviewLink = document.getElementById("video-preview-link");

  const letterInput = document.getElementById("b-closing-letter");
  const letterCharCount = document.getElementById("letter-char-count");
  const letterSignoffPreview = document.getElementById("letter-signoff-preview");
  const saveDraftBtn = document.getElementById("save-draft-btn");
  const publishLockBtn = document.getElementById("publish-lock-btn");

  const replyModal = document.getElementById("reply-modal");
  const replyModalTitle = document.getElementById("reply-modal-title");
  const replyModalBody = document.getElementById("reply-modal-body");
  const replyModalMeta = document.getElementById("reply-modal-meta");
  const replyModalClose = document.getElementById("reply-modal-close");

  const wipeModal = document.getElementById("wipe-modal");
  const openWipeModalBtn = document.getElementById("open-wipe-modal-btn");
  const wipeConfirmInput = document.getElementById("wipe-confirm-input");
  const wipeError = document.getElementById("wipe-error");
  const wipeCancelBtn = document.getElementById("wipe-cancel-btn");
  const wipeSubmitBtn = document.getElementById("wipe-submit-btn");

  function wordCount(text) {
    return (text || "")
      .trim()
      .split(/\s+/)
      .filter(Boolean).length;
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function showGlobalAlert(msg, isError = false) {
    if (!alertEl) return;
    alertEl.textContent = msg;
    alertEl.classList.remove(
      "hidden",
      "border-astrophage/70",
      "bg-astrophage/15",
      "text-ivory",
      "border-tau-emerald/60",
      "bg-tau-emerald/10",
      "text-champagne"
    );
    alertEl.classList.add(
      ...(isError
        ? ["border-astrophage/70", "bg-astrophage/15", "text-ivory"]
        : ["border-tau-emerald/60", "bg-tau-emerald/10", "text-champagne"])
    );
  }

  function setBuilderError(msg) {
    if (!builderError) return;
    if (!msg) {
      builderError.classList.add("hidden");
      builderError.textContent = "";
      return;
    }
    builderError.textContent = msg;
    builderError.classList.remove("hidden");
    builderError.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function handleUnauthorized(res) {
    if (res.status === 401) {
      window.location.href = "/admin/login";
      return true;
    }
    return false;
  }

  // -------------------------------------------------------------------------
  // Roster Table Rendering
  // -------------------------------------------------------------------------
  function statusBadgeHtml(status) {
    if (status === "unlocked") {
      return '<span class="inline-flex items-center px-2.5 py-0.5 rounded-full border border-tau-emerald/60 bg-tau-emerald/15 font-mono text-[10px] uppercase tracking-[0.12em] text-tau-emerald">Unlocked</span>';
    }
    if (status === "locked") {
      return '<span class="inline-flex items-center px-2.5 py-0.5 rounded-full border border-solar-gold/60 bg-solar-gold/15 font-mono text-[10px] uppercase tracking-[0.12em] text-solar-gold">Locked / Countdown</span>';
    }
    return '<span class="inline-flex items-center px-2.5 py-0.5 rounded-full border border-ivory/30 bg-obsidian font-mono text-[10px] uppercase tracking-[0.12em] text-ivory/75">Draft</span>';
  }

  function renderRoster() {
    rosterCount.textContent = `${wrappeds.length} total`;
    if (wrappeds.length === 0) {
      if (rosterMobileCards) rosterMobileCards.innerHTML = "";
      if (rosterTbody) rosterTbody.innerHTML = "";
      emptyRoster.classList.remove("hidden");
      return;
    }
    emptyRoster.classList.add("hidden");

    const buildRows = (isMobile) =>
      wrappeds
        .map((item) => {
          const isUnlocked = item.status === "unlocked";
          const reply = item.reply_letter;
          const replyCell = reply
            ? `<button type="button" data-view-reply="${escapeHtml(item.id)}" class="min-h-[36px] md:min-h-0 px-3 py-1.5 md:px-2.5 md:py-1 rounded border border-solar-gold/50 bg-solar-gold/10 font-mono text-[11px] text-champagne hover:bg-solar-gold/25 transition">View Reply</button>`
            : `<span class="font-mono text-xs text-ivory/45">None</span>`;
          const unlockDisplay = escapeHtml((item.unlock_local_dt || "").replace("T", " "));
          const editDisabledAttr = isUnlocked ? "disabled title='Unlocked Wrappeds are immutable'" : "";
          const editCls = isUnlocked ? "opacity-35 cursor-not-allowed" : "hover:border-solar-gold hover:text-champagne";
          const delCls = isUnlocked ? "opacity-35 cursor-not-allowed" : "hover:bg-astrophage/30";
          const btnPad = isMobile ? "min-h-[44px] px-3 py-2 text-center justify-center" : "px-2.5 py-1.5";
          const actionsHtml = `
            <a href="/admin/preview/${encodeURIComponent(item.slug)}" target="_blank" class="inline-flex items-center ${btnPad} rounded border border-solar-gold/40 bg-obsidian font-mono text-[11px] text-champagne hover:bg-solar-gold/15 transition">Preview</a>
            <button type="button" data-copy-slug="${escapeHtml(item.slug)}" class="inline-flex items-center ${btnPad} rounded border border-solar-gold/40 bg-obsidian font-mono text-[11px] text-solar-gold hover:bg-solar-gold/15 transition">Copy Link</button>
            <button type="button" data-edit-id="${escapeHtml(item.id)}" ${editDisabledAttr} class="inline-flex items-center ${btnPad} rounded border border-ivory/25 bg-obsidian font-mono text-[11px] text-ivory/85 transition ${editCls}">Edit</button>
            <button type="button" data-delete-id="${escapeHtml(item.id)}" ${editDisabledAttr} class="inline-flex items-center ${btnPad} rounded border border-astrophage/55 bg-astrophage/10 font-mono text-[11px] text-ivory/90 transition ${delCls}">Delete</button>
          `;

          if (isMobile) {
            return `
              <div class="p-4 space-y-3 min-w-0">
                <div class="flex flex-wrap items-start justify-between gap-2 min-w-0">
                  <div class="min-w-0 flex-1">
                    <div class="font-semibold text-ivory break-words">${escapeHtml(item.recipient_label)}</div>
                    <div class="font-mono text-[11px] text-ivory/50 break-all">/w/${escapeHtml(item.slug)}</div>
                  </div>
                  <div class="shrink-0">${statusBadgeHtml(item.status)}</div>
                </div>
                <div class="grid grid-cols-1 gap-1.5 text-xs">
                  <div class="font-mono text-ivory/80 break-words"><span class="text-solar-gold/75">Unlock:</span> ${unlockDisplay}</div>
                  <div class="flex items-center gap-2 font-mono text-ivory/80"><span class="text-solar-gold/75">Reply:</span> ${replyCell}</div>
                </div>
                <div class="grid grid-cols-2 gap-2 pt-1">${actionsHtml}</div>
              </div>
            `;
          }

          return `
            <tr class="hover:bg-obsidian/40 transition">
              <td class="px-5 py-3.5">
                <div class="font-semibold text-ivory break-words">${escapeHtml(item.recipient_label)}</div>
                <div class="font-mono text-[11px] text-ivory/50 break-all">/w/${escapeHtml(item.slug)}</div>
              </td>
              <td class="px-5 py-3.5">${statusBadgeHtml(item.status)}</td>
              <td class="px-5 py-3.5 font-mono text-xs text-ivory/80">${unlockDisplay}</td>
              <td class="px-5 py-3.5">${replyCell}</td>
              <td class="px-5 py-3.5"><div class="flex flex-wrap items-center justify-end gap-2">${actionsHtml}</div></td>
            </tr>
          `;
        })
        .join("");

    if (rosterMobileCards) rosterMobileCards.innerHTML = buildRows(true);
    if (rosterTbody) rosterTbody.innerHTML = buildRows(false);
  }

  async function refreshRoster() {
    const res = await fetch("/api/admin/wrappeds");
    if (handleUnauthorized(res)) return;
    const data = await res.json();
    if (res.ok) {
      wrappeds = data.wrappeds || [];
      renderRoster();
    }
  }

  // -------------------------------------------------------------------------
  // Builder UI & Validators
  // -------------------------------------------------------------------------
  function syncTemplateSelector() {
    const used = new Set(builderSlides.map((s) => Number(s.template_id)));
    let firstAvailable = null;
    Array.from(addTemplateSelect.options).forEach((opt) => {
      const tid = Number(opt.value);
      opt.disabled = used.has(tid);
      if (!used.has(tid) && firstAvailable === null) firstAvailable = opt.value;
    });
    if (firstAvailable && used.has(Number(addTemplateSelect.value))) {
      addTemplateSelect.value = firstAvailable;
    }
    addSlideBtn.disabled = builderSlides.length >= 5 || firstAvailable === null;
    slidesCountEl.textContent = String(builderSlides.length);
  }

  function renderVideoSection() {
    if (builderVideoUrl) {
      videoAttachedInfo.classList.remove("hidden");
      removeVideoBtn.classList.remove("hidden");
      videoMetaText.textContent = "Act 2 Video Attached (validated 30s–120s, ≤48 MB)";
      videoPreviewLink.href = builderVideoUrl;
    } else {
      videoAttachedInfo.classList.add("hidden");
      removeVideoBtn.classList.add("hidden");
      videoMetaText.textContent = "";
      videoPreviewLink.href = "#";
    }
  }

  function renderSlides() {
    syncTemplateSelector();
    slidesContainer.innerHTML = builderSlides
      .map((slide, index) => {
        const tid = Number(slide.template_id);
        const meta = TEMPLATE_META[tid];
        const canRemove = builderSlides.length > 2;

        let bodyHtml = "";
        if (tid === 3) {
          const lines = Array.isArray(slide.log_lines) && slide.log_lines.length ? slide.log_lines : ["", ""];
          slide.log_lines = lines;
          bodyHtml = `
            <div class="space-y-2">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <span class="font-mono text-[11px] text-ivory/75">2 to 7 log lines (strictly ≤ 45 characters each)</span>
                <button type="button" data-add-log="${index}" ${lines.length >= 7 ? "disabled" : ""} class="min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1 rounded border border-solar-gold/45 bg-hull font-mono text-[11px] text-champagne hover:bg-solar-gold/15 disabled:opacity-40">
                  + Add Line (${lines.length}/7)
                </button>
              </div>
              <div class="space-y-2">
                ${lines
                  .map((line, lIdx) => {
                    const len = (line || "").length;
                    const bad = len > 45;
                    return `
                      <div class="flex items-center gap-1.5 sm:gap-2 min-w-0">
                        <span class="font-mono text-[10px] text-solar-gold w-11 shrink-0">LOG ${String(lIdx + 1).padStart(2, "0")}</span>
                        <input
                          type="text"
                          data-log-input="${index}:${lIdx}"
                          value="${escapeHtml(line)}"
                          maxlength="60"
                          placeholder="Max 45 characters..."
                          class="w-full flex-1 min-w-0 min-h-[40px] rounded border ${bad ? "border-astrophage" : "border-solar-gold/30"} bg-hull px-2.5 sm:px-3 py-1.5 font-mono text-xs text-ivory focus:border-solar-gold focus:outline-none"
                        />
                        <span data-log-counter="${index}:${lIdx}" class="font-mono text-[10px] w-10 sm:w-14 text-right shrink-0 ${bad ? "text-astrophage font-bold" : "text-ivory/60"}">${len}/45</span>
                        <button type="button" data-del-log="${index}:${lIdx}" ${lines.length <= 2 ? "disabled" : ""} class="min-h-[40px] min-w-[36px] px-2 py-1 rounded border border-ivory/20 font-mono text-xs text-ivory/70 hover:text-astrophage shrink-0 disabled:opacity-30">×</button>
                      </div>
                    `;
                  })
                  .join("")}
              </div>
            </div>
          `;
        } else {
          const wc = wordCount(slide.answer_text || "");
          const badWords = wc > meta.maxWords;
          const fixedBadgeHtml = meta.fixedBadge
            ? `<div class="inline-flex items-center gap-2 px-2.5 py-1 rounded-full bg-solar-gold text-obsidian font-display font-bold text-[10px] tracking-[0.12em]">FIXED BADGE: ${meta.fixedBadge}</div>`
            : "";

          let photoHtml = "";
          if (meta.photo) {
            const hasPhoto = Boolean(slide.photo_url);
            const hasRawInSession = Boolean(rawPhotoFiles[tid]);
            const previewSrc = slide._localPreviewUrl || slide.photo_url || "";
            const reCropLabel = hasRawInSession ? "Re-adjust Crop" : "Replace & Re-crop Photo";
            const reCropAction = hasRawInSession ? `data-readjust-photo="${index}"` : `data-choose-photo="${index}"`;
            photoHtml = `
              <div class="flex flex-wrap items-center gap-4 pt-2 border-t border-solar-gold/15">
                <input type="file" accept="image/jpeg,image/png,image/webp" data-photo-file="${index}" class="hidden" />
                ${
                  hasPhoto
                    ? `<img src="${escapeHtml(previewSrc)}" alt="4:5 preview" class="w-16 h-20 object-cover rounded border border-solar-gold/60 bg-black shrink-0" />`
                    : `<div class="w-16 h-20 rounded border border-dashed border-solar-gold/40 bg-obsidian flex items-center justify-center font-mono text-[9px] text-solar-gold/70 text-center px-1 shrink-0">4:5<br/>REQ</div>`
                }
                <div class="space-y-1.5 min-w-0 flex-1">
                  <div class="flex flex-wrap items-center gap-2">
                    <button type="button" data-choose-photo="${index}" class="min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1.5 rounded border border-solar-gold/55 bg-hull font-mono text-xs text-champagne hover:bg-solar-gold/15 transition">
                      ${hasPhoto ? "Upload New Photo" : "Choose 4:5 Photo (≤10 MB)"}
                    </button>
                    ${
                      hasPhoto
                        ? `<button type="button" ${reCropAction} class="min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1.5 rounded border border-ivory/25 bg-obsidian font-mono text-xs text-ivory/85 hover:border-solar-gold transition">${reCropLabel}</button>`
                        : ""
                    }
                  </div>
                  <p data-photo-err="${index}" class="hidden font-mono text-[11px] text-astrophage break-words"></p>
                  <p class="font-mono text-[10px] text-ivory/55 break-words">${hasPhoto ? "1080×1350 4:5 baked & uploaded to wrapped2026" : "JPG, PNG, or WebP • Interactive 4:5 cropper opens automatically"}</p>
                </div>
              </div>
            `;
          }

          bodyHtml = `
            <div class="space-y-2.5">
              ${fixedBadgeHtml}
              <div>
                <textarea
                  rows="2"
                  data-answer-input="${index}"
                  placeholder="Enter text (max ${meta.maxWords} words)..."
                  class="w-full rounded-lg border ${badWords ? "border-astrophage" : "border-solar-gold/30"} bg-hull px-3 py-2 text-sm text-ivory focus:border-solar-gold focus:outline-none"
                >${escapeHtml(slide.answer_text || "")}</textarea>
                <div class="mt-1 flex justify-between font-mono text-[11px]">
                  <span class="text-ivory/50">Required • ≤ ${meta.maxWords} words</span>
                  <span data-word-counter="${index}" class="${badWords ? "text-astrophage font-bold" : "text-solar-gold"}">${wc} / ${meta.maxWords} words</span>
                </div>
              </div>
              ${photoHtml}
            </div>
          `;
        }

        return `
          <div class="rounded-xl border border-solar-gold/35 bg-hull/90 p-3.5 sm:p-4 space-y-3 min-w-0">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="flex items-center gap-2 min-w-0">
                <span class="px-2 py-0.5 rounded bg-solar-gold/15 border border-solar-gold/40 font-mono text-[11px] font-bold text-solar-gold shrink-0">
                  #${index + 1}
                </span>
                <h4 class="font-display font-bold text-xs uppercase tracking-[0.06em] text-champagne break-words">
                  ${meta.name}
                </h4>
              </div>
              <div class="flex items-center gap-1.5 shrink-0">
                <button type="button" data-move-up="${index}" ${index === 0 ? "disabled" : ""} class="min-h-[38px] min-w-[38px] px-2 py-1 rounded border border-ivory/20 font-mono text-xs text-ivory/80 hover:border-solar-gold disabled:opacity-30">↑</button>
                <button type="button" data-move-down="${index}" ${index === builderSlides.length - 1 ? "disabled" : ""} class="min-h-[38px] min-w-[38px] px-2 py-1 rounded border border-ivory/20 font-mono text-xs text-ivory/80 hover:border-solar-gold disabled:opacity-30">↓</button>
                <button type="button" data-remove-slide="${index}" ${canRemove ? "" : "disabled title='Minimum 2 slides required'"} class="min-h-[38px] px-2.5 py-1 rounded border border-astrophage/50 font-mono text-xs text-ivory/85 hover:bg-astrophage/25 disabled:opacity-30">Remove</button>
              </div>
            </div>
            ${bodyHtml}
          </div>
        `;
      })
      .join("");
  }

  function openNewBuilder() {
    editingId = null;
    editingSlug = null;
    rawPhotoFiles = {};
    builderVideoUrl = "";
    builderHeading.textContent = "New Human Wrapped";
    recipientInput.value = "";
    senderInput.value = senderDefault;
    unlockInput.value = localDatetimePlusMinutes(5);
    letterInput.value = "";
    builderSlides = [
      { template_id: 1, answer_text: "" },
      { template_id: 5, answer_text: "" },
    ];
    setBuilderError("");
    updateLetterCounters();
    renderVideoSection();
    renderSlides();
    builderPanel.classList.remove("hidden");
    builderPanel.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function openEditBuilder(item) {
    if (item.status === "unlocked") return;
    editingId = item.id;
    editingSlug = item.slug;
    rawPhotoFiles = {};
    builderVideoUrl = item.video_url || "";
    builderHeading.textContent = `Edit Wrapped — ${item.recipient_label}`;
    recipientInput.value = item.recipient_label || "";
    senderInput.value = item.sender_name || senderDefault;
    unlockInput.value = (item.unlock_local_dt || "2027-01-01T00:00:00").slice(0, 16);
    letterInput.value = item.closing_letter || "";
    builderSlides = (item.slides_json || []).map((s) => ({
      template_id: Number(s.template_id),
      answer_text: s.answer_text || "",
      log_lines: Array.isArray(s.log_lines) ? [...s.log_lines] : undefined,
      photo_url: s.photo_url || "",
    }));
    setBuilderError("");
    updateLetterCounters();
    renderVideoSection();
    renderSlides();
    builderPanel.classList.remove("hidden");
    builderPanel.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function updateLetterCounters() {
    const len = (letterInput.value || "").length;
    letterCharCount.textContent = `${len} / 2,000 chars`;
    letterCharCount.classList.toggle("text-astrophage", len > 2000);
    letterSignoffPreview.textContent = `— ${(senderInput.value || senderDefault).trim() || senderDefault}`;
  }

  function validateBuilderClient(targetStatus) {
    const label = recipientInput.value.trim();
    const sender = senderInput.value.trim();
    const unlockDt = unlockInput.value.trim();
    const letter = letterInput.value.trim();

    if (!label) return "Recipient Label is required.";
    if (!sender) return "Sender Name is required.";
    if (!unlockDt) return "Target Unlock date & time is required.";
    if (builderSlides.length < 2 || builderSlides.length > 5) return "Select 2 to 5 Act 1 story cards.";

    const seen = new Set();
    for (let i = 0; i < builderSlides.length; i++) {
      const s = builderSlides[i];
      const tid = Number(s.template_id);
      if (seen.has(tid)) return `Duplicate Template ${tid} is not allowed.`;
      seen.add(tid);
      const meta = TEMPLATE_META[tid];

      if (tid === 3) {
        const lines = (s.log_lines || []).map((l) => l.trim()).filter(Boolean);
        if (lines.length < 2 || lines.length > 7) return "Template 3 (Hail Mary Log) requires 2 to 7 non-empty lines.";
        for (let k = 0; k < lines.length; k++) {
          if (lines[k].length > 45) return `Template 3 line ${k + 1} exceeds 45 characters.`;
        }
      } else {
        const wc = wordCount(s.answer_text || "");
        if (wc === 0) return `${meta.name} requires caption/answer text.`;
        if (wc > meta.maxWords) return `${meta.name} exceeds ${meta.maxWords} words (${wc} words).`;
        if (meta.photo && !s.photo_url) return `${meta.name} requires a cropped 4:5 photo.`;
      }
    }

    if (letter.length > 2000) return "Closing letter cannot exceed 2,000 characters.";
    if (targetStatus === "locked" && !letter) return "Closing letter is required before publishing & locking.";
    return null;
  }

  async function submitWrapped(targetStatus) {
    const clientErr = validateBuilderClient(targetStatus);
    if (clientErr) {
      setBuilderError(clientErr);
      return;
    }
    setBuilderError("");
    saveDraftBtn.disabled = true;
    publishLockBtn.disabled = true;

    const payload = {
      recipient_label: recipientInput.value.trim(),
      sender_name: senderInput.value.trim(),
      unlock_local_dt: unlockInput.value.trim(),
      status: targetStatus,
      slides: builderSlides.map((s) => {
        const tid = Number(s.template_id);
        if (tid === 3) {
          return {
            template_id: 3,
            log_lines: (s.log_lines || []).map((l) => l.trim()).filter(Boolean),
          };
        }
        const obj = { template_id: tid, answer_text: (s.answer_text || "").trim() };
        if (TEMPLATE_META[tid].photo) obj.photo_url = s.photo_url;
        return obj;
      }),
      video_url: builderVideoUrl || null,
      closing_letter: letterInput.value.trim(),
      music_track: "moment",
    };

    try {
      const url = editingId ? `/api/admin/wrappeds/${encodeURIComponent(editingId)}` : "/api/admin/wrappeds";
      const method = editingId ? "PUT" : "POST";
      const res = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (handleUnauthorized(res)) return;
      const data = await res.json();
      if (!res.ok) {
        setBuilderError(data.detail || "Failed to save Wrapped.");
        return;
      }
      builderPanel.classList.add("hidden");
      showGlobalAlert(
        targetStatus === "locked"
          ? `Published & locked Wrapped for ${data.wrapped.recipient_label} (/w/${data.wrapped.slug}).`
          : `Saved draft for ${data.wrapped.recipient_label}.`
      );
      await refreshRoster();
    } catch (err) {
      setBuilderError("Network error while saving Wrapped.");
    } finally {
      saveDraftBtn.disabled = false;
      publishLockBtn.disabled = false;
    }
  }

  // -------------------------------------------------------------------------
  // Act 2 Video Client Validation & Direct Signed-URL PUT Upload
  // -------------------------------------------------------------------------
  function setVideoError(msg) {
    if (!msg) {
      videoError.classList.add("hidden");
      videoError.textContent = "";
      return;
    }
    videoError.textContent = msg;
    videoError.classList.remove("hidden");
  }

  function validateVideoMetadata(file) {
    return new Promise((resolve, reject) => {
      const ext = (file.name.split(".").pop() || "").toLowerCase();
      const allowedMime = file.type === "video/mp4" || file.type === "video/quicktime";
      const allowedExt = ext === "mp4" || ext === "mov";
      if (!allowedMime && !allowedExt) {
        reject(new Error("Unsupported video format. Upload MP4 or MOV (720p vertical MP4 H.264/AAC recommended)."));
        return;
      }
      if (file.size > MAX_VIDEO_BYTES) {
        const mb = (file.size / (1024 * 1024)).toFixed(1);
        reject(new Error(`Video is ${mb} MB. Maximum allowed size is 48 MB.`));
        return;
      }

      const probeUrl = URL.createObjectURL(file);
      const video = document.createElement("video");
      video.preload = "metadata";
      video.onloadedmetadata = () => {
        const dur = video.duration;
        URL.revokeObjectURL(probeUrl);
        if (!Number.isFinite(dur) || dur < MIN_VIDEO_SEC || dur > MAX_VIDEO_SEC) {
          reject(new Error(`Video duration is ${Math.round(dur || 0)}s. Must be between 30s and 120s.`));
          return;
        }
        resolve({
          duration: dur,
          contentType: file.type === "video/quicktime" || ext === "mov" ? "video/quicktime" : "video/mp4",
        });
      };
      video.onerror = () => {
        URL.revokeObjectURL(probeUrl);
        reject(new Error("Could not read video metadata. Use MP4 (H.264/AAC) or MOV."));
      };
      video.src = probeUrl;
    });
  }

  function uploadWithProgress(signedUrl, file, contentType, onProgress) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("PUT", signedUrl, true);
      xhr.setRequestHeader("Content-Type", contentType);
      xhr.upload.onprogress = (evt) => {
        if (evt.lengthComputable && onProgress) {
          onProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      };
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) resolve();
        else reject(new Error(`Direct video upload failed (HTTP ${xhr.status}).`));
      };
      xhr.onerror = () => reject(new Error("Network error during direct video upload."));
      xhr.send(file);
    });
  }

  chooseVideoBtn?.addEventListener("click", () => videoFileInput?.click());
  removeVideoBtn?.addEventListener("click", () => {
    builderVideoUrl = "";
    videoFileInput.value = "";
    setVideoError("");
    renderVideoSection();
  });

  videoFileInput?.addEventListener("change", async () => {
    const file = videoFileInput.files?.[0];
    if (!file) return;
    setVideoError("");
    try {
      const { duration, contentType } = await validateVideoMetadata(file);
      videoProgressWrap.classList.remove("hidden");
      videoProgressLabel.textContent = `Minting signed URL (${Math.round(duration)}s)...`;
      videoProgressPct.textContent = "0%";
      videoProgressBar.style.width = "0%";
      chooseVideoBtn.disabled = true;

      const signRes = await fetch("/api/admin/uploads/sign", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          filename: file.name,
          content_type: contentType,
          size_bytes: file.size,
          kind: "video",
          slug: editingSlug || "draft",
        }),
      });
      if (handleUnauthorized(signRes)) return;
      const signData = await signRes.json();
      if (!signRes.ok) throw new Error(signData.detail || "Failed to mint signed video URL.");

      videoProgressLabel.textContent = "Uploading directly to wrapped2026...";
      await uploadWithProgress(signData.signed_url, file, contentType, (pct) => {
        videoProgressPct.textContent = `${pct}%`;
        videoProgressBar.style.width = `${pct}%`;
      });

      builderVideoUrl = signData.public_url;
      renderVideoSection();
    } catch (err) {
      setVideoError(err.message || "Video upload failed.");
    } finally {
      chooseVideoBtn.disabled = false;
      videoProgressWrap.classList.add("hidden");
      videoFileInput.value = "";
    }
  });

  // -------------------------------------------------------------------------
  // Event Delegation: Roster (Mobile Cards + Desktop Table) & Builder
  // -------------------------------------------------------------------------
  async function handleRosterClick(e) {
    const copyBtn = e.target.closest("[data-copy-slug]");
    if (copyBtn) {
      const slug = copyBtn.getAttribute("data-copy-slug");
      const shareUrl = `${window.location.origin}/w/${slug}`;
      try {
        await navigator.clipboard.writeText(shareUrl);
        copyBtn.textContent = "Copied!";
        setTimeout(() => (copyBtn.textContent = "Copy Link"), 1600);
      } catch (_) {
        window.prompt("Copy Wrapped link:", shareUrl);
      }
      return;
    }

    const replyBtn = e.target.closest("[data-view-reply]");
    if (replyBtn) {
      const id = replyBtn.getAttribute("data-view-reply");
      const item = wrappeds.find((w) => String(w.id) === String(id));
      if (item?.reply_letter) {
        replyModalTitle.textContent = `${item.reply_letter.author_name} → ${item.recipient_label}`;
        replyModalBody.textContent = item.reply_letter.body;
        replyModalMeta.textContent = `Submitted: ${item.reply_letter.created_at || ""}`;
        replyModal.classList.remove("hidden");
      }
      return;
    }

    const editBtn = e.target.closest("[data-edit-id]");
    if (editBtn && !editBtn.disabled) {
      const id = editBtn.getAttribute("data-edit-id");
      const item = wrappeds.find((w) => String(w.id) === String(id));
      if (item) openEditBuilder(item);
      return;
    }

    const delBtn = e.target.closest("[data-delete-id]");
    if (delBtn && !delBtn.disabled) {
      const id = delBtn.getAttribute("data-delete-id");
      const item = wrappeds.find((w) => String(w.id) === String(id));
      if (!item || !window.confirm(`Delete Wrapped for "${item.recipient_label}"?`)) return;
      const res = await fetch(`/api/admin/wrappeds/${encodeURIComponent(id)}`, { method: "DELETE" });
      if (handleUnauthorized(res)) return;
      const data = await res.json();
      if (!res.ok) {
        showGlobalAlert(data.detail || "Delete failed.", true);
        return;
      }
      showGlobalAlert(`Deleted Wrapped for ${item.recipient_label}.`);
      await refreshRoster();
    }
  }

  rosterTbody?.addEventListener("click", handleRosterClick);
  rosterMobileCards?.addEventListener("click", handleRosterClick);

  slidesContainer?.addEventListener("input", (e) => {
    const answerInput = e.target.closest("[data-answer-input]");
    if (answerInput) {
      const idx = Number(answerInput.getAttribute("data-answer-input"));
      builderSlides[idx].answer_text = answerInput.value;
      const meta = TEMPLATE_META[Number(builderSlides[idx].template_id)];
      const wc = wordCount(answerInput.value);
      const counter = slidesContainer.querySelector(`[data-word-counter="${idx}"]`);
      if (counter) {
        counter.textContent = `${wc} / ${meta.maxWords} words`;
        counter.className = wc > meta.maxWords ? "text-astrophage font-bold" : "text-solar-gold";
      }
      answerInput.classList.toggle("border-astrophage", wc > meta.maxWords);
      answerInput.classList.toggle("border-solar-gold/30", wc <= meta.maxWords);
      return;
    }

    const logInput = e.target.closest("[data-log-input]");
    if (logInput) {
      const [sIdx, lIdx] = logInput.getAttribute("data-log-input").split(":").map(Number);
      builderSlides[sIdx].log_lines[lIdx] = logInput.value;
      const len = logInput.value.length;
      const counter = slidesContainer.querySelector(`[data-log-counter="${sIdx}:${lIdx}"]`);
      if (counter) {
        counter.textContent = `${len}/45`;
        counter.className = `font-mono text-[10px] w-14 text-right ${len > 45 ? "text-astrophage font-bold" : "text-ivory/60"}`;
      }
      logInput.classList.toggle("border-astrophage", len > 45);
      logInput.classList.toggle("border-solar-gold/30", len <= 45);
    }
  });

  slidesContainer?.addEventListener("click", (e) => {
    const upBtn = e.target.closest("[data-move-up]");
    if (upBtn) {
      const idx = Number(upBtn.getAttribute("data-move-up"));
      if (idx > 0) {
        [builderSlides[idx - 1], builderSlides[idx]] = [builderSlides[idx], builderSlides[idx - 1]];
        renderSlides();
      }
      return;
    }

    const downBtn = e.target.closest("[data-move-down]");
    if (downBtn) {
      const idx = Number(downBtn.getAttribute("data-move-down"));
      if (idx < builderSlides.length - 1) {
        [builderSlides[idx], builderSlides[idx + 1]] = [builderSlides[idx + 1], builderSlides[idx]];
        renderSlides();
      }
      return;
    }

    const remBtn = e.target.closest("[data-remove-slide]");
    if (remBtn && builderSlides.length > 2) {
      const idx = Number(remBtn.getAttribute("data-remove-slide"));
      builderSlides.splice(idx, 1);
      renderSlides();
      return;
    }

    const addLogBtn = e.target.closest("[data-add-log]");
    if (addLogBtn) {
      const idx = Number(addLogBtn.getAttribute("data-add-log"));
      if (builderSlides[idx].log_lines.length < 7) {
        builderSlides[idx].log_lines.push("");
        renderSlides();
      }
      return;
    }

    const delLogBtn = e.target.closest("[data-del-log]");
    if (delLogBtn) {
      const [sIdx, lIdx] = delLogBtn.getAttribute("data-del-log").split(":").map(Number);
      if (builderSlides[sIdx].log_lines.length > 2) {
        builderSlides[sIdx].log_lines.splice(lIdx, 1);
        renderSlides();
      }
      return;
    }

    const choosePhotoBtn = e.target.closest("[data-choose-photo]");
    if (choosePhotoBtn) {
      const idx = Number(choosePhotoBtn.getAttribute("data-choose-photo"));
      slidesContainer.querySelector(`[data-photo-file="${idx}"]`)?.click();
      return;
    }

    const readjustBtn = e.target.closest("[data-readjust-photo]");
    if (readjustBtn) {
      const idx = Number(readjustBtn.getAttribute("data-readjust-photo"));
      const tid = Number(builderSlides[idx].template_id);
      const rawFile = rawPhotoFiles[tid];
      if (!rawFile) return;
      window.Cropper4x5.openModalWithFile(rawFile, {
        slugHint: editingSlug || "draft",
        onSuccess: ({ publicUrl, localPreviewUrl }) => {
          builderSlides[idx].photo_url = publicUrl;
          builderSlides[idx]._localPreviewUrl = localPreviewUrl;
          renderSlides();
        },
        onError: (msg) => {
          const errEl = slidesContainer.querySelector(`[data-photo-err="${idx}"]`);
          if (errEl) {
            errEl.textContent = msg;
            errEl.classList.remove("hidden");
          }
        },
      });
    }
  });

  slidesContainer?.addEventListener("change", (e) => {
    const fileInput = e.target.closest("[data-photo-file]");
    if (!fileInput) return;
    const idx = Number(fileInput.getAttribute("data-photo-file"));
    const file = fileInput.files?.[0];
    fileInput.value = "";
    if (!file) return;

    const errEl = slidesContainer.querySelector(`[data-photo-err="${idx}"]`);
    if (errEl) {
      errEl.textContent = "";
      errEl.classList.add("hidden");
    }

    const tid = Number(builderSlides[idx].template_id);
    window.Cropper4x5.openModalWithFile(file, {
      slugHint: editingSlug || "draft",
      onSuccess: ({ publicUrl, localPreviewUrl, rawFile }) => {
        rawPhotoFiles[tid] = rawFile;
        builderSlides[idx].photo_url = publicUrl;
        builderSlides[idx]._localPreviewUrl = localPreviewUrl;
        renderSlides();
      },
      onError: (msg) => {
        if (errEl) {
          errEl.textContent = msg;
          errEl.classList.remove("hidden");
        }
      },
    });
  });

  addSlideBtn?.addEventListener("click", () => {
    if (builderSlides.length >= 5) return;
    const tid = Number(addTemplateSelect.value);
    if (builderSlides.some((s) => Number(s.template_id) === tid)) return;
    if (tid === 3) {
      builderSlides.push({ template_id: 3, log_lines: ["", ""] });
    } else if (TEMPLATE_META[tid].photo) {
      builderSlides.push({ template_id: tid, answer_text: "", photo_url: "" });
    } else {
      builderSlides.push({ template_id: tid, answer_text: "" });
    }
    renderSlides();
  });

  newWrappedBtn?.addEventListener("click", openNewBuilder);
  unlockNowBtn?.addEventListener("click", () => {
    unlockInput.value = localDatetimePlusMinutes(0);
  });
  unlockPlus5mBtn?.addEventListener("click", () => {
    unlockInput.value = localDatetimePlusMinutes(5);
  });
  builderCancelBtn?.addEventListener("click", () => builderPanel.classList.add("hidden"));
  letterInput?.addEventListener("input", updateLetterCounters);
  senderInput?.addEventListener("input", updateLetterCounters);
  saveDraftBtn?.addEventListener("click", () => submitWrapped("draft"));
  publishLockBtn?.addEventListener("click", () => submitWrapped("locked"));

  replyModalClose?.addEventListener("click", () => replyModal.classList.add("hidden"));
  openWipeModalBtn?.addEventListener("click", () => {
    wipeConfirmInput.value = "";
    wipeError.classList.add("hidden");
    wipeModal.classList.remove("hidden");
  });
  wipeCancelBtn?.addEventListener("click", () => wipeModal.classList.add("hidden"));
  wipeSubmitBtn?.addEventListener("click", async () => {
    const confirmation = wipeConfirmInput.value.trim();
    if (confirmation !== "WIPE 2026") {
      wipeError.textContent = 'Please type "WIPE 2026" exactly.';
      wipeError.classList.remove("hidden");
      return;
    }
    wipeSubmitBtn.disabled = true;
    try {
      const res = await fetch("/api/admin/wipe-all", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ confirmation }),
      });
      if (handleUnauthorized(res)) return;
      const data = await res.json();
      if (!res.ok) {
        wipeError.textContent = data.detail || "Wipe failed.";
        wipeError.classList.remove("hidden");
        return;
      }
      wipeModal.classList.add("hidden");
      builderPanel.classList.add("hidden");
      showGlobalAlert(`Wiped all 2026 data (removed ${data.storage_removed} storage objects).`);
      await refreshRoster();
    } catch (_) {
      wipeError.textContent = "Network error while wiping data.";
      wipeError.classList.remove("hidden");
    } finally {
      wipeSubmitBtn.disabled = false;
    }
  });

  renderRoster();
})();
