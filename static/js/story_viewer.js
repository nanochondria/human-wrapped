(() => {
  function initStoryDeck(opts = {}) {
    const ctx = opts || {};
    const viewport = document.getElementById("story-viewport");
    const wrappers = Array.from(document.querySelectorAll("[data-slide-wrapper]"));
    const ambient = window.AmbientAudio ? window.AmbientAudio.init() : { tryPlay: () => {}, syncOnSlideChange: () => {} };
    const total = wrappers.length;

    let current = 0;
    let touchStartX = null;
    let touchStartY = null;
    let swipeIgnored = false;
    let transmissionTimer = null;

    function finishTransmissionIntro(section) {
      if (transmissionTimer) {
        clearTimeout(transmissionTimer);
        transmissionTimer = null;
      }
      const introEl = section?.querySelector("[data-transmission-intro]");
      const videoEl = section?.querySelector("video");
      if (introEl) introEl.classList.add("hidden");
      if (videoEl) {
        const p = videoEl.play();
        if (p && typeof p.catch === "function") p.catch(() => {});
      }
    }

    function startTransmissionIntro(section) {
      if (transmissionTimer) {
        clearTimeout(transmissionTimer);
        transmissionTimer = null;
      }
      const introEl = section?.querySelector("[data-transmission-intro]");
      const textEl = section?.querySelector("[data-transmission-text]");
      const videoEl = section?.querySelector("video");
      if (videoEl) {
        videoEl.pause();
        try {
          videoEl.currentTime = 0;
        } catch (_) {}
      }
      if (!introEl || !textEl) return;
      introEl.classList.remove("hidden");
      textEl.classList.remove("blink-three");
      void textEl.offsetWidth;
      textEl.classList.add("blink-three");

      introEl.onclick = (e) => {
        e.stopPropagation();
        finishTransmissionIntro(section);
      };
      transmissionTimer = setTimeout(() => {
        finishTransmissionIntro(section);
      }, 2450);
    }

    function showSlide(index, fromUserGesture = false) {
      if (index < 0 || index >= total) return;
      if (transmissionTimer) {
        clearTimeout(transmissionTimer);
        transmissionTimer = null;
      }
      document.querySelectorAll("video").forEach((v) => v.pause());

      current = index;
      wrappers.forEach((el, idx) => {
        const active = idx === current;
        el.classList.toggle("opacity-100", active);
        el.classList.toggle("pointer-events-auto", active);
        el.classList.toggle("z-10", active);
        el.classList.toggle("opacity-0", !active);
        el.classList.toggle("pointer-events-none", !active);
        el.classList.toggle("z-0", !active);
      });

      const activeSection = wrappers[current]?.querySelector("[data-template-id]");
      const templateId = activeSection?.getAttribute("data-template-id");

      if (templateId === "8") {
        startTransmissionIntro(activeSection);
      }
      if (fromUserGesture) {
        ambient.syncOnSlideChange();
      }
      if (typeof ctx.onSlideChange === "function") {
        ctx.onSlideChange(current, total);
      }
    }

    // Gesture-unlocked Act 3 transition (audio keeps playing continuously)
    document.querySelectorAll("[data-open-final-briefing]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        ambient.tryPlay();
        showSlide(total - 1, true);
      });
    });

    // Update Act 3 Reply CTA based on existing reply or Jan 15 cutoff
    const replyCta = document.querySelector('[data-template-id="9"] a[href$="/reply"]');
    if (replyCta) {
      if (ctx.hasExistingReply) {
        replyCta.textContent = "LETTER TRANSMITTED — VIEW REPLY";
        replyCta.classList.remove("bg-solar-gold", "text-obsidian", "hover:bg-champagne");
        replyCta.classList.add("border", "border-tau-emerald/75", "bg-tau-emerald/15", "text-champagne", "hover:bg-tau-emerald/25");
      } else if (ctx.isAfterCutoff) {
        replyCta.textContent = "REPLY WINDOW CLOSED (JAN 15 CUTOFF)";
        replyCta.setAttribute("aria-disabled", "true");
        replyCta.classList.remove("bg-solar-gold", "text-obsidian", "hover:bg-champagne", "shadow-gold-glow");
        replyCta.classList.add("border", "border-solar-gold/30", "bg-hull", "text-ivory/50", "cursor-not-allowed");
        replyCta.addEventListener("click", (e) => e.preventDefault());
      }
    }

    // PNG Card Export via html-to-image + Web Share API (with <a download> fallback)
    function downloadBlobFallback(blob, filename) {
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1500);
    }

    async function exportSlideAsPng(btn) {
      const slideEl = btn.closest('[data-export-card="true"]');
      if (!slideEl || !window.htmlToImage) return;

      const slideNum = String(slideEl.getAttribute("data-slide-index") || current + 1).padStart(2, "0");
      const filename = `human-wrapped-2026-slide-${slideNum}.png`;
      const isWebKit = /AppleWebKit/i.test(navigator.userAgent) && !/Chrome|Chromium|Edg/i.test(navigator.userAgent);
      const origHtml = btn.innerHTML;

      btn.disabled = true;
      btn.textContent = "...";
      slideEl.classList.add("is-exporting");

      try {
        if (document.fonts && document.fonts.ready) {
          await document.fonts.ready;
        }
        if (isWebKit) {
          await window.htmlToImage.toBlob(slideEl, { pixelRatio: 1, cacheBust: true }).catch(() => null);
        }
        const blob = await window.htmlToImage.toBlob(slideEl, {
          pixelRatio: 2,
          cacheBust: true,
          backgroundColor: "#07080B",
        });
        if (!blob) throw new Error("Empty image blob");

        const file = new File([blob], filename, { type: "image/png" });
        if (navigator.canShare && navigator.canShare({ files: [file] })) {
          try {
            await navigator.share({ files: [file], title: "Human Wrapped 2026" });
            return;
          } catch (err) {
            if (err && err.name === "AbortError") return;
          }
        }
        downloadBlobFallback(blob, filename);
      } catch (_) {
        alert("Unable to export PNG right now. Try taking a screenshot or opening in Safari/Chrome.");
      } finally {
        slideEl.classList.remove("is-exporting");
        btn.innerHTML = origHtml;
        btn.disabled = false;
      }
    }

    document.querySelectorAll("[data-save-card-btn]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        if (ctx.isPreview && !window.htmlToImage) {
          alert("Preview Mode: PNG export is active on the live recipient link (/w/<slug>).");
          return;
        }
        exportSlideAsPng(btn);
      });
    });

    // Tap navigation (ignoring interactive/scroll-isolated elements)
    viewport?.addEventListener("click", (e) => {
      if (e.target.closest('[data-swipe-ignore="true"], .tau-scroll, video, audio, button, a, input, textarea')) {
        return;
      }
      const rect = viewport.getBoundingClientRect();
      const relX = e.clientX - rect.left;
      if (relX < rect.width * 0.3) {
        showSlide(current - 1, true);
      } else {
        showSlide(current + 1, true);
      }
    });

    // Horizontal touch swipe navigation (strictly isolated from Act 2 video & Act 3 .tau-scroll)
    viewport?.addEventListener(
      "touchstart",
      (e) => {
        swipeIgnored = Boolean(
          e.target.closest('[data-swipe-ignore="true"], .tau-scroll, video, audio, button, a, input, textarea')
        );
        if (swipeIgnored || e.touches.length !== 1) return;
        touchStartX = e.touches[0].clientX;
        touchStartY = e.touches[0].clientY;
      },
      { passive: true }
    );

    viewport?.addEventListener(
      "touchend",
      (e) => {
        if (swipeIgnored || touchStartX === null || e.changedTouches.length !== 1) return;
        const dx = e.changedTouches[0].clientX - touchStartX;
        const dy = e.changedTouches[0].clientY - touchStartY;
        touchStartX = null;
        touchStartY = null;
        if (Math.abs(dx) > 42 && Math.abs(dx) > Math.abs(dy) * 1.2) {
          if (dx < 0) showSlide(current + 1, true);
          else showSlide(current - 1, true);
        }
      },
      { passive: true }
    );

    window.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") showSlide(current + 1, true);
      if (e.key === "ArrowLeft") showSlide(current - 1, true);
    });

    showSlide(0, false);
    return { showSlide, getCurrent: () => current, total };
  }

  window.initStoryDeck = initStoryDeck;
  if (window.__VIEWER_CTX__) {
    initStoryDeck(window.__VIEWER_CTX__);
  }
})();
