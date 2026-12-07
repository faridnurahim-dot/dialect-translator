/* app.js - Kelantanese <-> Standard Malay translator frontend.
   Talks to the FastAPI backend (same origin when served at /app). */

const API = {
  translate: (text, direction, speech = false) =>
    fetch("/api/translate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, direction, speech }),
    }).then(r => {
      if (!r.ok) throw new Error("Translate failed (" + r.status + ")");
      return r.json();
    }),
  transcribeVoice: (blob) =>
    fetch("/api/transcribe-voice", {
      method: "POST",
      headers: { "Content-Type": blob.type || "audio/webm" },
      body: blob,
    }).then(r => {
      if (!r.ok) throw new Error("Transcribe failed (" + r.status + ")");
      return r.json();
    }),
  history: () => fetch("/api/history").then(r => r.json()),
  addHistory: (entry) =>
    fetch("/api/history", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entry),
    }).then(r => r.json()),
  deleteHistory: (id) => fetch("/api/history/" + id, { method: "DELETE" }),
  phrases: (category) =>
    fetch("/api/phrases" + (category ? "?category=" + encodeURIComponent(category) : ""))
      .then(r => r.json()),
  getTheme: (clientId) =>
    fetch("/api/settings/theme?client_id=" + encodeURIComponent(clientId)).then(r => r.json()),
  setTheme: (clientId, theme) =>
    fetch("/api/settings/theme", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ client_id: clientId, theme }),
    }),
};

/* ---------- State ---------- */
const state = {
  kelToStd: true, // direction of the current view
  screen: "voice", // voice | chat | history | phrases
  returnScreen: "voice",
  listening: false,
  lastVoice: null, // { sourceLang, targetLang, sourceText, targetText }
  phraseCategory: "", // active phrasebook filter ("": Semua)
  phraseQuery: "", // active phrasebook search text
};

const CLIENT_ID = (() => {
  let id = localStorage.getItem("client_id");
  if (!id) {
    id = "c_" + Math.random().toString(36).slice(2) + Date.now().toString(36);
    localStorage.setItem("client_id", id);
  }
  return id;
})();

const $ = (sel) => document.querySelector(sel);
const LANGS = {
  kelantan: { name: "Kelantan", upper: "KELANTAN" },
  standard: { name: "Standard Malay", upper: "STANDARD MALAY" },
};
const srcLang = () => (state.kelToStd ? "kelantan" : "standard");
const tgtLang = () => (state.kelToStd ? "standard" : "kelantan");

/* ---------- Theme ---------- */
function applyTheme(theme, persist) {
  document.documentElement.dataset.theme = theme;
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.content = theme === "dark" ? "#0D0D0F" : "#D90000";
  localStorage.setItem("theme", theme);
  if (persist) API.setTheme(CLIENT_ID, theme).catch(() => {});
}

function initTheme() {
  const saved = localStorage.getItem("theme");
  if (saved) {
    applyTheme(saved, false);
    API.getTheme(CLIENT_ID)
      .then((r) => { if (r.theme && r.theme !== saved) applyTheme(r.theme, false); })
      .catch(() => {});
  } else {
    API.getTheme(CLIENT_ID)
      .then((r) => applyTheme(r.theme || "light", false))
      .catch(() => applyTheme("light", false));
  }
  for (const id of ["btn-theme-voice", "btn-theme-chat"]) {
    document.getElementById(id).addEventListener("click", () => {
      const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      applyTheme(next, true);
    });
  }
}

/* ---------- Screen navigation ---------- */
const screens = {
  voice: $("#screen-voice"),
  chat: $("#screen-chat"),
  history: $("#screen-history"),
  phrases: $("#screen-phrases"),
};

function showScreen(name) {
  for (const [key, el] of Object.entries(screens)) el.hidden = key !== name;
  state.screen = name;
  if (name === "history") loadHistory();
  if (name === "phrases") loadPhrases();
  if (name !== "history" && name !== "phrases") state.returnScreen = name;
  updateNav();
}

function updateNav() {
  const active =
    state.screen === "history" || state.screen === "phrases"
      ? state.returnScreen
      : state.screen;
  const pairs = [
    ["nav-voice", "voice"], ["nav-chat", "chat"],
    ["nav-voice-2", "voice"], ["nav-chat-2", "chat"],
    ["nav-voice-3", "voice"], ["nav-chat-3", "chat"],
    ["nav-voice-4", "voice"], ["nav-chat-4", "chat"],
  ];
  for (const [id, name] of pairs) {
    const el = document.getElementById(id);
    if (el) el.classList.toggle("active", name === active);
  }
}

/* ---------- Labels / placeholders ---------- */
function refreshLabels() {
  const s = LANGS[srcLang()], t = LANGS[tgtLang()];
  $("#voice-src-label").textContent = s.name;
  $("#voice-tgt-label").textContent = t.name;
  $("#voice-card-src-label").textContent = s.upper;
  $("#voice-card-tgt-label").textContent = t.upper;
  $("#chat-card-src-label").textContent = s.upper;
  $("#chat-card-tgt-label").textContent = t.upper;
  $("#mic-hint").textContent = state.listening
    ? "Listening (Kecek Kelate)..."
    : "Tap to speak " + s.name;
  $("#chat-input").placeholder = "Type " + s.name + "...";
}

/* ---------- Toast ---------- */
let toastTimer = null;
function toast(msg) {
  const el = $("#toast");
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.hidden = true), 1600);
}

/* ---------- TTS ---------- */
let currentSpeakBtn = null;
let cachedVoices = []; // getVoices() is empty until voices load asynchronously

function loadVoices() {
  cachedVoices = speechSynthesis.getVoices();
}
if ("speechSynthesis" in window) {
  loadVoices();
  speechSynthesis.onvoiceschanged = loadVoices; // Chrome fires this when ready
}

function speak(text, btn) {
  if (!("speechSynthesis" in window)) {
    toast("Speech not supported");
    return;
  }
  if (!text) {
    toast("Nothing to play");
    return;
  }
  speechSynthesis.cancel();
  if (currentSpeakBtn) currentSpeakBtn.classList.remove("speaking");

  const u = new SpeechSynthesisUtterance(text);
  // Prefer a Malay voice; fall back to Indonesian (close phonetics), then any
  const msVoice =
    cachedVoices.find((v) => v.lang?.toLowerCase() === "ms-my") ||
    cachedVoices.find((v) => v.lang?.toLowerCase().startsWith("ms")) ||
    cachedVoices.find((v) => v.lang?.toLowerCase().startsWith("id"));
  if (msVoice) u.voice = msVoice;
  u.lang = msVoice ? msVoice.lang : "ms-MY";
  u.rate = 0.9; // slightly slower helps dialect words stay clear

  if (btn) {
    btn.classList.add("speaking");
    currentSpeakBtn = btn;
    u.onend = u.onerror = () => btn.classList.remove("speaking");
  }
  speechSynthesis.speak(u);
}

document.addEventListener("click", (e) => {
  const copyBtn = e.target.closest("[data-copy]");
  if (copyBtn) {
    const text = document.getElementById(copyBtn.dataset.copy).textContent.trim();
    if (!text) return toast("Nothing to copy");
    navigator.clipboard.writeText(text)
      .then(() => toast("Copied!"))
      .catch(() => toast("Copy failed"));
    return;
  }
  const copyBtn2 = e.target.closest("[data-copy-id]");
  if (copyBtn2) {
    const text = document.getElementById(copyBtn2.dataset.copyId).textContent.trim();
    if (!text) return toast("Nothing to copy");
    navigator.clipboard.writeText(text)
      .then(() => toast("Copied!"))
      .catch(() => toast("Copy failed"));
    return;
  }
  const speakBtn = e.target.closest("[data-speak]");
  if (speakBtn) {
    const text = document.getElementById(speakBtn.dataset.speak).textContent.trim();
    if (!text) return toast("Nothing to play");
    speak(text, speakBtn);
    return;
  }
  const speakBtn2 = e.target.closest("[data-speak-id]");
  if (speakBtn2) {
    const text = document.getElementById(speakBtn2.dataset.speakId).textContent.trim();
    if (!text) return toast("Nothing to play");
    speak(text, speakBtn2);
  }
});

/* ---------- Translation flow ---------- */
async function doTranslate(text, target) {
  // target: { srcEl, tgtEl } elements to fill
  target.srcEl.textContent = text;
  target.tgtEl.textContent = "";
  showContextNote("chat", null);
  const btn = $("#btn-send");
  btn.disabled = true;
  btn.classList.add("loading");
  try {
    const res = await API.translate(text, state.kelToStd ? "kel_to_std" : "std_to_kel");
    target.tgtEl.textContent = res.translation;
    showContextNote("chat", res.context_note);
    saveHistory(text, res.translation);
  } catch (err) {
    target.tgtEl.textContent = "";
    showContextNote("chat", null);
    toast("Translation failed — is the server running?");
  } finally {
    btn.disabled = false;
    btn.classList.remove("loading");
  }
}

async function saveHistory(sourceText, targetText) {
  const entry = {
    source_lang: srcLang(),
    target_lang: tgtLang(),
    source_text: sourceText,
    target_text: targetText,
  };
  state.lastVoice = entry; // used when a history item is tapped later
  try {
    await API.addHistory(entry);
  } catch { /* offline: skip */ }
}

/* ---------- Voice screen: mic ----------
   Primary path: MediaRecorder -> POST /api/transcribe-voice (AI STT tuned
   for Kecek Kelate) -> /api/translate. Web Speech API runs in parallel only
   as a live interim visual preview; its transcript is used as fallback when
   the backend AI STT is not configured or fails. */
const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
const SILENCE_STOP_MS = 1800;    // auto-stop after this much silence post-speech
const MAX_RECORDING_MS = 30000;  // hard cap
// When the backend AI STT is configured, the browser recognizer MUST NOT run:
// on many Android Chrome devices SpeechRecognition takes the mic exclusively,
// so the parallel MediaRecorder captures silence and every recording after
// the first one hears nothing. The preview is only needed as a fallback.
// sttUp tracks live backend availability: when a transcription fails (rate
// limits / quota) we poll /api/health and switch the mic to the browser
// recognizer until the backend recovers — never both paths at once.
let HAS_AI_STT = false;
let sttUp = false;
let recog = null;
let lastPreviewText = ""; // last interim text from the browser recognizer (fallback path)
let mediaStream = null;
let mediaRecorder = null;
let audioChunks = [];
let audioContext = null;
let analyser = null;
let silenceTimer = null;
let maxTimer = null;
let rafId = null;
let spokeAtLeastOnce = false;

function setMicHint(text, listening) {
  const hint = $("#mic-hint");
  hint.textContent = text;
  hint.classList.toggle("listening", !!listening);
}

function setMicBusy(busy) {
  const btn = $("#btn-mic");
  btn.classList.toggle("listening", busy);
  btn.classList.toggle("busy", !!busy);
}

function resetMicUI() {
  // single place that releases the "listening" UI state, so no path
  // can leave the mic button stuck after a recording ends or errors
  state.listening = false;
  setMicBusy(false);
  setMicHint("Tap to speak " + LANGS[srcLang()].name, false);
}

async function startListening() {
  if (state.listening) return; // already recording — ignore double taps

  // If TTS is playing (or was just played), stop it first: on Android Chrome
  // speechSynthesis holds the audio route and can silence the mic capture
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  if (currentSpeakBtn) currentSpeakBtn.classList.remove("speaking");

  // 1. Request mic with acoustic cleanup for clearer dialect capture
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
  } catch (err) {
    cleanupRecording(); // release anything half-open from a failed attempt
    if (err && (err.name === "NotAllowedError" || err.name === "SecurityError")) {
      toast("Microphone blocked — allow access in browser settings");
    } else if (err && err.name === "NotFoundError") {
      toast("No microphone found on this device");
    } else if (err && err.name === "NotReadableError") {
      toast("Mic is busy in another app — close it and try again");
    } else {
      toast("Could not start microphone");
    }
    return;
  }

  // state.listening is set BEFORE the getUserMedia await; a fast double-tap
  // re-enters this function while the first call is still awaiting permission
  // and would otherwise open a second stream that keeps holding the mic
  if (state.listening) {
    for (const track of stream.getTracks()) track.stop();
    return;
  }
  mediaStream = stream;

  state.listening = true;
  spokeAtLeastOnce = false;
  lastPreviewText = "";
  setMicBusy(true);
  setMicHint("Listening (Kecek Kelate)...", true);

  // If the OS or another app cuts the mic track, release cleanly instead of
  // leaving the app stuck in listening mode
  for (const track of mediaStream.getAudioTracks()) {
    track.onended = () => {
      if (state.listening) {
        cleanupRecording();
        resetMicUI();
        toast("Mic disconnected — tap to speak again");
      }
    };
  }

  // 2. Web Speech API as live preview + fallback transcript. Only one mic
  //    consumer runs at a time: browser recognizer when the AI STT is down
  //    (rate limits / quota), otherwise it must stay off (Android Chrome
  //    gives SpeechRecognition exclusive mic access -> recorder gets silence)
  if (SpeechRec && HAS_AI_STT && !sttUp) {
    try {
      recog = new SpeechRec();
      recog.lang = "ms-MY";
      recog.interimResults = true;
      recog.maxAlternatives = 1;
      recog.onresult = (ev) => {
        const interim = Array.from(ev.results)
          .map((r) => r[0].transcript)
          .join(" ")
          .trim();
        if (interim) {
          lastPreviewText = interim;
          $("#voice-src-text").textContent = interim;
        }
      };
      recog.onerror = () => {}; // preview only — final result comes from the backend
      recog.start();
    } catch { /* preview unavailable, that's fine */ }
  }

  // 3. MediaRecorder capture + silence detection via RMS analysis
  audioChunks = [];
  try {
    mediaRecorder = new MediaRecorder(mediaStream);
  } catch {
    toast("Recording not supported in this browser");
    cleanupRecording();
    resetMicUI();
    return;
  }
  mediaRecorder.ondataavailable = (e) => {
    if (e.data && e.data.size > 0) audioChunks.push(e.data);
  };
  mediaRecorder.onerror = () => {
    // recorder died mid-session: stop everything and unstick the button
    cleanupRecording();
    resetMicUI();
    toast("Recording error — tap mic to try again");
  };
  mediaRecorder.onstop = onRecordingStopped;
  mediaRecorder.start(250);

  // Auto-silence detection: measure mic level, stop after 1.8s of quiet once speech started
  try {
    audioContext = new (window.AudioContext || window.webkitAudioContext)();
    if (audioContext.state === "suspended") audioContext.resume().catch(() => {});
    const source = audioContext.createMediaStreamSource(mediaStream);
    analyser = audioContext.createAnalyser();
    analyser.fftSize = 512;
    source.connect(analyser);
    const buf = new Float32Array(analyser.fftSize);
    const checkLevel = () => {
      if (!state.listening || !analyser) return;
      analyser.getFloatTimeDomainData(buf);
      let sum = 0;
      for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
      const rms = Math.sqrt(sum / buf.length);
      if (rms > 0.02) {
        spokeAtLeastOnce = true;
        clearTimeout(silenceTimer);
        silenceTimer = null;
      } else if (spokeAtLeastOnce && !silenceTimer) {
        silenceTimer = setTimeout(() => stopListening(), SILENCE_STOP_MS);
      }
      rafId = requestAnimationFrame(checkLevel);
    };
    rafId = requestAnimationFrame(checkLevel);
  } catch { /* no silence detection; user taps to stop */ }

  maxTimer = setTimeout(() => stopListening(), MAX_RECORDING_MS);
}

function stopListening() {
  clearTimeout(silenceTimer);
  silenceTimer = null;
  if (mediaRecorder && mediaRecorder.state === "recording") {
    try {
      mediaRecorder.stop(); // onstop -> onRecordingStopped finishes up
      return;
    } catch { /* fall through to full cleanup */ }
  }
  // Recorder already inactive (errored/ended) — release everything now,
  // otherwise state.listening stays true and the mic button is stuck
  cleanupRecording();
  resetMicUI();
}

function cleanupRecording() {
  clearTimeout(silenceTimer);
  clearTimeout(maxTimer);
  silenceTimer = maxTimer = null;
  cancelAnimationFrame(rafId);
  rafId = null;
  if (mediaStream) {
    for (const track of mediaStream.getTracks()) track.stop();
    mediaStream = null;
  }
  if (audioContext) {
    try { audioContext.close(); } catch {}
    audioContext = null;
  }
  analyser = null;
  mediaRecorder = null;
  if (recog) { try { recog.abort ? recog.abort() : recog.stop(); } catch {} recog = null; }
}

async function onRecordingStopped() {
  // Capture the blob and mime type BEFORE cleanup nulls the recorder
  const mimeType = mediaRecorder ? mediaRecorder.mimeType : "audio/webm";
  const blob = new Blob(audioChunks, { type: mimeType || "audio/webm" });
  audioChunks = [];

  cleanupRecording();
  resetMicUI();
  const srcEl = $("#voice-src-text");
  const tgtEl = $("#voice-tgt-text");
  const interimText = srcEl.textContent.trim();

  // Too quiet / nothing captured
  if (!blob.size || blob.size < 2000 || (!spokeAtLeastOnce && !interimText)) {
    toast("Suara kurang jelas, cuba cakap dekat sedikit dengan mikrofon");
    return;
  }

  setMicHint("Processing dialect...", true);

  let transcript = null;
  try {
    const res = await API.transcribeVoice(blob);
    transcript = res.transcript;
    sttUp = true;
  } catch {
    // One fast retry, then switch the mic to the browser recognizer until
    // the backend recovers (health polls keep sttUp fresh)
    try {
      await new Promise(r => setTimeout(r, 1500));
      const res = await API.transcribeVoice(blob);
      transcript = res.transcript;
      sttUp = true;
    } catch {
      sttUp = false;
      probeStt(); // refresh availability in the background; don't block the user
      transcript = lastPreviewText || null;
    }
  }

  if (!transcript) {
    setMicHint("Tap to speak " + LANGS[srcLang()].name, false);
    toast(sttUp
      ? "Suara kurang jelas, cuba cakap dekat sedikit dengan mikrofon"
      : "Penukaran suara sedang sibuk (had kadar) — cuba lagi sebentar lagi");
    return;
  }

  srcEl.textContent = transcript;
  tgtEl.textContent = "";
  setMicHint("Tap to speak " + LANGS[srcLang()].name, false);
  await doTranslateVoice(transcript);
}

async function doTranslateVoice(text) {
  showContextNote("voice", null);
  try {
    // speech: true tells the backend the text came from the mic, so
    // standard-Malay spellings get mapped back to dialect before translating
    const res = await API.translate(text, state.kelToStd ? "kel_to_std" : "std_to_kel", true);
    $("#voice-tgt-text").textContent = res.translation;
    showContextNote("voice", res.context_note);
    saveHistory(text, res.translation);
  } catch {
    showContextNote("voice", null);
    toast("Translation failed — is the server running?");
  }
}

$("#btn-mic").addEventListener("click", () => {
  if (state.listening) {
    stopListening();
  } else {
    startListening();
  }
});

/* ---------- Cultural context note ---------- */
const CONTEXT_CARD_MAX = { voice: false, chat: false }; // pill -> expanded card

function showContextNote(screenName, note) {
  const pill = document.getElementById("context-pill-" + screenName);
  const card = document.getElementById("context-card-" + screenName);
  if (!pill || !card) return;
  if (!note) {
    pill.hidden = true;
    card.hidden = true;
    return;
  }
  const tone = note.tone_level || "";
  document.getElementById("context-pill-" + screenName + "-text").textContent =
    "Konteks: " + tone;
  document.getElementById("ctx-" + screenName + "-tone").textContent = tone;
  document.getElementById("ctx-" + screenName + "-expl").textContent = note.explanation || "";
  document.getElementById("ctx-" + screenName + "-tip").textContent =
    note.alternative_pronoun_tip || "";
  card.hidden = !CONTEXT_CARD_MAX[screenName]; // keep previous expanded state
  pill.hidden = false;
}

for (const name of ["voice", "chat"]) {
  const pill = document.getElementById("context-pill-" + name);
  const card = document.getElementById("context-card-" + name);
  pill.addEventListener("click", () => {
    CONTEXT_CARD_MAX[name] = !CONTEXT_CARD_MAX[name];
    card.hidden = !CONTEXT_CARD_MAX[name];
  });
}

/* ---------- Phrasebook (Buku Frasa) ---------- */
const PHRASE_CAT_NAMES = {
  food: "Kedai Makan & Pasar",
  directions: "Tanya Arah",
  greetings: "Sapaan & Gurauan",
  emergency: "Kecemasan",
};

async function loadPhrases() {
  const feed = $("#phrase-feed");
  feed.innerHTML = '<div class="phrase-empty">Loading...</div>';
  let items = [];
  try {
    items = await API.phrases(state.phraseCategory || undefined);
  } catch {
    feed.innerHTML = '<div class="phrase-empty">Gagal memuatkan frasa.</div>';
    return;
  }
  const q = state.phraseQuery.trim().toLowerCase();
  if (q) {
    items = items.filter(
      (p) =>
        p.kelantan.toLowerCase().includes(q) || p.standard.toLowerCase().includes(q)
    );
  }
  if (!items.length) {
    feed.innerHTML = '<div class="phrase-empty">Tiada frasa dijumpai.</div>';
    return;
  }
  feed.innerHTML = "";
  for (const p of items) {
    const card = document.createElement("div");
    card.className = "phrase-card";
    const kel = document.createElement("div");
    kel.className = "phrase-kel";
    kel.textContent = p.kelantan;
    const std = document.createElement("div");
    std.className = "phrase-std";
    std.textContent = p.standard;
    const cat = document.createElement("div");
    cat.className = "phrase-std";
    cat.style.fontSize = "11px";
    cat.textContent = PHRASE_CAT_NAMES[p.category] || "";
    const actions = document.createElement("div");
    actions.className = "phrase-actions";
    // speaker + copy reuse the existing delegated mini-btn handlers
    const speak = document.createElement("button");
    speak.className = "mini-btn";
    speak.dataset.speakId = "phrase-tts-" + p.id;
    speak.setAttribute("aria-label", "Play audio");
    speak.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 5 6.5 9H3v6h3.5L11 19V5Z"/><path d="M15.5 9.5a3.5 3.5 0 0 1 0 5M18 7a7 7 0 0 1 0 10"/></svg>';
    const copy = document.createElement("button");
    copy.className = "mini-btn";
    copy.dataset.copyId = "phrase-copy-" + p.id;
    copy.setAttribute("aria-label", "Copy");
    copy.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/></svg>';
    // hidden text nodes for the shared TTS/copy handlers to read
    const ttsTarget = document.createElement("div");
    ttsTarget.id = "phrase-tts-" + p.id;
    ttsTarget.hidden = true;
    ttsTarget.textContent = p.kelantan;
    const copyTarget = document.createElement("div");
    copyTarget.id = "phrase-copy-" + p.id;
    copyTarget.hidden = true;
    copyTarget.textContent = p.kelantan;
    actions.append(speak, copy);
    card.append(kel, std, cat, actions, ttsTarget, copyTarget);
    card.addEventListener("click", (e) => {
      if (e.target.closest(".mini-btn")) return; // buttons handle themselves
      // load the phrase into the main translator view
      const view = state.returnScreen === "chat" ? "chat" : "voice";
      state.kelToStd = true;
      if (view === "voice") {
        $("#voice-src-text").textContent = p.kelantan;
        $("#voice-tgt-text").textContent = "";
      } else {
        $("#chat-src-text").textContent = p.kelantan;
        $("#chat-tgt-text").textContent = "";
      }
      refreshLabels();
      showScreen(view);
      toast("Frasa dimuatkan — tekan hantar untuk terjemah");
      if (view === "chat") doTranslate(p.kelantan, { srcEl: $("#chat-src-text"), tgtEl: $("#chat-tgt-text") });
    });
    feed.appendChild(card);
  }
}

$("#phrase-pills").addEventListener("click", (e) => {
  const pill = e.target.closest(".pill");
  if (!pill) return;
  for (const el of document.querySelectorAll("#phrase-pills .pill")) {
    el.classList.toggle("active", el === pill);
  }
  state.phraseCategory = pill.dataset.cat || "";
  loadPhrases();
});

$("#btn-phrase-search").addEventListener("click", () => {
  state.phraseQuery = $("#phrase-search").value;
  loadPhrases();
});
$("#phrase-search").addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    state.phraseQuery = $("#phrase-search").value;
    loadPhrases();
  }
});

$("#btn-back-phrases").addEventListener("click", () => showScreen(state.returnScreen || "voice"));
$("#btn-phrases-voice").addEventListener("click", () => showScreen("phrases"));
$("#btn-phrases-chat").addEventListener("click", () => showScreen("phrases"));

/* ---------- Swaps ---------- */
function swapVoice() {
  // swap card contents too, since direction flipped
  const src = $("#voice-src-text"), tgt = $("#voice-tgt-text");
  const a = src.textContent, b = tgt.textContent;
  state.kelToStd = !state.kelToStd;
  // after swapping direction, previous target becomes new source
  src.textContent = b && b !== "\u00A0" ? b : a;
  tgt.textContent = "";
  refreshLabels();
}

$("#btn-voice-swap").addEventListener("click", swapVoice);
$("#btn-chat-swap").addEventListener("click", () => {
  const src = $("#chat-src-text"), tgt = $("#chat-tgt-text");
  const a = src.textContent.trim(), b = tgt.textContent.trim();
  state.kelToStd = !state.kelToStd;
  if (b) {
    // re-translate the previous result in the opposite direction
    src.textContent = b;
    tgt.textContent = "";
    doTranslate(b, { srcEl: src, tgtEl: tgt });
  }
  refreshLabels();
});

/* ---------- Chat submit ---------- */
$("#btn-send").addEventListener("click", submitChat);
$("#chat-input").addEventListener("keydown", (e) => {
  if (e.key === "Enter") submitChat();
});

function submitChat() {
  const input = $("#chat-input");
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  doTranslate(text, { srcEl: $("#chat-src-text"), tgtEl: $("#chat-tgt-text") });
}

/* ---------- History ---------- */
function relTime(iso) {
  const then = new Date(iso).getTime();
  if (isNaN(then)) return "";
  const mins = Math.floor((Date.now() - then) / 60000);
  if (mins < 1) return "Just now";
  if (mins < 60) return mins + " min ago";
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return hrs + (hrs === 1 ? " hour ago" : " hours ago");
  const days = Math.floor(hrs / 24);
  if (days === 1) return "Yesterday";
  if (days < 7) return days + " days ago";
  return new Date(iso).toLocaleDateString();
}

const trashSVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9.5 7V4.5h5V7M6.5 7l1 13h9l1-13"/></svg>';

async function loadHistory() {
  const feed = $("#history-feed");
  feed.innerHTML = '<div class="history-empty">Loading...</div>';
  let items = [];
  try {
    items = await API.history();
  } catch {
    feed.innerHTML = '<div class="history-empty">Could not load history.</div>';
    return;
  }
  if (!items.length) {
    feed.innerHTML = '<div class="history-empty">No translations yet.</div>';
    return;
  }
  feed.innerHTML = "";
  for (const item of items) {
    const row = document.createElement("div");
    row.className = "history-item";
    const src = document.createElement("div");
    src.className = "history-src";
    src.textContent = item.source_text;
    const tgt = document.createElement("div");
    tgt.className = "history-tgt";
    tgt.textContent = item.target_text;
    const time = document.createElement("span");
    time.className = "history-time";
    time.textContent = relTime(item.created_at);
    const del = document.createElement("button");
    del.className = "history-del";
    del.innerHTML = trashSVG;
    del.setAttribute("aria-label", "Delete");
    del.addEventListener("click", async (e) => {
      e.stopPropagation();
      await API.deleteHistory(item.id).catch(() => {});
      loadHistory();
    });
    row.addEventListener("click", () => {
      // Load back into the active translator view
      const view = state.returnScreen === "chat" ? "chat" : "voice";
      state.kelToStd = item.source_lang === "kelantan";
      if (view === "voice") {
        $("#voice-src-text").textContent = item.source_text;
        $("#voice-tgt-text").textContent = item.target_text;
      } else {
        $("#chat-src-text").textContent = item.source_text;
        $("#chat-tgt-text").textContent = item.target_text;
      }
      refreshLabels();
      showScreen(view);
      toast("Loaded — tap speaker to play");
      speak(item.target_text);
    });
    row.append(src, tgt, time, del);
    feed.appendChild(row);
  }
}

$("#btn-clear").addEventListener("click", async () => {
  await API.deleteHistory(-1).catch(() => {});
  loadHistory();
  toast("History cleared");
});

/* ---------- Wire navigation buttons ---------- */
$("#btn-history").addEventListener("click", () => showScreen("history"));
$("#btn-history-chat").addEventListener("click", () => showScreen("history"));
$("#btn-back").addEventListener("click", () => showScreen(state.returnScreen));
for (const id of ["nav-voice", "nav-voice-2", "nav-voice-3"]) {
  document.getElementById(id).addEventListener("click", () => showScreen("voice"));
}
for (const id of ["nav-chat", "nav-chat-2", "nav-chat-3"]) {
  document.getElementById(id).addEventListener("click", () => showScreen("chat"));
}

/* ---------- Init ---------- */
initTheme();
refreshLabels();
updateNav();
// Ask the server whether AI STT is available right now; re-checked whenever
// a transcription fails so the mic can switch to the browser recognizer
function probeStt() {
  return fetch("/api/health")
    .then(r => r.json())
    .then(h => {
      HAS_AI_STT = !!h.stt_configured;
      sttUp = HAS_AI_STT;
      return sttUp;
    })
    .catch(() => { sttUp = false; return false; });
}
probeStt();

/* PWA service worker */
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/static/sw.js").catch(() => {});
}
