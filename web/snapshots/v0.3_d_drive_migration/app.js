/**
 * Driver Fatigue Detection - Web Dashboard v0.2
 * ===============================================
 * Expression system: fatigue-focused states (no happy/joyful)
 * States: normal | sleepy | eyes_closed | yawning | eyes_opening
 *
 * Changelog: web/changelog/CHANGELOG.md
 * Snapshots: web/snapshots/
 */

// ===================== State =====================
const state = {
    fps: 0,
    cameraOk: false,
    uptime: 0,
    fatigueIndex: 0,
    ear: 0,
    perclos: 0,
    mar: 0,
    // Fatigue expression state
    expression: 'normal',        // current derived fatigue expression
    expressionConfidence: 0,
    expressionScores: {
        normal: 0,
        sleepy: 0,
        eyes_closed: 0,
        yawning: 0,
        eyes_opening: 0
    },
    state: 'normal',             // backend fatigue state (normal/mild/severe)
    isYawning: false,
    faceBox: null,
    earHistory: [],
    maxEarHistory: 100,
    alerts: [],
    lastUpdate: 0,
    startTime: Date.now(),

    // Internal: eye tracking for state machine
    _eyeClosedFrames: 0,         // consecutive frames with EAR < threshold
    _eyeOpenFrames: 0,           // consecutive frames with EAR >= threshold
    _lastEar: 0,                  // previous frame EAR
    _YAWN_MAR_THRESHOLD: 0.5,     // MAR above this = yawning
    _EYE_CLOSED_EAR: 0.2,        // EAR below this = eyes closed
    _EYE_OPEN_EAR: 0.25,          // EAR above this = eyes open (hysteresis)
    _EYES_CLOSED_MIN_FRAMES: 5,   // min frames before declaring eyes_closed
    _EYES_OPENING_MIN_FRAMES: 3   // min open frames before declaring eyes_opening
};

// ===================== DOM =====================
const $ = id => document.getElementById(id);

const dom = {
    camDot: $('cam-dot'),
    camText: $('cam-text'),
    fpsDisplay: $('fps-display'),
    uptimeDisplay: $('uptime-display'),
    videoPlaceholder: $('video-placeholder'),
    videoCanvas: $('video-canvas'),
    stateBanner: $('state-banner'),
    stateIcon: $('state-icon'),
    stateText: $('state-text'),
    earValue: $('ear-value'),
    earBar: $('ear-bar'),
    perclosValue: $('perclos-value'),
    perclosBar: $('perclos-bar'),
    marValue: $('mar-value'),
    yawnStatus: $('yawn-status'),
    gaugeValue: $('gauge-value'),
    fatigueGauge: $('fatigue-gauge'),
    expressionEmoji: $('expression-emoji'),
    expressionName: $('expression-name'),
    expressionConfidence: $('expression-confidence'),
    alertList: $('alert-list'),
    alertCount: $('alert-count'),
    earChart: $('ear-chart'),
    serverStatus: $('server-status')
};

// Chart.js instance
let earChart = null;

// ===================== Fatigue Expression Config =====================
// Emoji map: fatigue states only (no happy/joyful)
const EXPRESSION_EMOJI = {
    normal:       '\u{1F60A}',  // 😊  awake, eyes open
    sleepy:       '\u{1F634}',  // 😴  drowsy/sleepy
    eyes_closed:  '\u{1F636}',  // 😶  eyes closed
    yawning:      '\u{1F62B}',  // 😫  face with look of triumph (yawning)
    eyes_opening: '\u{1F644}'   // 🙄  eye roll (transitioning, waking up)
};

// Color map per state
const EXPRESSION_COLORS = {
    normal:       '#00d26a',    // green  — alert
    sleepy:       '#ffc107',    // amber   — warning
    eyes_closed:  '#ff4757',    // red     — danger
    yawning:      '#ff6b35',    // orange  — yawning
    eyes_opening: '#4d8bf0'     // blue    — recovering
};

// Display name map (Chinese + English)
const EXPRESSION_NAMES = {
    normal:       '正常 / Normal',
    sleepy:       '困 / Sleepy',
    eyes_closed:  '闭眼 / Eyes Closed',
    yawning:      '打哈欠 / Yawning',
    eyes_opening: '睁眼 / Waking Up'
};

// Bar update order
const EXPRESSION_ORDER = ['normal', 'sleepy', 'eyes_closed', 'yawning', 'eyes_opening'];

// ===================== Init =====================
function init() {
    console.log('[Dashboard v0.2] Initializing...');
    initEarChart();
    initGauge();
    checkServerStatus();
    setInterval(checkServerStatus, 5000);
    setInterval(pollData, 100);
    setInterval(updateUptime, 1000);
    console.log('[Dashboard v0.2] Initialization complete');
}

// ===================== Server Status =====================
async function checkServerStatus() {
    try {
        const res = await fetch('/api/status');
        if (res.ok) {
            dom.serverStatus.textContent = 'Server: Online';
            dom.serverStatus.style.color = '#00d26a';
        } else {
            dom.serverStatus.textContent = 'Server: Error';
        }
    } catch (e) {
        dom.serverStatus.textContent = 'Server: Connecting...';
        dom.serverStatus.style.color = '#ffc107';
    }
}

// ===================== Data Polling =====================
async function pollData() {
    try {
        const res = await fetch('/api/frame-data');
        if (!res.ok) return;

        const data = await res.json();
        if (!data || !data.timestamp) return;

        updateState(data);
    } catch (e) {
        // Silently ignore polling errors
    }
}

function updateState(data) {
    // Camera status
    dom.camDot.className = 'dot ok';
    dom.camText.textContent = 'Camera OK';

    // FPS
    if (data.fps > 0) {
        state.fps = data.fps;
        dom.fpsDisplay.textContent = data.fps.toFixed(1);
    }

    // Backend fatigue state (normal/mild/severe)
    state.fatigueIndex = data.fatigue_index || 0;
    state.ear = data.ear || 0;
    state.perclos = data.perclos || 0;
    state.mar = data.mar || 0;
    state.state = data.state || 'normal';
    state.isYawning = data.is_yawning || false;
    state.faceBox = data.face_box;
    state.lastUpdate = Date.now();

    // Derive fatigue expression state
    deriveExpressionState();

    // Update EAR history
    state.earHistory.push(state.ear);
    if (state.earHistory.length > state.maxEarHistory) {
        state.earHistory.shift();
    }

    // Update UI components
    updateStats();
    updateFatigueState();
    updateExpression();
    updateAlertHistory();
    updateEarChart();
    updateGauge();
}

// ===================== Fatigue Expression Derivation =====================
/**
 * Derive the fatigue expression state from EAR/MAR/PERCLOS.
 * State machine with hysteresis to avoid flickering.
 *
 * Priority:
 *   1. yawning     — MAR above threshold (even if eyes are open)
 *   2. eyes_closed — EAR below threshold for N consecutive frames
 *   3. eyes_opening — EAR just recovered from closed, still low
 *   4. sleepy      — EAR borderline + PERCLOS elevated
 *   5. normal       — default
 */
function deriveExpressionState() {
    const ear   = state.ear;
    const mar   = state.mar;
    const perclos = state.perclos;
    const cfg   = state;

    // --- yawning: MAR above threshold ---
    if (mar >= cfg._YAWN_MAR_THRESHOLD) {
        _setExpression('yawning', _marToConfidence(mar, cfg._YAWN_MAR_THRESHOLD));
        _resetEyeCounters();
        return;
    }

    // --- eyes closed: EAR below threshold for N+ frames ---
    if (ear < cfg._EYE_CLOSED_EAR) {
        cfg._eyeClosedFrames++;
        cfg._eyeOpenFrames = 0;

        if (cfg._eyeClosedFrames >= cfg._EYES_CLOSED_MIN_FRAMES) {
            // Confidence based on how long closed and PERCLOS
            const conf = _eyesClosedConfidence(ear, perclos, cfg._eyeClosedFrames);
            _setExpression('eyes_closed', conf);
            return;
        }
    }

    // --- eyes opening: recovering from closed ---
    if (ear >= cfg._EYE_CLOSED_EAR && ear < cfg._EYE_OPEN_EAR) {
        cfg._eyeOpenFrames++;
        cfg._eyeClosedFrames = 0;

        // Transitional state: eye is opening but not fully open yet
        if (cfg._eyeOpenFrames >= cfg._EYES_OPENING_MIN_FRAMES) {
            const conf = _eyesOpeningConfidence(ear, perclos, cfg._eyeOpenFrames);
            _setExpression('eyes_opening', conf);
            return;
        }
    }

    // --- fully open eye ---
    if (ear >= cfg._EYE_OPEN_EAR) {
        cfg._eyeOpenFrames++;
        cfg._eyeClosedFrames = Math.max(0, cfg._eyeClosedFrames - 1);

        // If we just transitioned from eyes_closed, show eyes_opening briefly
        if (cfg._lastEar < cfg._EYE_OPEN_EAR && cfg._lastEar < ear) {
            _setExpression('eyes_opening', 0.7);
            return;
        }
    }

    // --- sleepy: borderline EAR + elevated PERCLOS or fatigue state ---
    if (ear >= cfg._EYE_CLOSED_EAR && ear < cfg._EYE_OPEN_EAR) {
        const sleepyScore = _sleepyConfidence(ear, perclos, state.state);
        if (sleepyScore > 0.4) {
            _setExpression('sleepy', sleepyScore);
            return;
        }
    }

    // --- normal ---
    const normalConf = _normalConfidence(ear, perclos, state.state);
    _setExpression('normal', normalConf);
}

function _setExpression(expr, confidence) {
    state.expression = expr;
    state.expressionConfidence = Math.min(1, Math.max(0, confidence));
}

function _resetEyeCounters() {
    state._eyeClosedFrames = 0;
    state._eyeOpenFrames = 0;
}

// Confidence helper functions
function _marToConfidence(mar, threshold) {
    // MAR 0.5 → 0.6, linear → 1.0 at MAR 1.0
    return Math.min(1, (mar - threshold) / 0.5 + 0.6);
}

function _eyesClosedConfidence(ear, perclos, closedFrames) {
    // More frames closed = higher confidence
    const frameFactor = Math.min(1, closedFrames / 20);
    // Lower EAR = more closed
    const earFactor = Math.max(0, 1 - ear / 0.2);
    // PERCLOS adds weight
    const perclosFactor = perclos;
    return Math.min(1, (frameFactor * 0.4 + earFactor * 0.4 + perclosFactor * 0.2));
}

function _eyesOpeningConfidence(ear, perclos, openFrames) {
    // Longer opening = more confident it's fully open
    const frameFactor = Math.min(1, openFrames / 10);
    // Higher EAR = more open
    const earFactor = (ear - 0.2) / 0.05; // maps 0.2→0.25 range to 0→1
    return Math.min(1, (frameFactor * 0.5 + earFactor * 0.5));
}

function _sleepyConfidence(ear, perclos, backendState) {
    // Borderline EAR: 0.2–0.25
    const earScore = 1 - (ear - 0.2) / 0.05; // 0 at 0.25, 1 at 0.2
    const perclosScore = perclos * 2;         // PERCLOS 0.5 = max
    const stateScore = backendState === 'severe' ? 1 : backendState === 'mild' ? 0.6 : 0;
    return Math.min(1, earScore * 0.4 + perclosScore * 0.3 + stateScore * 0.3);
}

function _normalConfidence(ear, perclos, backendState) {
    // High EAR + low PERCLOS + normal backend state
    const earScore = ear / 0.35;              // 0.35 = fully open
    const perclosScore = 1 - perclos * 2;     // inverse
    const stateScore = backendState === 'normal' ? 1 : 0;
    return Math.min(1, earScore * 0.5 + Math.max(0, perclosScore) * 0.25 + stateScore * 0.25);
}

// ===================== Update Functions =====================
function updateStats() {
    // EAR
    dom.earValue.textContent = state.ear.toFixed(3);
    const earPercent = Math.min(state.ear / 0.35 * 100, 100);
    dom.earBar.style.width = earPercent + '%';
    const earColor = state.ear > 0.25 ? '#00d26a' : state.ear > 0.2 ? '#ffc107' : '#ff4757';
    dom.earBar.style.background = earColor;

    // PERCLOS
    dom.perclosValue.textContent = (state.perclos * 100).toFixed(1) + '%';
    dom.perclosBar.style.width = (state.perclos * 100) + '%';

    // MAR
    dom.marValue.textContent = state.mar.toFixed(3);
    dom.yawnStatus.textContent = state.isYawning ? 'YAWNING' : 'Normal';
    dom.yawnStatus.style.color = state.isYawning ? '#ff4757' : '';
}

function updateFatigueState() {
    const st = state.state;
    const banner = dom.stateBanner;
    banner.className = 'state-' + st;

    if (st === 'severe') {
        dom.stateIcon.textContent = '\u{1F6A8}';
        dom.stateText.textContent = 'Severe Fatigue - Stop Driving!';
    } else if (st === 'mild') {
        dom.stateIcon.textContent = '\u{26A0}';
        dom.stateText.textContent = 'Mild Fatigue - Take a Break';
    } else {
        dom.stateIcon.textContent = '\u2705';
        dom.stateText.textContent = 'Normal - Drive Safe';
    }
}

function updateExpression() {
    const expr = state.expression;

    // Update emoji with animation class
    dom.expressionEmoji.textContent = EXPRESSION_EMOJI[expr] || '\u{1F60A}';
    dom.expressionEmoji.className = 'expr-emoji expr-' + expr;

    // Update name
    dom.expressionName.textContent = EXPRESSION_NAMES[expr] || 'Normal';

    // Update confidence
    dom.expressionConfidence.textContent = (state.expressionConfidence * 100).toFixed(0) + '%';

    // Compute all expression scores for bar display
    _computeAllScores();

    // Update bars
    EXPRESSION_ORDER.forEach(e => {
        const fill  = document.getElementById('fill-' + e);
        const score = document.getElementById('score-' + e);
        if (!fill || !score) return;

        const pct = (state.expressionScores[e] * 100).toFixed(0);
        fill.style.width = pct + '%';
        fill.style.background = EXPRESSION_COLORS[e];
        score.textContent = pct + '%';
    });

    // Highlight active bar row
    EXPRESSION_ORDER.forEach(e => {
        const row = document.getElementById('bar-' + e);
        if (row) {
            row.classList.toggle('expr-bar-active', e === expr);
        }
    });
}

/**
 * Compute confidence scores for all fatigue states.
 * Active state gets its confidence boosted; others get residual scores.
 */
function _computeAllScores() {
    const scores = state.expressionScores;
    const active = state.expression;
    const baseConf = state.expressionConfidence;

    // Reset all
    Object.keys(scores).forEach(k => scores[k] = 0);

    if (active === 'yawning') {
        scores.yawning    = baseConf;
        scores.eyes_closed = Math.max(0, baseConf - 0.3);
        scores.sleepy     = Math.max(0, baseConf - 0.5);
        scores.normal     = Math.max(0, 1 - baseConf);
    } else if (active === 'eyes_closed') {
        scores.eyes_closed = baseConf;
        scores.yawning     = state.mar >= state._YAWN_MAR_THRESHOLD ? baseConf * 0.5 : 0;
        scores.sleepy      = Math.max(0, baseConf - 0.4);
        scores.eyes_opening = Math.max(0, baseConf - 0.6);
    } else if (active === 'eyes_opening') {
        scores.eyes_opening = baseConf;
        scores.eyes_closed  = Math.max(0, baseConf - 0.4);
        scores.sleepy       = Math.max(0, baseConf - 0.3);
        scores.normal       = Math.max(0, baseConf - 0.2);
    } else if (active === 'sleepy') {
        scores.sleepy      = baseConf;
        scores.eyes_closed = Math.max(0, baseConf - 0.5);
        scores.normal      = Math.max(0, 1 - baseConf);
    } else {
        // normal
        scores.normal      = Math.max(baseConf, 0.6);
        scores.sleepy       = Math.max(0, 1 - baseConf - 0.2);
        scores.eyes_closed  = 0;
        scores.yawning     = 0;
        scores.eyes_opening = 0;
    }

    // Normalize so they sum roughly to 1
    const total = Object.values(scores).reduce((a, b) => a + b, 0);
    if (total > 1.05) {
        Object.keys(scores).forEach(k => scores[k] /= total);
    }
}

function updateAlertHistory() {
    fetch('/api/alert-history')
        .then(r => r.json())
        .then(alerts => {
            if (!alerts || alerts.length === 0) return;
            dom.alertCount.textContent = `(${alerts.length})`;
            const recent = alerts.slice(-10).reverse();
            dom.alertList.innerHTML = recent.map(a => `
                <li class="alert-${a.state}">
                    [${a.timestamp}] ${a.state.toUpperCase()} fatigue=${a.fatigue_index.toFixed(3)}
                </li>
            `).join('');
        })
        .catch(() => {});
}

function updateUptime() {
    const elapsed = Math.floor((Date.now() - state.startTime) / 1000);
    const m = Math.floor(elapsed / 60);
    const s = elapsed % 60;
    dom.uptimeDisplay.textContent = `${m}:${s.toString().padStart(2, '0')}`;
}

// ===================== Chart =====================
function initEarChart() {
    const ctx = dom.earChart.getContext('2d');
    const w = dom.earChart.parentElement.clientWidth - 28;
    dom.earChart.width = w;
    dom.earChart.height = 100;

    earChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: Array(100).fill(''),
            datasets: [{
                label: 'EAR',
                data: Array(100).fill(null),
                borderColor: '#4d8bf0',
                backgroundColor: 'rgba(45, 108, 223, 0.1)',
                borderWidth: 1.5,
                fill: true,
                tension: 0.3,
                pointRadius: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: { duration: 0 },
            scales: {
                x: { display: false },
                y: {
                    min: 0,
                    max: 0.4,
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: { color: '#555f73', font: { size: 10 } }
                }
            },
            plugins: {
                legend: { display: false }
            }
        }
    });
}

function updateEarChart() {
    if (!earChart) return;
    const padded = [...Array(100).fill(null), ...state.earHistory];
    earChart.data.datasets[0].data = padded.slice(-100);
    earChart.update('none');
}

// ===================== Fatigue Gauge =====================
function initGauge() {
    const canvas = dom.fatigueGauge;
    canvas.width = 180;
    canvas.height = 100;
}

function updateGauge() {
    const canvas = dom.fatigueGauge;
    const ctx = canvas.getContext('2d');
    const w = canvas.width;
    const h = canvas.height;

    ctx.clearRect(0, 0, w, h);

    const cx = w / 2;
    const cy = h;
    const r = 80;
    const startA = Math.PI;
    const endA = 2 * Math.PI;

    // Background arc
    ctx.beginPath();
    ctx.arc(cx, cy, r, startA, endA);
    ctx.lineWidth = 14;
    ctx.strokeStyle = '#2a3050';
    ctx.lineCap = 'round';
    ctx.stroke();

    // Progress arc
    const progress = Math.min(state.fatigueIndex, 1.0);
    const sweep = progress * Math.PI;

    let color = '#00d26a';
    if (state.state === 'mild') color = '#ffc107';
    if (state.state === 'severe') color = '#ff4757';

    ctx.beginPath();
    ctx.arc(cx, cy, r, startA, startA + sweep);
    ctx.strokeStyle = color;
    ctx.lineWidth = 14;
    ctx.lineCap = 'round';
    ctx.stroke();

    // Value text
    ctx.fillStyle = color;
    ctx.font = 'bold 24px Consolas';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(state.fatigueIndex.toFixed(2), cx, cy - 15);

    dom.gaugeValue.style.color = color;
}

// ===================== Start =====================
document.addEventListener('DOMContentLoaded', init);
