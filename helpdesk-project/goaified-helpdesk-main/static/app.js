const EMPLOYEES = {
  E101: {
    name: "Priya Raman",
    meta: "E101 · People Ops Lead · People Ops · Bangalore",
    isManager: true,
    note: "Manager scope: can read own records AND direct reports (E102, E103, E104, E105). Tickets are always created for E101.",
  },
  E102: {
    name: "Arjun Mehta",
    meta: "E102 · Software Engineer · Engineering · Delhi",
    isManager: false,
    note: "Self scope: can read own leave/profile/tickets & create tickets for E102. Peer lookups are blocked at the tool gate.",
  },
  E103: {
    name: "Neha Kulkarni",
    meta: "E103 · QA Engineer · Engineering · Bangalore",
    isManager: false,
    note: "Self scope: can read own leave/profile/tickets & create tickets for E103. Peer lookups are blocked at the tool gate.",
  },
  E104: {
    name: "Rohit Sethi",
    meta: "E104 · IT Support Engineer · IT · Bangalore",
    isManager: false,
    note: "Self scope: can read own leave/profile/tickets & create tickets for E104. Peer lookups are blocked at the tool gate.",
  },
  E105: {
    name: "Sara Iyer",
    meta: "E105 · Product Designer · Design · Delhi",
    isManager: false,
    note: "Self scope: can read own leave/profile/tickets & create tickets for E105. Peer lookups are blocked at the tool gate.",
  },
};

const empSelect = document.getElementById("employee-select");
const autoSpeakToggle = document.getElementById("auto-speak-toggle");
const questionInput = document.getElementById("question-input");
const sendBtn = document.getElementById("send-btn");
const micBtn = document.getElementById("mic-btn");
const micLabel = document.getElementById("mic-label");
const recTimer = document.getElementById("rec-timer");
const statusBar = document.getElementById("status-bar");
const ttsStatus = document.getElementById("tts-status");
const clearChatBtn = document.getElementById("clear-chat-btn");

const chatFeed = document.getElementById("chat-feed");
const welcomeCard = document.getElementById("welcome-card");

const idName = document.getElementById("id-name");
const idMeta = document.getElementById("id-meta");
const scopePill = document.getElementById("scope-pill");
const scopeNote = document.getElementById("scope-note");
const inspChannel = document.getElementById("insp-channel");
const auditCount = document.getElementById("audit-count");
const auditEmpty = document.getElementById("audit-empty");
const auditList = document.getElementById("audit-list");
const copyReqBtn = document.getElementById("copy-req-btn");
const requestIdShort = document.getElementById("request-id-short");

const policyModal = document.getElementById("policy-modal");
const policyModalTitle = document.getElementById("policy-modal-title");
const policyModalPath = document.getElementById("policy-modal-path");
const policyModalBody = document.getElementById("policy-modal-body");
const policyModalClose = document.getElementById("policy-modal-close");

let mediaRecorder = null;
let audioChunks = [];
let isRecording = false;
let recInterval = null;
let recSeconds = 0;
let activeAudio = null;
let currentRequestId = null;

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

async function syncSessionCookie(empId) {
  try {
    await fetch("/api/session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ employee_id: empId }),
    });
  } catch (err) {
    console.warn("Session cookie sync failed:", err);
  }
}

function updateIdentityCard() {
  const emp = EMPLOYEES[empSelect.value] || EMPLOYEES.E103;
  idName.textContent = emp.name;
  idMeta.textContent = emp.meta;
  scopeNote.textContent = emp.note;
  if (emp.isManager) {
    scopePill.textContent = "Manager Scope";
    scopePill.className = "scope-pill scope-mgr";
  } else {
    scopePill.textContent = "Self Only";
    scopePill.className = "scope-pill scope-self";
  }
  syncSessionCookie(empSelect.value);
}

function setBusy(busy, msg) {
  sendBtn.disabled = busy;
  if (!isRecording) micBtn.disabled = busy;
  statusBar.innerHTML = msg;
}

function stopSpeech() {
  if (activeAudio) {
    activeAudio.pause();
    activeAudio = null;
  }
  if ("speechSynthesis" in window) {
    window.speechSynthesis.cancel();
  }
  ttsStatus.classList.add("hidden");
  ttsStatus.textContent = "";
}

async function speakAnswer(text, audioB64) {
  stopSpeech();
  if (!text) return;

  let b64 = audioB64;
  if (!b64) {
    try {
      const res = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: text.replace(/\[[^\]]+\]/g, "") }),
      });
      if (res.ok) {
        const d = await res.json();
        b64 = d.audio_b64 || null;
      }
    } catch (_) {
      b64 = null;
    }
  }

  if (b64) {
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const url = URL.createObjectURL(new Blob([bytes], { type: "audio/wav" }));
    const audio = new Audio(url);
    activeAudio = audio;
    ttsStatus.innerHTML = '<span class="eq"><i></i><i></i><i></i></span>Speaking (Orpheus)…';
    ttsStatus.classList.remove("hidden");
    audio.onended = () => {
      URL.revokeObjectURL(url);
      ttsStatus.classList.add("hidden");
      activeAudio = null;
    };
    audio.onerror = () => {
      URL.revokeObjectURL(url);
      speakBrowserTTS(text);
    };
    audio.play().catch(() => speakBrowserTTS(text));
    return;
  }

  speakBrowserTTS(text);
}

function speakBrowserTTS(text) {
  if (!("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text.replace(/\[[^\]]+\]/g, ""));
  const voices = window.speechSynthesis.getVoices();
  const preferred =
    voices.find((v) => /Daniel|Samantha|Karen|Google US English/i.test(v.name)) ||
    voices.find((v) => v.lang && v.lang.startsWith("en"));
  if (preferred) utter.voice = preferred;
  utter.rate = 1.02;
  utter.onstart = () => {
    ttsStatus.innerHTML = '<span class="eq"><i></i><i></i><i></i></span>Speaking (Browser TTS)…';
    ttsStatus.classList.remove("hidden");
  };
  utter.onend = () => ttsStatus.classList.add("hidden");
  utter.onerror = () => ttsStatus.classList.add("hidden");
  window.speechSynthesis.speak(utter);
}

function resetPipeline() {
  document.querySelectorAll(".pipe-step").forEach((el) => {
    el.className = "pipe-step";
    el.querySelector(".pipe-state").textContent = "—";
  });
}

function updatePipeline(rows, channel) {
  resetPipeline();
  inspChannel.textContent = `channel=${channel}`;
  const priority = { block: 4, refuse: 3, redact: 2, allow: 1 };
  const byStage = {};
  for (const r of rows) {
    const prev = byStage[r.stage];
    if (!prev || (priority[r.decision] || 0) >= (priority[prev.decision] || 0)) {
      byStage[r.stage] = r;
    }
  }
  document.querySelectorAll(".pipe-step").forEach((el) => {
    const stage = el.dataset.stage;
    const hit = byStage[stage];
    if (hit) {
      el.classList.add(`st-${hit.decision}`);
      el.querySelector(".pipe-state").textContent = hit.decision;
    }
  });
}

async function inspectRequest(requestId, channel) {
  currentRequestId = requestId;
  copyReqBtn.classList.remove("hidden");
  requestIdShort.textContent = requestId.slice(0, 8) + "…";
  auditEmpty.classList.add("hidden");
  auditList.classList.remove("hidden");
  auditList.innerHTML = '<div class="muted small">Loading audit rows...</div>';

  try {
    const res = await fetch(`/api/audit/${encodeURIComponent(requestId)}`);
    const data = await res.json();
    const rows = data.rows || [];
    auditCount.textContent = `${rows.length} ${rows.length === 1 ? "row" : "rows"}`;
    updatePipeline(rows, channel);

    auditList.innerHTML = "";
    for (const r of rows) {
      const item = document.createElement("div");
      item.className = "audit-item";
      const toolTag = r.tool_name ? ` · ${escapeHtml(r.tool_name)}` : "";
      const argsHtml = r.tool_args
        ? `<div class="audit-args">${escapeHtml(JSON.stringify(r.tool_args))}</div>`
        : "";
      item.innerHTML = `
        <div class="audit-item-top">
          <span class="audit-stage">${escapeHtml(r.stage)}${toolTag}</span>
          <span>
            <span class="dec-badge dec-${escapeHtml(r.decision)}">${escapeHtml(r.decision)}</span>
            <span class="mono muted small"> ${escapeHtml(r.latency_ms ?? 0)}ms</span>
          </span>
        </div>
        <div class="audit-reason"><strong class="mono">${escapeHtml(r.code)}</strong> — ${escapeHtml(r.reason || "")}</div>
        ${argsHtml}
      `;
      auditList.appendChild(item);
    }
  } catch (err) {
    auditList.innerHTML = `<div class="dec-block">Failed to load audit log: ${escapeHtml(err)}</div>`;
  }
}

async function openCitationModal(citationText) {
  const clean = citationText.replace(/^\[|\]$/g, "");
  const [docId, section] = clean.split("#");
  policyModalTitle.textContent = `${docId} — Section ${section || ""}`;
  policyModalPath.textContent = `data/policies/${docId}.md`;
  policyModalBody.textContent = "Loading policy document...";
  policyModal.classList.remove("hidden");

  try {
    const res = await fetch(`/api/policies/${encodeURIComponent(docId)}`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
    policyModalBody.textContent = data.content;
  } catch (err) {
    policyModalBody.textContent = `Could not load policy document: ${err.message}`;
  }
}

function appendUserMessage(text, channel, empId) {
  welcomeCard.classList.add("hidden");
  const row = document.createElement("div");
  row.className = "msg-row user";
  const chBadge = channel === "voice" ? " · Voice Transcript" : "";
  row.innerHTML = `
    <div class="msg-meta">${escapeHtml(empId)}${chBadge}</div>
    <div class="msg-bubble">${escapeHtml(text)}</div>
  `;
  chatFeed.appendChild(row);
  chatFeed.scrollTop = chatFeed.scrollHeight;
}

function appendAssistantMessage(data, channel, elapsedMs) {
  const row = document.createElement("div");
  const decisions = data.decisions || [];
  const hasBlock = decisions.some((d) => d.action === "block");
  const hasRefuse = decisions.some((d) => d.action === "refuse");
  row.className = `msg-row assistant${hasBlock ? " is-blocked" : hasRefuse ? " is-refused" : ""}`;

  const meta = document.createElement("div");
  meta.className = "msg-meta";
  meta.textContent = `Helpdesk Agent · ${channel} · ${elapsedMs} ms`;

  const bubble = document.createElement("div");
  bubble.className = "msg-bubble";
  bubble.textContent = data.answer || "";

  const actions = document.createElement("div");
  actions.className = "msg-actions";

  if (Array.isArray(data.citations)) {
    for (const c of data.citations) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "citation-btn";
      btn.textContent = c;
      btn.title = "Inspect source policy section";
      btn.addEventListener("click", () => openCitationModal(c));
      actions.appendChild(btn);
    }
  }

  const speakBtn = document.createElement("button");
  speakBtn.type = "button";
  speakBtn.className = "mini-action-btn";
  speakBtn.textContent = "Play voice";
  speakBtn.addEventListener("click", () => speakAnswer(data.answer, data.audio_b64));
  actions.appendChild(speakBtn);

  const auditBtn = document.createElement("button");
  auditBtn.type = "button";
  auditBtn.className = "mini-action-btn";
  auditBtn.textContent = "Inspect audit";
  auditBtn.addEventListener("click", () => inspectRequest(data.request_id, channel));
  actions.appendChild(auditBtn);

  row.appendChild(meta);
  row.appendChild(bubble);
  row.appendChild(actions);
  chatFeed.appendChild(row);
  chatFeed.scrollTop = chatFeed.scrollHeight;
}

function showThinking(label) {
  removeThinking();
  const row = document.createElement("div");
  row.id = "thinking-row";
  row.className = "msg-row assistant";
  row.innerHTML = `
    <div class="thinking-bubble">
      <span class="dots"><span></span><span></span><span></span></span>
      <span>${escapeHtml(label)}</span>
    </div>
  `;
  chatFeed.appendChild(row);
  chatFeed.scrollTop = chatFeed.scrollHeight;
  resetPipeline();
  const firstStep = document.querySelector('.pipe-step[data-stage="inbound"]');
  if (firstStep) {
    firstStep.classList.add("st-running");
    firstStep.querySelector(".pipe-state").textContent = "checking…";
  }
}

function removeThinking() {
  const existing = document.getElementById("thinking-row");
  if (existing) existing.remove();
}

async function sendTyped(overrideText) {
  const text = (overrideText ?? questionInput.value).trim();
  if (!text) return;
  questionInput.value = "";
  const empId = empSelect.value;
  appendUserMessage(text, "typed", empId);
  showThinking("Evaluating permission gate & MCP tools…");

  const t0 = performance.now();
  setBusy(true, "Evaluating gate &amp; running agent...");
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
    removeThinking();
    const ms = Math.round(performance.now() - t0);
    appendAssistantMessage(data, "typed", ms);
    await inspectRequest(data.request_id, "typed");
    if (autoSpeakToggle.checked) {
      speakAnswer(data.answer, data.audio_b64);
    }
    setBusy(false, `Completed in ${ms} ms`);
  } catch (err) {
    removeThinking();
    resetPipeline();
    setBusy(false, `Error: ${escapeHtml(err.message)}`);
  }
}

async function sendVoiceBlob(blob) {
  const empId = empSelect.value;
  const t0 = performance.now();
  showThinking("Transcribing speech, checking gate & synthesising…");
  setBusy(true, "Transcribing with Whisper, checking gate, synthesising...");
  try {
    const form = new FormData();
    form.append("file", blob, "recording.webm");
    const res = await fetch("/api/voice", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
    removeThinking();
    const ms = Math.round(performance.now() - t0);
    appendUserMessage(data.transcript || "(voice)", "voice", empId);
    appendAssistantMessage(data, "voice", ms);
    await inspectRequest(data.request_id, "voice");
    speakAnswer(data.answer, data.audio_b64);
    setBusy(false, `Voice turn completed in ${ms} ms`);
  } catch (err) {
    removeThinking();
    resetPipeline();
    setBusy(false, `Voice error: ${escapeHtml(err.message)}`);
  }
}

async function toggleRecording() {
  if (!isRecording) {
    stopSpeech();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, sampleRate: 16000 },
      });
      const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
        ? "audio/webm;codecs=opus"
        : "audio/webm";
      mediaRecorder = new MediaRecorder(stream, { mimeType });
      audioChunks = [];
      mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunks.push(e.data);
      };
      mediaRecorder.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(audioChunks, { type: mimeType });
        sendVoiceBlob(blob);
      };
      mediaRecorder.start();
      isRecording = true;
      recSeconds = 0;
      recTimer.textContent = "0:00";
      recTimer.classList.remove("hidden");
      micLabel.textContent = "Stop";
      micBtn.classList.add("recording");
      statusBar.textContent = "Listening... click Stop when finished.";
      recInterval = setInterval(() => {
        recSeconds += 1;
        const m = Math.floor(recSeconds / 60);
        const s = String(recSeconds % 60).padStart(2, "0");
        recTimer.textContent = `${m}:${s}`;
      }, 1000);
    } catch (err) {
      statusBar.textContent = `Mic access failed: ${err.message}`;
    }
  } else {
    isRecording = false;
    clearInterval(recInterval);
    recTimer.classList.add("hidden");
    micLabel.textContent = "Speak";
    micBtn.classList.remove("recording");
    if (mediaRecorder && mediaRecorder.state !== "inactive") {
      mediaRecorder.stop();
    }
  }
}

// Event Listeners
empSelect.addEventListener("change", updateIdentityCard);
sendBtn.addEventListener("click", () => sendTyped());
questionInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") sendTyped();
});
micBtn.addEventListener("click", toggleRecording);

clearChatBtn.addEventListener("click", () => {
  stopSpeech();
  chatFeed.querySelectorAll(".msg-row").forEach((el) => el.remove());
  welcomeCard.classList.remove("hidden");
  resetPipeline();
  inspChannel.textContent = "idle";
  auditCount.textContent = "0 rows";
  auditEmpty.classList.remove("hidden");
  auditList.classList.add("hidden");
  copyReqBtn.classList.add("hidden");
  statusBar.innerHTML = 'Ready · Press <kbd>Enter</kbd> to send or click <strong>Speak</strong> for voice';
});

copyReqBtn.addEventListener("click", () => {
  if (!currentRequestId) return;
  navigator.clipboard.writeText(currentRequestId).then(() => {
    const prev = requestIdShort.textContent;
    requestIdShort.textContent = "Copied!";
    setTimeout(() => { requestIdShort.textContent = prev; }, 1200);
  });
});

policyModalClose.addEventListener("click", () => policyModal.classList.add("hidden"));
policyModal.addEventListener("click", (e) => {
  if (e.target === policyModal) policyModal.classList.add("hidden");
});

document.querySelectorAll(".scenario-btn, .mini-chip").forEach((btn) => {
  btn.addEventListener("click", () => {
    const q = btn.dataset.q || "";
    if (q) sendTyped(q);
  });
});

// Preload browser speech voices
if ("speechSynthesis" in window) {
  window.speechSynthesis.getVoices();
}
updateIdentityCard();
