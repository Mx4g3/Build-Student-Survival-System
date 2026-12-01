(() => {
  const defaults = { enabled: false, volume: 0.35, ui_clicks: true, auth_sounds: true, meme_mode: false };
  const soundKey = (userId) => `404:sound:${userId || "guest"}`;
  const body = document.body;
  const userId = body.dataset.userId || "";
  let preferences = { ...defaults };
  const activeNodes = new Set();
  let context;
  let lastPlayedAt = 0;

  const normalize = (value) => {
    const clean = { ...defaults, ...(value && typeof value === "object" ? value : {}) };
    clean.enabled = clean.enabled === true;
    clean.ui_clicks = clean.ui_clicks === true;
    clean.auth_sounds = clean.auth_sounds === true;
    clean.meme_mode = clean.meme_mode === true;
    clean.volume = Number.isFinite(Number(clean.volume)) ? Math.max(0, Math.min(1, Number(clean.volume))) : defaults.volume;
    return clean;
  };
  const readPreferences = () => {
    if (userId) {
      if (body.dataset.soundPreferencesSaved === "true") {
        try { return normalize(JSON.parse(body.dataset.soundPreferences || "{}")); } catch (_) { return { ...defaults }; }
      }
      try { return normalize(JSON.parse(localStorage.getItem(soundKey("")) || "{}")); } catch (_) { return { ...defaults }; }
    }
    try { return normalize(JSON.parse(localStorage.getItem(soundKey("")) || "{}")); } catch (_) { return { ...defaults }; }
  };
  const saveLocal = () => {
    try { localStorage.setItem(soundKey(userId), JSON.stringify(preferences)); } catch (_) { /* optional convenience cache */ }
  };
  preferences = readPreferences();

  const patterns = {
    click: [{ f: 760, d: 0.035, wave: "sine", level: 0.24 }],
    "auth-click": [{ f: 610, d: 0.045, wave: "sine", level: 0.25 }],
    success: [{ f: 620, d: 0.11, t: 0 }, { f: 830, d: 0.14, t: 0.08 }],
    notification: [{ f: 660, d: 0.08, t: 0 }, { f: 780, d: 0.08, t: 0.1 }],
    warning: [{ f: 480, d: 0.09, wave: "triangle", level: 0.3 }, { f: 390, d: 0.12, t: 0.1, wave: "triangle", level: 0.22 }],
    error: [{ f: 300, d: 0.18, wave: "triangle", level: 0.28 }],
    welcome: [{ f: 220, d: 0.25, t: 0, wave: "triangle" }, { f: 330, d: 0.24, t: 0.08 }, { f: 440, d: 0.28, t: 0.16 }, { f: 660, d: 0.33, t: 0.24 }],
    achievement: [{ f: 523, d: 0.14, t: 0 }, { f: 659, d: 0.14, t: 0.09 }, { f: 784, d: 0.23, t: 0.18 }, { f: 1046, d: 0.28, t: 0.28 }],
    failure: [{ f: 430, d: 0.13, t: 0, wave: "triangle" }, { f: 340, d: 0.16, t: 0.12 }, { f: 260, d: 0.2, t: 0.27, wave: "triangle" }],
    victory: [{ f: 523, d: 0.1, t: 0 }, { f: 659, d: 0.1, t: 0.08 }, { f: 784, d: 0.1, t: 0.16 }, { f: 1046, d: 0.2, t: 0.24 }],
    delete: [{ f: 520, d: 0.1, t: 0, wave: "triangle" }, { f: 360, d: 0.13, t: 0.08 }, { f: 250, d: 0.17, t: 0.18, wave: "sine" }],
  };

  const stopActive = () => {
    for (const node of activeNodes) {
      try { node.stop(); } catch (_) { /* oscillator already ended */ }
    }
    activeNodes.clear();
  };
  const play = async (name, { preview = false, category = "ui" } = {}) => {
    if (!preferences.enabled || preferences.volume <= 0) return false;
    if (!preview && category === "ui" && !preferences.ui_clicks) return false;
    if (!preview && category === "auth" && !preferences.auth_sounds) return false;
    if (preferences.volume <= 0) return false;
    const now = performance.now();
    if (now - lastPlayedAt < 38) return false;
    lastPlayedAt = now;
    const AudioCtor = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtor) return false;
    try {
      context ||= new AudioCtor();
      if (context.state === "suspended") await context.resume();
      stopActive();
      const notes = patterns[name] || patterns.click;
      const gain = context.createGain();
      gain.gain.value = Math.min(0.14, preferences.volume * 0.14);
      gain.connect(context.destination);
      const variation = 1 + (Math.random() - 0.5) * (name === "click" ? 0.035 : 0.018);
      const start = context.currentTime + 0.006;
      for (const note of notes) {
        const oscillator = context.createOscillator();
        const envelope = context.createGain();
        const begin = start + (note.t || 0);
        const duration = note.d || 0.12;
        oscillator.type = note.wave || "sine";
        oscillator.frequency.setValueAtTime(note.f * variation, begin);
        oscillator.connect(envelope);
        envelope.connect(gain);
        const peak = (note.level || 0.22) * (preview ? 0.8 : 1);
        envelope.gain.setValueAtTime(0.0001, begin);
        envelope.gain.exponentialRampToValueAtTime(Math.max(0.0002, peak), begin + 0.012);
        envelope.gain.exponentialRampToValueAtTime(0.0001, begin + duration);
        oscillator.start(begin);
        oscillator.stop(begin + duration + 0.02);
        oscillator.onended = () => activeNodes.delete(oscillator);
        activeNodes.add(oscillator);
      }
      window.setTimeout(() => { try { gain.disconnect(); } catch (_) {} }, 900);
      return true;
    } catch (_) {
      return false;
    }
  };

  const quickToggle = document.querySelector("[data-sound-master-toggle]");
  const syncQuickToggle = () => {
    if (!quickToggle) return;
    quickToggle.setAttribute("aria-pressed", String(preferences.enabled));
    quickToggle.querySelector("[data-sound-toggle-label]").textContent = preferences.enabled ? "Sound on" : "Sound off";
    quickToggle.title = preferences.enabled ? "Turn sounds off" : "Turn sounds on";
  };
  syncQuickToggle();

  const settingsForm = document.getElementById("soundSettingsForm");
  const settingsControls = settingsForm ? [...settingsForm.querySelectorAll("[data-sound-pref]")] : [];
  const syncSettings = () => {
    settingsControls.forEach((control) => {
      const key = control.dataset.soundPref;
      if (control.type === "checkbox") control.checked = preferences[key] === true;
      else if (key === "volume") control.value = String(preferences.volume);
    });
    const output = document.getElementById("soundVolumeOutput");
    if (output) output.value = `${Math.round(preferences.volume * 100)}%`;
  };
  syncSettings();
  settingsControls.forEach((control) => control.addEventListener("input", () => {
    const key = control.dataset.soundPref;
    preferences[key] = control.type === "checkbox" ? control.checked : Number(control.value);
    preferences = normalize(preferences);
    saveLocal();
    syncQuickToggle();
    if (key === "volume") {
      const output = document.getElementById("soundVolumeOutput");
      if (output) output.value = `${Math.round(preferences.volume * 100)}%`;
    }
  }));
  settingsForm?.addEventListener("submit", (event) => {
    if (event.submitter?.name === "reset_sounds") {
      preferences = { ...defaults };
      syncSettings();
      saveLocal();
      syncQuickToggle();
    }
  });

  document.addEventListener("click", (event) => {
    const target = event.target.closest("[data-sound-preview], [data-sound-master-toggle], a[href], button:not([disabled]), input[type=checkbox], input[type=radio], select, summary, [role=button], [role=tab]");
    if (!target) return;
    if (pendingConsumedThisClick) { pendingConsumedThisClick = false; return; }
    if (target.matches("[data-sound-preview]")) {
      void play(target.dataset.soundPreview, { preview: true });
      return;
    }
    if (target.matches("[data-sound-master-toggle]")) {
      preferences.enabled = !preferences.enabled;
      saveLocal();
      syncQuickToggle();
      if (preferences.enabled) void play("click");
      return;
    }
    if (target.closest("[data-auth-mode]") && target.matches("button[type=submit]")) {
      lastAuthClick = performance.now();
      void play("auth-click", { category: "auth" });
      return;
    }
    void play("click", { category: "ui" });
  });

  let lastAuthClick = 0;
  document.addEventListener("submit", (event) => {
    const form = event.target.closest("form[data-auth-mode]");
    if (!form) return;
    if (performance.now() - lastAuthClick < 400) return;
    void play("auth-click", { category: "auth" });
  }, true);
  document.addEventListener("invalid", (event) => {
    const form = event.target.form?.closest("form[data-auth-mode]");
    if (!form) return;
    window.setTimeout(() => { void play("warning", { category: "auth" }); }, 45);
  }, true);

  const events = {
    "register-success": ["success", "achievement", "auth"],
    "register-error": ["notification", "failure", "auth"],
    "register-warning": ["warning", "warning", "auth"],
    "login-success": ["success", "welcome", "auth"],
    "login-error": ["error", "failure", "auth"],
    "login-warning": ["warning", "warning", "auth"],
    "session-expired": ["notification", "notification", "auth"],
    "task-completed": ["success", "victory", "feedback"],
    "task-deleted": ["notification", "delete", "feedback"],
  };
  const soundEvent = body.dataset.soundEvent;
  let pendingEventSound = null;
  let pendingConsumedThisClick = false;
  if (soundEvent && events[soundEvent]) {
    const [ordinary, meme, category] = events[soundEvent];
    pendingEventSound = { ordinary, meme, category };
  }
  const playPendingEvent = () => {
    if (!pendingEventSound) return false;
    const { ordinary, meme, category } = pendingEventSound;
    pendingEventSound = null;
    void play(preferences.meme_mode ? meme : ordinary, { category });
    return true;
  };
  document.addEventListener("click", (event) => {
    pendingConsumedThisClick = false;
    if (event.target.closest("[data-sound-preview]")) return;
    if (!event.target.closest("a[href], button:not([disabled]), input[type=checkbox], input[type=radio], select, summary, [role=button], [role=tab]")) return;
    pendingConsumedThisClick = playPendingEvent();
  }, true);

  window.StudentSurvivalSound = {
    play,
    getPreferences: () => ({ ...preferences }),
    setPreferences: (next) => { preferences = normalize(next); saveLocal(); syncQuickToggle(); syncSettings(); },
  };
})();
