/**
 * Driver Fatigue Detection - Web Dashboard
 * Polls /api/frame-data every 100ms and updates the UI
 */

// ===================== State =====================
const state = {
    fps: 0,
    cameraOk: false,
    modelLoaded: false,
    uptime: 0,
    fatigueIndex: 0,
    ear: 0,
    perclos: 0,
    mar: 0,
    expression: 'neutral',
    expressionConfidence: 0,
    expressionScores: {},
    state: 'normal',
    isYawning: false,
    faceBox: null,
    earHistory: [],
    maxEarHistory: 100,
    alerts: [],
    lastUpdate: 0,
    startTime: Date.now()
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

// Chart.js instances
let earChart = null;

// ===================== Expression Emojis & Colors =====================
const EXPRESSION_EMOJI = {
    angry: '\u{1F620}',
    disgust: '\u{1F922}',
    fear: '\u{1F631}',
    happy: '\u{1F60A}',
    sad: '\u{1F622}',
    surprise: '\u{1F62E}',
    neutral: '\u{1F610}'
};

const EXPRESSION_COLORS = {
    angry: '#e74c3c',
    disgust: '#9b59b6',
    fear: '#e67e22',
    happy: '#f1c40f',
    sad: '#3498db',
    surprise: '#e74c3c',
    neutral: '#95a5a6'
};

const EXPRESSION_ORDER = ['angry', 'disgust', 'fear', 'happy', 'sad', 'surprise', 'neutral'];

// ===================== Init =====================
function init() {
    console.log('[Dashboard] Initializing...');
    initEarChart();
    initGauge();
    checkServerStatus();
    setInterval(checkServerStatus, 5000);
    setInterval(pollData, 100);
    setInterval(updateUptime, 1000);
    console.log('[Dashboard] Initialization complete');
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

    // Update state
    state.fatigueIndex = data.fatigue_index || 0;
    state.ear = data.ear || 0;
    state.perclos = data.perclos || 0;
    state.mar = data.mar || 0;
    state.expression = data.expression || 'neutral';
    state.expressionConfidence = data.expression_confidence || 0;
    state.expressionScores = data.expression_scores || {};
    state.state = data.state || 'normal';
    state.isYawning = data.is_yawning || false;
    state.faceBox = data.face_box;
    state.lastUpdate = Date.now();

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

// ===================== Update Functions =====================
function updateStats() {
    // EAR
    dom.earValue.textContent = state.ear.toFixed(3);
    const earPercent = Math.min(state.ear / 0.35 * 100, 100);
    dom.earBar.style.width = earPercent + '%';
    // Color: green if open (>0.25), red if closed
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
    const { state: st } = state;
    const banner = dom.stateBanner;
    banner.className = 'state-' + st;

    if (st === 'severe') {
        dom.stateIcon.textContent = '\u{1F6A8}'; // Warning siren
        dom.stateText.textContent = 'Severe Fatigue - Stop Driving!';
    } else if (st === 'mild') {
        dom.stateIcon.textContent = '\u{26A0}'; // Warning
        dom.stateText.textContent = 'Mild Fatigue - Take a Break';
    } else {
        dom.stateIcon.textContent = '\u2705'; // Check mark
        dom.stateText.textContent = 'Normal - Drive Safe';
    }
}

function updateExpression() {
    const expr = state.expression || 'neutral';
    dom.expressionEmoji.textContent = EXPRESSION_EMOJI[expr] || '\u{1F610}';
    dom.expressionName.textContent = expr.charAt(0).toUpperCase() + expr.slice(1);
    dom.expressionConfidence.textContent = (state.expressionConfidence * 100).toFixed(1) + '%';

    // Update expression bars
    EXPRESSION_ORDER.forEach(e => {
        const row = document.getElementById('bar-' + e);
        if (!row) return;
        const score = state.expressionScores[e] || 0;
        const pct = (score * 100).toFixed(0);
        row.querySelector('.expr-bar-fill').style.width = pct + '%';
        row.querySelector('.expr-bar-fill').style.background = EXPRESSION_COLORS[e];
        row.querySelector('.expr-score').textContent = pct + '%';
    });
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
                    [${a.timestamp}] ${a.state.toUpperCase()} fatigue=${a.fatigue_index.toFixed(3)} expr=${a.expression}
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
                legend: { display: false },
                annotation: {
                    annotations: {
                        threshold: {
                            type: 'line',
                            yMin: 0.25,
                            yMax: 0.25,
                            borderColor: 'rgba(255,193,7,0.4)',
                            borderWidth: 1,
                            borderDash: [4, 4]
                        }
                    }
                }
            }
        }
    });
}

function updateEarChart() {
    if (!earChart) return;

    const labels = Array(state.earHistory.length).fill('');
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

    // Value
    ctx.fillStyle = color;
    ctx.font = 'bold 24px Consolas';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(state.fatigueIndex.toFixed(2), cx, cy - 15);

    dom.gaugeValue.style.color = color;
}

// ===================== Start =====================
document.addEventListener('DOMContentLoaded', init);