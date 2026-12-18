(() => {
  const MUTE_KEY = "hw_audio_muted";
  const TIME_KEY = "hw_audio_time";

  function init() {
    const audioEl = document.getElementById("act3-audio");
    if (!audioEl) return { tryPlay: () => {}, syncOnSlideChange: () => {} };

    // Hide duplicate top-chrome toggle on Act 3 since closing_letter.html has its own header toggle
    document
      .querySelectorAll('[data-template-id="9"] [data-chrome-audio-toggle="true"]')
      .forEach((el) => el.classList.add("hidden"));

    let audioMuted = sessionStorage.getItem(MUTE_KEY) === "1";
    let blockedByAutoplay = false;
    let hasSeekedSavedTime = false;
    const savedTime = parseFloat(sessionStorage.getItem(TIME_KEY) || "0");

    // Non-intrusive floating cue shown ONLY if browser blocks initial autoplay
    const soundPrompt = document.createElement("button");
    soundPrompt.type = "button";
    soundPrompt.id = "hw-sound-prompt";
    soundPrompt.setAttribute("data-swipe-ignore", "true");
    soundPrompt.setAttribute("data-export-hide", "true");
    soundPrompt.className =
      "hidden fixed bottom-16 left-1/2 -translate-x-1/2 z-40 px-4 py-1.5 rounded-full border border-solar-gold/75 bg-obsidian/90 text-champagne font-mono text-[10px] tracking-[0.16em] uppercase shadow-gold-glow animate-pulse";
    soundPrompt.textContent = "♪ Tap for sound";
    document.body.appendChild(soundPrompt);

    function applySavedTimeIfReady() {
      if (hasSeekedSavedTime || !Number.isFinite(savedTime) || savedTime <= 0) return;
      if (audioEl.readyState >= 1) {
        hasSeekedSavedTime = true;
        try {
          if (audioEl.duration && savedTime < audioEl.duration) {
            audioEl.currentTime = savedTime;
          }
        } catch (_) {}
      }
    }

    if (Number.isFinite(savedTime) && savedTime > 0) {
      if (audioEl.readyState >= 1) {
        applySavedTimeIfReady();
      } else {
        audioEl.addEventListener(
          "loadedmetadata",
          () => {
            applySavedTimeIfReady();
            if (audioEl.paused && !audioMuted) tryPlay();
          },
          { once: true }
        );
      }
    }

    function isAnyVideoPlaying() {
      return Array.from(document.querySelectorAll("video")).some((v) => !v.paused && !v.ended);
    }

    function syncIcons() {
      const effectivelyMuted = audioMuted || (blockedByAutoplay && audioEl.paused);
      document.querySelectorAll("[data-audio-toggle]").forEach((btn) => {
        const unmuted = btn.querySelector('[data-audio-icon="unmuted"]');
        const muted = btn.querySelector('[data-audio-icon="muted"]');
        if (unmuted && muted) {
          unmuted.classList.toggle("hidden", effectivelyMuted);
          muted.classList.toggle("hidden", !effectivelyMuted);
        }
      });
      const showPrompt = !audioMuted && blockedByAutoplay && audioEl.paused && !isAnyVideoPlaying();
      soundPrompt.classList.toggle("hidden", !showPrompt);
    }

    function savePosition() {
      try {
        sessionStorage.setItem(TIME_KEY, String(audioEl.currentTime || 0));
      } catch (_) {}
    }

    function tryPlay() {
      if (audioMuted || isAnyVideoPlaying() || document.visibilityState === "hidden") return;
      applySavedTimeIfReady();
      try {
        audioEl.loop = true;
        audioEl.volume = 0.55;
        audioEl.muted = false;
        const p = audioEl.play();
        if (p && typeof p.then === "function") {
          p.then(() => {
            blockedByAutoplay = false;
            syncIcons();
          }).catch((err) => {
            if (err && err.name === "NotAllowedError") {
              blockedByAutoplay = true;
              syncIcons();
            }
          });
        }
      } catch (_) {}
    }

    function pauseForVideoOrExit() {
      savePosition();
      if (!audioEl.paused) audioEl.pause();
    }

    soundPrompt.addEventListener("click", (e) => {
      e.stopPropagation();
      audioMuted = false;
      try {
        sessionStorage.setItem(MUTE_KEY, "0");
      } catch (_) {}
      tryPlay();
      syncIcons();
    });

    // Mute/unmute toggle handlers across all slides & reply page
    document.querySelectorAll("[data-audio-toggle]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        if (!audioMuted && blockedByAutoplay && audioEl.paused) {
          tryPlay();
          syncIcons();
          return;
        }
        audioMuted = !audioMuted;
        try {
          sessionStorage.setItem(MUTE_KEY, audioMuted ? "1" : "0");
        } catch (_) {}
        audioEl.muted = audioMuted;
        if (audioMuted) {
          audioEl.pause();
        } else {
          tryPlay();
        }
        syncIcons();
      });
    });

    audioEl.addEventListener("playing", () => {
      blockedByAutoplay = false;
      syncIcons();
    });

    if (audioEl.readyState < 2) {
      audioEl.addEventListener(
        "canplay",
        () => {
          if (audioEl.paused && !audioMuted && !blockedByAutoplay) tryPlay();
        },
        { once: true }
      );
    }

    // Pause background music while any Act 2 video plays; resume when paused/ended
    document.querySelectorAll("video").forEach((video) => {
      video.addEventListener("play", pauseForVideoOrExit);
      video.addEventListener("playing", pauseForVideoOrExit);
      video.addEventListener("pause", () => setTimeout(tryPlay, 0));
      video.addEventListener("ended", tryPlay);
    });

    // Unlock audio on the very first valid user activation gesture (click, touchend, pointerup, keydown)
    const unlockEvents = ["click", "touchend", "pointerup", "keydown"];
    const onFirstGesture = (e) => {
      if (e.target && e.target.closest && e.target.closest("[data-audio-toggle], #hw-sound-prompt")) return;
      if (audioEl.paused && !audioMuted && !isAnyVideoPlaying()) {
        tryPlay();
      }
    };
    unlockEvents.forEach((evt) =>
      document.addEventListener(evt, onFirstGesture, { capture: true, passive: true })
    );

    // Pause when switching apps/tabs or leaving the site; resume when returning to visible tab
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "hidden") {
        pauseForVideoOrExit();
      } else if (document.visibilityState === "visible") {
        tryPlay();
      }
    });
    window.addEventListener("pageshow", tryPlay);
    window.addEventListener("pagehide", pauseForVideoOrExit);

    syncIcons();
    tryPlay();

    return {
      tryPlay,
      syncOnSlideChange: () => {
        if (!isAnyVideoPlaying()) tryPlay();
      },
    };
  }

  window.AmbientAudio = { init };
})();
