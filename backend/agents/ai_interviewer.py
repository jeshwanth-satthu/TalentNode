"""
Agent 6: AI Interviewer
--------------------------
Job: When "AI Take" is selected, conduct the interview by speaking Agent 3's
questions aloud and capturing the candidate's spoken answers as text.

IMPORTANT ARCHITECTURE NOTE:
This is NOT an LLM-reasoning agent -- there is no Gemini call anywhere in this
file. It's a pipeline of speech tools:
  - TTS (Text-to-Speech): the browser's built-in SpeechSynthesis Web API
  - STT (Speech-to-Text):  the browser's built-in SpeechRecognition Web API
Both only exist in a browser's JavaScript engine, so even though this file is
organized as a Python module, the actual speech capture happens in embedded
JavaScript that Flask serves as an HTML page. Python's job here is: (1) serve
that page, (2) hand it the question list, (3) receive the finished transcript
back and hand it off for evaluation.

SCHEMA UPDATE (this file previously used its own MongoClient and a flat
"interview_sessions" collection -- that's gone now):
- Imports candidates_collection / jobs_collection from utils/db.py, the
  single shared connection, instead of creating its own MongoClient.
- Reads/writes real candidate documents (the ones jobs_routes.py and
  candidates_routes.py create), identified by their MongoDB _id, not a
  made-up "session_id".

NO LOGIN FOR THIS FILE'S ROUTES, ON PURPOSE:
The candidate visiting their interview link is not a logged-in company user
-- they have no JWT, and shouldn't need one. Instead, the candidate's unique
MongoDB _id (an unguessable ObjectId) IS the access credential, embedded in
whatever link Agent 4's email sends them. This is a deliberate, common
pattern for "public but unguessable" links (password reset links work the
same way) -- it's simpler than building a second, candidate-specific login
system for a college project, while still not being wide open (you can't
enumerate other candidates without already knowing their exact ID).

WHY /complete CALLS A SHARED FUNCTION INSTEAD OF REIMPLEMENTING AGENT 5/7:
pipeline_routes.py's complete_interview() route is JWT-protected (company-
facing). This route can't call that over HTTP, because the candidate has no
JWT to send. Rather than duplicating the entire Agent 5 -> Agent 7 chain
here a second time, this file imports run_evaluation_and_scheduling() --
the same plain function pipeline_routes.py's route calls internally -- and
calls it directly, in-process. One orchestration implementation, two entry
points (company-triggered vs candidate-triggered).

Routes:
    GET  /interview/<candidate_id>               -> renders the interview page
    GET  /api/interview/<candidate_id>/questions   -> flat question list (JSON)
    POST /api/interview/<candidate_id>/complete    -> receives qa_pairs, runs Agent 5 + 7

No new .env variables -- reuses existing MONGO_URI / MONGO_DB_NAME via db.py.
"""

import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Blueprint, jsonify, request, render_template_string
from bson import ObjectId

from utils.db import candidates_collection, jobs_collection
from routes.pipeline import run_evaluation_and_scheduling

interview_bp = Blueprint("interview", __name__)

# ---------------------------------------------------------------------------
# Question flattening -- lives here, once, regardless of how many surfaces
# eventually consume Agent 3's categorized output.
# ---------------------------------------------------------------------------

def _flatten_questions(interview_questions: dict) -> list:
    """Flattens Agent 3's {technical, behavioral, gap_focused} shape into one
    ordered list: technical -> behavioral -> gap."""
    return (
        interview_questions.get("technical_questions", [])
        + interview_questions.get("behavioral_questions", [])
        + interview_questions.get("gap_focused_questions", [])
    )


# ---------------------------------------------------------------------------
# HTML/JS interview page template. Unchanged from the original design --
# same TTS/STT flow -- only the API endpoints it talks to changed (now
# candidate_id-based instead of session_id-based).
# ---------------------------------------------------------------------------

INTERVIEW_PAGE_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI Interview · TalentNode</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<style>
  :root {
    --ink: #10151b;
    --paper: #f3f5f3;
    --surface: #ffffff;
    --rail: #0e4f4a;
    --rail-dark: #0a3a36;
    --signal: #e8a33d;
    --slate: #5b6570;
    --border-soft: #e2e5e1;
    --exceptional: #1e8f5f;
    --exceptional-bg: #e9f6ef;
    --weak: #d64545;
    --weak-bg: #fceaea;
  }

  * { box-sizing: border-box; }

  body {
    font-family: 'Inter', ui-sans-serif, system-ui, sans-serif;
    background: var(--paper);
    color: var(--ink);
    margin: 0;
    min-height: 100vh;
    -webkit-font-smoothing: antialiased;
  }

  .shell {
    max-width: 640px;
    margin: 0 auto;
    padding: 48px 20px 80px;
  }

  .brand {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    margin-bottom: 32px;
  }

  .brand-mark {
    width: 30px;
    height: 30px;
    border-radius: 7px;
    background: var(--signal);
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 700;
    color: var(--rail-dark);
    font-size: 15px;
  }

  .brand-name {
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 600;
    font-size: 19px;
    letter-spacing: -0.01em;
  }

  .card {
    background: var(--surface);
    border: 1px solid var(--border-soft);
    border-radius: 12px;
    padding: 32px;
    box-shadow: 0 1px 2px rgba(16, 21, 27, 0.04);
  }

  .card-header h1 {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 22px;
    font-weight: 600;
    margin: 0 0 6px;
  }

  .card-header p {
    color: var(--slate);
    font-size: 14px;
    margin: 0 0 24px;
    line-height: 1.5;
  }

  /* progress rail — echoes the pipeline-rail motif from the dashboard */
  .progress-rail {
    display: flex;
    align-items: center;
    gap: 4px;
    margin-bottom: 28px;
  }
  .progress-rail .seg {
    height: 4px;
    flex: 1;
    border-radius: 2px;
    background: var(--border-soft);
    transition: background-color 0.3s ease;
  }
  .progress-rail .seg.done { background: var(--rail); }
  .progress-rail .seg.current { background: var(--signal); }
  .progress-label {
    font-family: 'IBM Plex Mono', ui-monospace, monospace;
    font-size: 12px;
    color: var(--slate);
    margin-bottom: 20px;
  }

  #startBtn {
    width: 100%;
    padding: 13px 20px;
    font-family: 'Inter', sans-serif;
    font-size: 15px;
    font-weight: 600;
    color: #fff;
    background: var(--rail);
    border: none;
    border-radius: 8px;
    cursor: pointer;
    transition: background-color 0.15s ease, transform 0.1s ease;
  }
  #startBtn:hover:not(:disabled) { background: var(--rail-dark); }
  #startBtn:active:not(:disabled) { transform: scale(0.99); }
  #startBtn:disabled { opacity: 0.5; cursor: not-allowed; }

  .status-row {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 4px 0 6px;
    min-height: 20px;
  }

  .status-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--border-soft);
    flex-shrink: 0;
  }
  .status-dot.listening {
    background: var(--signal);
    animation: pulse 1.1s ease-in-out infinite;
  }
  .status-dot.speaking {
    background: var(--rail);
    animation: pulse 1.1s ease-in-out infinite;
  }
  .status-dot.done { background: var(--exceptional); }
  .status-dot.error { background: var(--weak); }

  @keyframes pulse {
    0%, 100% { opacity: 1; transform: scale(1); }
    50% { opacity: 0.4; transform: scale(1.3); }
  }

  #status {
    color: var(--slate);
    font-size: 13.5px;
    font-weight: 500;
    margin: 0;
  }

  #question {
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 600;
    font-size: 17px;
    line-height: 1.5;
    margin: 16px 0 4px;
    padding: 16px 18px;
    background: var(--paper);
    border-radius: 8px;
    border-left: 3px solid var(--rail);
  }
  #question:empty { display: none; }

  #transcript {
    margin-top: 24px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  #transcript:empty { margin-top: 0; }

  .transcript-item {
    border-top: 1px solid var(--border-soft);
    padding-top: 12px;
    font-size: 13.5px;
    line-height: 1.55;
  }
  .transcript-item .q-label {
    font-family: 'IBM Plex Mono', ui-monospace, monospace;
    font-size: 11px;
    color: var(--rail);
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    display: block;
    margin-bottom: 3px;
  }
  .transcript-item .q-text {
    color: var(--ink);
    font-weight: 500;
    margin-bottom: 4px;
  }
  .transcript-item .a-text {
    color: var(--slate);
    font-style: italic;
  }

  .volume-meter-wrap {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 2px 0 4px;
    opacity: 0;
    max-height: 0;
    overflow: hidden;
    transition: opacity 0.2s ease, max-height 0.2s ease;
  }
  .volume-meter-wrap.active {
    opacity: 1;
    max-height: 30px;
  }
  .volume-label {
    font-family: 'IBM Plex Mono', ui-monospace, monospace;
    font-size: 11px;
    color: var(--slate);
    white-space: nowrap;
    flex-shrink: 0;
  }
  .volume-track {
    flex: 1;
    height: 8px;
    border-radius: 4px;
    background: var(--border-soft);
    overflow: hidden;
    position: relative;
  }
  .volume-fill {
    height: 100%;
    width: 0%;
    border-radius: 4px;
    background: linear-gradient(90deg, var(--rail), var(--signal));
    transition: width 70ms linear;
  }

  .unsupported {
    background: var(--weak-bg);
    color: var(--weak);
    padding: 18px 20px;
    border-radius: 8px;
    font-size: 14px;
    font-weight: 500;
    line-height: 1.5;
  }

  .footnote {
    text-align: center;
    color: var(--slate);
    font-size: 12px;
    margin-top: 20px;
  }
</style>
</head>
<body>
  <div class="shell">
    <div class="brand">
      <div class="brand-mark">T</div>
      <div class="brand-name">TalentNode</div>
    </div>

    <div class="card">
      <div id="app">
        <div class="card-header">
          <h1>AI Interview</h1>
          <p>This interview is conducted entirely by voice. When you're ready, click start — each question will be read aloud, and your spoken answer is captured automatically.</p>
        </div>

        <div class="progress-rail" id="progressRail"></div>
        <p class="progress-label" id="progressLabel"></p>

        <button id="startBtn">Start Interview</button>

        <div class="status-row">
          <div class="status-dot" id="statusDot"></div>
          <p id="status"></p>
        </div>
        <div class="volume-meter-wrap" id="volumeMeterWrap">
          <span class="volume-label">Mic level</span>
          <div class="volume-track"><div class="volume-fill" id="volumeBarFill"></div></div>
        </div>
        <p id="question"></p>
        <div id="transcript"></div>
      </div>
    </div>

    <div id="fallbackBox" style="display:none; margin-top: 16px; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 14px;">
      <p style="font-size: 12px; font-weight: 600; color: #334155; margin: 0 0 8px 0;">Type or edit your answer (text fallback):</p>
      <textarea id="fallbackInput" rows="3" style="width: 100%; border: 1px solid #cbd5e1; border-radius: 8px; padding: 8px; font-family: inherit; font-size: 13px;" placeholder="Type your response here..."></textarea>
      <div style="display: flex; gap: 8px; margin-top: 8px; justify-content: flex-end;">
        <button id="submitAnswerBtn" type="button" style="background: #0f766e; color: white; border: none; border-radius: 8px; padding: 8px 14px; font-size: 12px; font-weight: 600; cursor: pointer;">Submit Answer</button>
      </div>
    </div>

    <p class="footnote">Powered by Web Speech API with text fallback if voice capture is unavailable.</p>
  </div>

<script>
const candidateId = "{{ candidate_id }}";
let questions = [];
let collected = [];
let currentIndex = 0;

const statusEl = document.getElementById("status");
const statusDotEl = document.getElementById("statusDot");
const questionEl = document.getElementById("question");
const transcriptEl = document.getElementById("transcript");
const startBtn = document.getElementById("startBtn");
const progressRailEl = document.getElementById("progressRail");
const progressLabelEl = document.getElementById("progressLabel");
const volumeMeterWrapEl = document.getElementById("volumeMeterWrap");
const volumeBarFillEl = document.getElementById("volumeBarFill");

const SpeechRecognitionCtor = window.SpeechRecognition || window.webkitSpeechRecognition;
const supported = Boolean(SpeechRecognitionCtor) && Boolean(window.speechSynthesis);
const fallbackBoxEl = document.getElementById("fallbackBox");
const fallbackInputEl = document.getElementById("fallbackInput");
const submitAnswerBtn = document.getElementById("submitAnswerBtn");

// --- Live mic volume meter -------------------------------------------------
// Purely visual: reads amplitude off a parallel getUserMedia stream via the
// Web Audio API. Runs alongside SpeechRecognition, never touches or
// interferes with the actual transcript capture.
let audioStream = null;
let audioCtx = null;
let analyser = null;
let volumeRafId = null;
let micReady = false;

async function initMic() {
  try {
    audioStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    const source = audioCtx.createMediaStreamSource(audioStream);
    analyser = audioCtx.createAnalyser();
    analyser.fftSize = 512;
    analyser.smoothingTimeConstant = 0.6;
    source.connect(analyser);
    micReady = true;
    startVolumeLoop();
  } catch (err) {
    // Meter is a nice-to-have, not required — if permission is denied or
    // unsupported, just hide it and let the interview continue normally.
    micReady = false;
    volumeMeterWrapEl.style.display = "none";
  }
}

function startVolumeLoop() {
  const dataArray = new Uint8Array(analyser.frequencyBinCount);

  function tick() {
    analyser.getByteTimeDomainData(dataArray);
    let sumSquares = 0;
    for (let i = 0; i < dataArray.length; i++) {
      const normalized = (dataArray[i] - 128) / 128;
      sumSquares += normalized * normalized;
    }
    const rms = Math.sqrt(sumSquares / dataArray.length);
    const level = Math.min(1, rms * 4.5); // amplify quiet mics for a visible bar
    volumeBarFillEl.style.width = (level * 100).toFixed(1) + "%";
    volumeRafId = requestAnimationFrame(tick);
  }
  tick();
}

function setMeterVisible(visible) {
  if (!micReady) return;
  volumeMeterWrapEl.classList.toggle("active", visible);
}

function stopMic() {
  if (volumeRafId) cancelAnimationFrame(volumeRafId);
  if (audioStream) audioStream.getTracks().forEach((t) => t.stop());
  if (audioCtx) audioCtx.close();
}

if (!supported) {
  document.getElementById("app").innerHTML =
    '<div class="unsupported">Your browser does not support the speech features ' +
    'needed for the AI interview. Please switch to Chrome or Edge, or ask your ' +
    'recruiter about a human-led interview instead.</div>';
}

function setStatus(text, mode) {
  statusEl.textContent = text;
  statusDotEl.className = "status-dot" + (mode ? " " + mode : "");
  setMeterVisible(mode === "listening");
}

function renderProgress(total) {
  progressRailEl.innerHTML = "";
  for (let i = 0; i < total; i++) {
    const seg = document.createElement("div");
    seg.className = "seg";
    seg.dataset.index = i;
    progressRailEl.appendChild(seg);
  }
}

function updateProgress(index, total) {
  const segs = progressRailEl.querySelectorAll(".seg");
  segs.forEach((seg, i) => {
    seg.classList.remove("done", "current");
    if (i < index) seg.classList.add("done");
    else if (i === index) seg.classList.add("current");
  });
  progressLabelEl.textContent = `Question ${index + 1} of ${total}`;
}

function speakText(text) {
  if (!window.speechSynthesis) return Promise.resolve();
  return new Promise((resolve) => {
    let settled = false;
    const done = () => {
      if (!settled) {
        settled = true;
        resolve();
      }
    };
    const safetyTimer = setTimeout(done, Math.max(4000, text.length * 85));
    try {
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.rate = 1.0;
      utterance.pitch = 1.0;
      utterance.onend = () => { clearTimeout(safetyTimer); done(); };
      utterance.onerror = () => { clearTimeout(safetyTimer); done(); };
      window.speechSynthesis.speak(utterance);
    } catch {
      clearTimeout(safetyTimer);
      done();
    }
  });
}

function waitForManualAnswer(initialText = "") {
  return new Promise((resolve) => {
    fallbackInputEl.value = initialText;
    fallbackBoxEl.style.display = "block";
    fallbackInputEl.focus();
    const handler = () => {
      const val = fallbackInputEl.value.trim() || "(no response provided)";
      fallbackBoxEl.style.display = "none";
      submitAnswerBtn.removeEventListener("click", handler);
      resolve(val);
    };
    submitAnswerBtn.addEventListener("click", handler);
  });
}

function listenForAnswer(silenceTimeoutMs = 10000) {
  return new Promise((resolve, reject) => {
    const recognition = new SpeechRecognitionCtor();
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = "en-US";

    let finalTranscript = "";
    let silenceTimer = null;

    const resetSilenceTimer = () => {
      if (silenceTimer) clearTimeout(silenceTimer);
      silenceTimer = setTimeout(() => recognition.stop(), silenceTimeoutMs);
    };

    recognition.onresult = (event) => {
      for (let i = event.resultIndex; i < event.results.length; i++) {
        if (event.results[i].isFinal) {
          finalTranscript += event.results[i][0].transcript + " ";
        }
      }
      resetSilenceTimer();
    };

    recognition.onerror = (event) => {
      if (silenceTimer) clearTimeout(silenceTimer);
      reject(new Error("Speech recognition error: " + event.error));
    };

    recognition.onend = () => {
      if (silenceTimer) clearTimeout(silenceTimer);
      resolve(finalTranscript.trim());
    };

    resetSilenceTimer();
    recognition.start();
  });
}

async function fetchQuestions() {
  const res = await fetch(`/api/interview/${candidateId}/questions`);
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.error || "Failed to fetch questions");
  }
  const data = await res.json();
  return data.questions;
}

async function submitTranscript(qaPairs) {
  const res = await fetch(`/api/interview/${candidateId}/complete`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ qa_pairs: qaPairs }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error || `Submission failed (${res.status})`);
  }
  return res.json();
}

async function runInterview() {
  startBtn.disabled = true;
  setStatus("Loading questions…");

  try {
    questions = await fetchQuestions();
  } catch (err) {
    setStatus("Error: " + err.message, "error");
    startBtn.disabled = false;
    return;
  }

  renderProgress(questions.length);
  await initMic();

  for (let i = 0; i < questions.length; i++) {
    const question = questions[i];
    currentIndex = i;
    updateProgress(i, questions.length);
    questionEl.textContent = question;

    let answerText = "";
    let answerType = "speech";
    try {
      setStatus("Reading question aloud…", "speaking");
      await speakText(question);

      if (SpeechRecognitionCtor) {
        setStatus("Listening for your answer…", "listening");
        answerText = await listenForAnswer();
      }
      if (!answerText) {
        setStatus("Type your answer below and click Submit Answer.", "");
        answerType = "text";
        answerText = await waitForManualAnswer();
      }
    } catch (err) {
      setStatus("Speech capture unavailable — type your answer below.", "");
      answerType = "text";
      answerText = await waitForManualAnswer();
    }

    collected.push({ question, answer_text: answerText, answer_type: answerType });

    const item = document.createElement("div");
    item.className = "transcript-item";
    const qLabel = document.createElement("span");
    qLabel.className = "q-label";
    qLabel.textContent = `Q${i + 1}`;
    const qText = document.createElement("div");
    qText.className = "q-text";
    qText.textContent = question;
    const aText = document.createElement("div");
    aText.className = "a-text";
    aText.textContent = collected[i].answer_text;
    item.appendChild(qLabel);
    item.appendChild(qText);
    item.appendChild(aText);
    transcriptEl.appendChild(item);
  }

  updateProgress(questions.length, questions.length);
  setStatus("Submitting your answers for evaluation…");
  questionEl.textContent = "";

  try {
    await submitTranscript(collected);
    setStatus("Interview complete. Thank you!", "done");
  } catch (err) {
    setStatus("Interview finished, but submission failed: " + err.message, "error");
  } finally {
    stopMic();
  }
}

startBtn.addEventListener("click", runInterview);
</script>
</body>
</html>
"""
# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@interview_bp.route("/interview/<candidate_id>", methods=["GET"])
def interview_page(candidate_id):
    """Serves the interview page. No login required -- the candidate_id
    itself (an unguessable ObjectId, from their emailed link) is the access
    credential. All speech happens in the embedded JS above."""
    try:
        candidate = candidates_collection.find_one({"_id": ObjectId(candidate_id)})
    except Exception:
        candidate = None

    if not candidate:
        return "<h3>Candidate not found or invalid interview link.</h3>", 404

    status = (candidate.get("status") or "").lower()
    if status in ["rejected", "closed"]:
        return render_template_string("""
        <!DOCTYPE html>
        <html lang="en">
        <head>
          <meta charset="UTF-8">
          <meta name="viewport" content="width=device-width, initial-scale=1.0">
          <title>Interview Inactive · TalentNode</title>
          <style>
            body { font-family: system-ui, -apple-system, sans-serif; background: #f8fafc; color: #1e293b; display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; padding: 20px; box-sizing: border-box; }
            .card { background: white; border: 1px solid #e2e8f0; border-radius: 16px; padding: 40px; max-width: 500px; text-align: center; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05); }
            h2 { color: #0f172a; margin-top: 0; font-size: 22px; }
            p { font-size: 14px; color: #64748b; line-height: 1.6; }
            .badge { display: inline-block; background: #fee2e2; color: #991b1b; padding: 4px 12px; border-radius: 9999px; font-weight: 600; font-size: 12px; margin-bottom: 16px; border: 1px solid #fecaca; }
            .notice { background: #f1f5f9; border-radius: 12px; padding: 16px; margin: 20px 0; font-size: 13px; color: #475569; text-align: left; }
          </style>
        </head>
        <body>
          <div class="card">
            <span class="badge">Application Concluded</span>
            <h2>Interview Room Unavailable</h2>
            <p>This interview session is inactive because the candidate application has been concluded. Interviews are only available for active, shortlisted candidates.</p>
            <div class="notice">
              <strong>Application Status:</strong> Concluded / Not Moving Forward<br>
              <strong>Access:</strong> Closed by Recruiting System
            </div>
            <p style="font-size: 12px; color: #94a3b8;">TalentNode Recruiting Platform</p>
          </div>
        </body>
        </html>
        """), 403

    return render_template_string(INTERVIEW_PAGE_TEMPLATE, candidate_id=candidate_id)


@interview_bp.route("/api/interview/<candidate_id>/questions", methods=["GET"])
def get_interview_questions(candidate_id):
    """Returns the flat question list for the page's JS to work through.
    Assumes Agent 3's output is already stored on this candidate document
    as 'interview_questions' (candidates_routes.py's create_candidate()
    puts it there at screening time)."""
    try:
        candidate = candidates_collection.find_one({"_id": ObjectId(candidate_id)})
    except Exception:
        return jsonify({"error": "Invalid candidate link"}), 400

    if not candidate:
        return jsonify({"error": "Candidate not found"}), 404

    cand_status = (candidate.get("status") or "").lower()
    if cand_status in ["rejected", "closed"]:
        return jsonify({"error": "Interview session is inactive. This application has been concluded."}), 403
    if cand_status in ["ai_evaluated", "evaluated", "advanced"] or candidate.get("answer_evaluations"):
        return jsonify({"error": "Interview has already been submitted and evaluated."}), 409

    status = (candidate.get("status") or "").lower()
    if status in ["rejected", "closed"]:
        return jsonify({"error": "Interview session is inactive. This application has been concluded."}), 403

    interview_questions = candidate.get("interview_questions")
    if not interview_questions:
        return jsonify({"error": "No interview questions generated for this candidate yet"}), 400

    flat_questions = _flatten_questions(interview_questions)
    return jsonify({"candidate_id": candidate_id, "questions": flat_questions}), 200


@interview_bp.route("/api/interview/<candidate_id>/complete", methods=["POST"])
def complete_interview(candidate_id):
    """
    Receives the finished transcript from the page's JS:
        { "qa_pairs": [{ "question", "answer_text", "answer_type" }, ...] }

    Looks up the candidate and their job (no JWT available here, so
    company_id comes from the candidate document itself, not from a token),
    then hands off to the SAME orchestration function pipeline_routes.py's
    JWT-protected route uses -- see module docstring for why this isn't a
    second, duplicated implementation of Agent 5/7.
    """
    body = request.get_json(silent=True) or {}
    qa_pairs = body.get("qa_pairs")

    if not qa_pairs or not isinstance(qa_pairs, list):
        return jsonify({"error": "qa_pairs must be a non-empty list"}), 400

    try:
        candidate = candidates_collection.find_one({"_id": ObjectId(candidate_id)})
    except Exception:
        return jsonify({"error": "Invalid candidate link"}), 400

    if not candidate:
        return jsonify({"error": "Candidate not found"}), 404

    cand_status = (candidate.get("status") or "").lower()
    if cand_status in ["rejected", "closed"]:
        return jsonify({"error": "Interview session is inactive. This application has been concluded."}), 403
    if cand_status in ["ai_evaluated", "evaluated", "advanced"] or candidate.get("answer_evaluations"):
        return jsonify({"error": "Interview has already been submitted and evaluated."}), 409

    job = jobs_collection.find_one({
        "_id": ObjectId(candidate["job_id"]),
        "company_id": candidate["company_id"],
    })
    if not job:
        return jsonify({"error": "Associated job not found"}), 404

    try:
        result = run_evaluation_and_scheduling(candidate, job, qa_pairs)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    return jsonify(result), 200