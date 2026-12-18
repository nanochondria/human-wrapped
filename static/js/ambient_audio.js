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
    const savedTime = parseFloat(sessionStorage.getItem(TIME_KEY) || "0");
    if (Number.isFinite(savedTime) && savedTime > 0) {
      const seekSaved = () => {
        try {
          if (audioEl.duration && savedTime < audioEl.duration) {
            audioEl.currentTime = savedTime;
          }
        } catch (_) {}
      };
      if (audioEl.readyState >= 1) seekSaved();
      else audioEl.addEventListener("loadedmetadata", seekSaved, { once: true });
    }

    function isAnyVideoPlaying() {
      return Array.from(document.querySelectorAll("video")).some((v) => !v.paused && !v.ended);
    }

    function syncIcons() {
      document.querySelectorAll("[data-audio-toggle]").forEach((btn) => {
        const unmuted = btn.querySelector('[data-audio-icon="unmuted"]');
        const muted = btn.querySelector('[data-audio-icon="muted"]');
        if (unmuted && muted) {
          unmuted.classList.toggle("hidden", audioMuted);
          muted.classList.toggle("hidden", !audioMuted);
        }
      });
    }

    function savePosition() {
      try {
        sessionStorage.setItem(TIME_KEY, String(audioEl.currentTime || 0));
      } catch (_) {}
    }

    function tryPlay() {
      if (audioMuted || isAnyVideoPlaying() || document.visibilityState === "hidden") return;
      try {
        audioEl.loop = true;
        audioEl.volume = 0.55;
        audioEl.muted = false;
        const p = audioEl.play();
        if (p && typeof p.catch === "function") p.catch(() => {});
      } catch (_) {}
    }

    function pauseForVideoOrExit() {
      savePosition();
      if (!audioEl.paused) audioEl.pause();
    }

    // Mute/unmute toggle handlers across all slides & reply page
    document.querySelectorAll("[data-audio-toggle]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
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

    // Pause background music while any Act 2 video plays; resume when paused/ended
    document.querySelectorAll("video").forEach((video) => {
      video.addEventListener("play", pauseForVideoOrExit);
      video.addEventListener("playing", pauseForVideoOrExit);
      video.addEventListener("pause", () => setTimeout(tryPlay, 0));
      video.addEventListener("ended", tryPlay);
    });

    // Unlock audio on the very first user interaction if browser blocks initial autoplay
    const unlockEvents = ["click", "touchstart", "pointerdown", "keydown"];
    const onFirstGesture = (e) => {
      if (e.target && e.target.closest && e.target.closest("[data-audio-toggle]")) return;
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
