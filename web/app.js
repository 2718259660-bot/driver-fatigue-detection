/**
 * 驾驶员疲劳检测系统 - Web Dashboard
 * 全新版本：亮色主题 + 全中文界面 + 检测稳定性优化
 */

// ===================== State =====================
const state = {
    fps: 0,
    cameraOk: false,
    uptime: 0,
    fatigueIndex: 0,      // 平滑后的疲劳指数 (0-100)
    rawFatigueIndex: 0,    // 原始疲劳指数
    ear: 0,
    rawEar: 0,
    perclos: 0,
    rawPerclos: 0,
    mar: 0,
    rawMar: 0,
    // 平滑值
    earSmooth: 0,
    perclosSmooth: 0,
    marSmooth: 0,
    fatigueSmooth: 0,

    expression: '正常',
    expressionConfidence: 0,
    expressionScores: {正常: 0, 困倦: 0, 闭眼: 0, 打哈欠: 0, 睁眼: 0},
    state: 'normal',
    isYawning: false,
    faceBox: null,
    earHistory: [],
    perclosHistory: [],
    marHistory: [],
    fatigueHistory: [],
    maxHistory: 100,
    alerts: [],
    lastUpdate: 0,
    startTime: Date.now(),

    // 检测控制
    detectionRunning: false,
    detectionSource: 'camera',
    selectedFilePath: '',

    // 内部：状态机 + 平滑
    _eyeClosedFrames: 0,
    _eyeOpenFrames: 0,
    _lastEar: 0,
    _YAWN_MAR_THRESHOLD: 0.5,
    _EYE_CLOSED_EAR: 0.2,
    _EYE_OPEN_EAR: 0.25,
    _EYES_CLOSED_MIN_FRAMES: 15,  // 增加到15帧避免闪烁
    _EYES_OPENING_MIN_FRAMES: 8,

    // EWMA 平滑因子 (越小越平滑)
    _EWMA_ALPHA: 0.15,

    // 历史记录
    sessionEars: [],
    sessionPerclos: [],
    sessionFatigue: [],
};

// ===================== DOM =====================
const $ = id => document.getElementById(id);

const dom = {
    camDot: $('cam-dot'),
    camText: $('cam-text'),
    fpsDisplay: $('fps-display'),
    uptimeDisplay: $('uptime-display'),
    videoPlaceholder: $('video-placeholder'),
    videoStream: $('video-stream'),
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
    fatigueEmoji: $('fatigue-emoji'),
    fatigueLevelText: $('fatigue-level-text'),
    fatigueDesc: $('fatigue-desc'),
    expressionEmoji: $('expression-emoji'),
    expressionName: $('expression-name'),
    expressionConfidence: $('expression-confidence'),
    alertList: $('alert-list'),
    btnStart: $('btn-start'),
    btnStop: $('btn-stop'),
    btnSourceCam: $('btn-source-cam'),
    btnSourceFile: $('btn-source-file'),
    btnBrowse: $('btn-browse'),
    fileName: $('file-name'),
    serverStatus: $('server-status'),
    // Summary
    sumDuration: $('sum-duration'),
    sumEar: $('sum-ear'),
    sumPerclos: $('sum-perclos'),
    sumFatigue: $('sum-fatigue'),
};

// ===================== Emoji / Color Config =====================
const EXPRESSION_EMOJI = {
    '正常': '\u{1F60A}',   // 清醒
    '困倦': '\u{1F634}',   // 困
    '闭眼': '\u{1F636}',   // 闭眼
    '打哈欠': '\u{1F62B}',  // 打哈欠
    '睁眼': '\u{1F644}',   // 睁眼
};

const EXPRESSION_COLORS = {
    '正常': '#28a745',
    '困倦': '#ffc107',
    '闭眼': '#dc3545',
    '打哈欠': '#fd7e14',
    '睁眼': '#4d8bf0',
};

const EXPRESSION_ORDER = ['正常', '困倦', '闭眼', '打哈欠', '睁眼'];

// 疲劳状态等级 (0-100)
const FATIGUE_LEVELS = [
    {max: 10,  text: '清醒',       emoji: '\u{1F60A}', color: '#28a745', desc: '驾驶员状态正常'},
    {max: 30,  text: '轻度疲劳',   emoji: '\u{1F634}', color: '#ffc107', desc: '略有困意，建议休息'},
    {max: 60,  text: '中度疲劳',   emoji: '\u{1F62B}', color: '#fd7e14', desc: '疲劳加重，请尽快休息'},
    {max: 100, text: '重度疲劳',   emoji: '\u{1F635}', color: '#dc3545', desc: '危险！请立即停车休息'},
];

// ===================== Charts =====================
let chartEAR = null;
let chartPERCLOS = null;
let chartMAR = null;
let chartFatigue = null;

// ===================== Init =====================
function init() {
    console.log('[Dashboard] 驾驶员疲劳检测系统初始化...');
    initCharts();
    initGauge();
    checkServerStatus();
    setInterval(checkServerStatus, 5000);
    setInterval(pollData, 100);
    setInterval(updateUptime, 1000);
    // 初始状态
    updateControlButtons(false);
    console.log('[Dashboard] 初始化完成');
}

// ===================== Server Status =====================
async function checkServerStatus() {
    try {
        const res = await fetch('/api/status');
        if (res.ok) {
            const data = await res.json();
            dom.serverStatus.textContent = '服务器: 在线';
            dom.serverStatus.style.color = '#28a745';
            // 更新检测状态
            state.detectionRunning = data.detection_running;
            state.detectionSource = data.detection_source || 'camera';
            updateControlButtons(state.detectionRunning);
            updateSourceButtons(state.detectionSource);
        }
    } catch (e) {
        dom.serverStatus.textContent = '服务器: 连接中...';
        dom.serverStatus.style.color = '#ffc107';
    }
}

// ===================== Detection Control =====================
function setSource(source) {
    state.detectionSource = source;
    updateSourceButtons(source);
    if (source === 'file') {
        $('btn-browse').style.display = 'inline-block';
    } else {
        $('btn-browse').style.display = 'none';
        dom.fileName.textContent = '';
        state.selectedFilePath = '';
    }
}

async function handleFileSelect(input) {
    const file = input.files[0];
    if (!file) return;
    dom.fileName.textContent = file.name;
    // 上传文件
    const formData = new FormData();
    formData.append('video', file);
    try {
        const res = await fetch('/api/upload-video', {method: 'POST', body: formData});
        const data = await res.json();
        if (data.ok) {
            state.selectedFilePath = data.file_path;
            console.log('[Dashboard] 视频已上传:', data.file_path);
        }
    } catch (e) {
        console.error('[Dashboard] 上传失败:', e);
    }
}

async function startDetection() {
    const source = state.detectionSource;
    const filePath = source === 'file' ? state.selectedFilePath : '';
    try {
        const res = await fetch('/api/detection/start', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({source, file_path: filePath}),
        });
        const data = await res.json();
        if (data.ok) {
            state.detectionRunning = true;
            state.startTime = Date.now();
            state.sessionEars = [];
            state.sessionPerclos = [];
            state.sessionFatigue = [];
            updateControlButtons(true);
            hidePlaceholder();
            console.log('[Dashboard] 检测已开始:', source);
        }
    } catch (e) {
        console.error('[Dashboard] 启动检测失败:', e);
    }
}

async function stopDetection() {
    try {
        await fetch('/api/detection/stop', {method: 'POST'});
        state.detectionRunning = false;
        updateControlButtons(false);
        console.log('[Dashboard] 检测已停止');
    } catch (e) {
        console.error('[Dashboard] 停止检测失败:', e);
    }
}

function updateControlButtons(running) {
    dom.btnStart.disabled = running;
    dom.btnStop.disabled = !running;
}

function updateSourceButtons(source) {
    dom.btnSourceCam.classList.toggle('active', source === 'camera');
    dom.btnSourceFile.classList.toggle('active', source === 'file');
}

function hidePlaceholder() {
    dom.videoPlaceholder.classList.add('hidden');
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
        // silently ignore
    }
}

function updateState(data) {
    // Camera status
    dom.camDot.className = 'dot ok';
    dom.camText.textContent = '摄像头正常';

    if (!state.cameraOk) {
        state.cameraOk = true;
        hidePlaceholder();
    }

    // FPS
    if (data.fps > 0) {
        state.fps = data.fps;
        dom.fpsDisplay.textContent = data.fps.toFixed(1);
    }

    // Raw values (0-1 scale from backend)
    state.rawFatigueIndex = data.fatigue_index || 0;
    state.rawEar = data.ear || 0;
    state.rawPerclos = data.perclos || 0;
    state.rawMar = data.mar || 0;

    // EWMA smoothing for stability
    const a = state._EWMA_ALPHA;
    state.earSmooth = state.earSmooth === 0 ? state.rawEar : state.earSmooth * (1-a) + state.rawEar * a;
    state.perclosSmooth = state.perclosSmooth === 0 ? state.rawPerclos : state.perclosSmooth * (1-a) + state.rawPerclos * a;
    state.marSmooth = state.marSmooth === 0 ? state.rawMar : state.marSmooth * (1-a) + state.rawMar * a;
    state.fatigueSmooth = state.fatigueSmooth === 0 ? state.rawFatigueIndex : state.fatigueSmooth * (1-a) + state.rawFatigueIndex * a;

    // Scale to 0-100
    state.ear = state.earSmooth;
    state.perclos = state.perclosSmooth;
    state.mar = state.marSmooth;
    state.fatigueIndex = state.fatigueSmooth * 100;

    state.state = data.state || 'normal';
    state.isYawning = data.is_yawning || false;
    state.faceBox = data.face_box;
    state.lastUpdate = Date.now();

    // Derive fatigue expression state (using smoothed values)
    deriveExpressionState();

    // History
    state.earHistory.push(state.ear);
    if (state.earHistory.length > state.maxHistory) state.earHistory.shift();
    state.perclosHistory.push(state.perclos);
    if (state.perclosHistory.length > state.maxHistory) state.perclosHistory.shift();
    state.marHistory.push(state.mar);
    if (state.marHistory.length > state.maxHistory) state.marHistory.shift();
    state.fatigueHistory.push(state.fatigueIndex);
    if (state.fatigueHistory.length > state.maxHistory) state.fatigueHistory.shift();

    // Session stats
    if (state.detectionRunning) {
        state.sessionEars.push(state.ear);
        state.sessionPerclos.push(state.perclos);
        state.sessionFatigue.push(state.fatigueIndex);
    }

    // Update UI
    updateStats();
    updateFatigueState();
    updateFatigueStatusBox();
    updateExpression();
    updateAlertHistory();
    updateEarChart();
    updateSessionSummary();
    updateGauge();
    updateCharts();
}

// ===================== Fatigue Expression Derivation =====================
function deriveExpressionState() {
    const ear = state.ear;
    const mar = state.mar;
    const perclos = state.perclos;
    const cfg = state;

    // 打哈欠：MAR 高于阈值
    if (mar >= cfg._YAWN_MAR_THRESHOLD) {
        _setExpression('打哈欠', _marToConfidence(mar, cfg._YAWN_MAR_THRESHOLD));
        _resetEyeCounters();
        return;
    }

    // 闭眼：EAR 低于阈值持续 N 帧
    if (ear < cfg._EYE_CLOSED_EAR) {
        cfg._eyeClosedFrames++;
        cfg._eyeOpenFrames = 0;
        if (cfg._eyeClosedFrames >= cfg._EYES_CLOSED_MIN_FRAMES) {
            _setExpression('闭眼', _eyesClosedConfidence(ear, perclos, cfg._eyeClosedFrames));
            return;
        }
    }

    // 睁眼：从闭眼恢复中
    if (ear >= cfg._EYE_CLOSED_EAR && ear < cfg._EYE_OPEN_EAR) {
        cfg._eyeOpenFrames++;
        cfg._eyeClosedFrames = 0;
        if (cfg._eyeOpenFrames >= cfg._EYES_OPENING_MIN_FRAMES) {
            _setExpression('睁眼', _eyesOpeningConfidence(ear, perclos, cfg._eyeOpenFrames));
            return;
        }
    }

    // 完全睁开
    if (ear >= cfg._EYE_OPEN_EAR) {
        cfg._eyeOpenFrames++;
        cfg._eyeClosedFrames = Math.max(0, cfg._eyeClosedFrames - 1);
        if (cfg._lastEar < cfg._EYE_OPEN_EAR && cfg._lastEar < ear) {
            _setExpression('睁眼', 0.7);
            cfg._lastEar = ear;
            return;
        }
    }

    // 困倦：EAR 边界 + PERCLOS 高
    if (ear >= cfg._EYE_CLOSED_EAR && ear < cfg._EYE_OPEN_EAR) {
        const score = _sleepyConfidence(ear, perclos, state.state);
        if (score > 0.4) {
            _setExpression('困倦', score);
            cfg._lastEar = ear;
            return;
        }
    }

    // 正常
    _setExpression('正常', _normalConfidence(ear, perclos, state.state));
    cfg._lastEar = ear;
}

function _setExpression(expr, confidence) {
    state.expression = expr;
    state.expressionConfidence = Math.min(1, Math.max(0, confidence));
}

function _resetEyeCounters() {
    state._eyeClosedFrames = 0;
    state._eyeOpenFrames = 0;
}

function _marToConfidence(mar, threshold) {
    return Math.min(1, (mar - threshold) / 0.5 + 0.6);
}

function _eyesClosedConfidence(ear, perclos, closedFrames) {
    const frameFactor = Math.min(1, closedFrames / 20);
    const earFactor = Math.max(0, 1 - ear / 0.2);
    const perclosFactor = perclos;
    return Math.min(1, (frameFactor * 0.4 + earFactor * 0.4 + perclosFactor * 0.2));
}

function _eyesOpeningConfidence(ear, perclos, openFrames) {
    const frameFactor = Math.min(1, openFrames / 10);
    const earFactor = (ear - 0.2) / 0.05;
    return Math.min(1, (frameFactor * 0.5 + earFactor * 0.5));
}

function _sleepyConfidence(ear, perclos, backendState) {
    const earScore = 1 - (ear - 0.2) / 0.05;
    const perclosScore = perclos * 2;
    const stateScore = backendState === 'severe' ? 1 : backendState === 'mild' ? 0.6 : 0;
    return Math.min(1, earScore * 0.4 + perclosScore * 0.3 + stateScore * 0.3);
}

function _normalConfidence(ear, perclos, backendState) {
    const earScore = ear / 0.35;
    const perclosScore = 1 - perclos * 2;
    const stateScore = backendState === 'normal' ? 1 : 0;
    return Math.min(1, earScore * 0.5 + Math.max(0, perclosScore) * 0.25 + stateScore * 0.25);
}

// ===================== Update Functions =====================
function updateStats() {
    // EAR (用平滑值)
    dom.earValue.textContent = state.ear.toFixed(3);
    const earPercent = Math.min(state.ear / 0.35 * 100, 100);
    dom.earBar.style.width = earPercent + '%';
    const earColor = state.ear > 0.25 ? '#28a745' : state.ear > 0.2 ? '#ffc107' : '#dc3545';
    dom.earBar.style.background = earColor;

    // PERCLOS
    dom.perclosValue.textContent = (state.perclos * 100).toFixed(1) + '%';
    dom.perclosBar.style.width = Math.min(state.perclos * 100, 100) + '%';

    // MAR
    dom.marValue.textContent = state.mar.toFixed(3);
    dom.yawnStatus.textContent = state.isYawning ? '打哈欠中' : '正常';
    dom.yawnStatus.style.color = state.isYawning ? '#dc3545' : '';
}

function updateFatigueState() {
    const st = state.state;
    const banner = dom.stateBanner;
    banner.className = 'state-' + st;

    if (st === 'severe') {
        dom.stateIcon.textContent = '\u{1F6A8}';
        dom.stateText.textContent = '重度疲劳 - 请立即停车！';
    } else if (st === 'mild') {
        dom.stateIcon.textContent = '\u26A0';
        dom.stateText.textContent = '轻度疲劳 - 请休息';
    } else {
        dom.stateIcon.textContent = '\u2705';
        dom.stateText.textContent = '正常 - 专注驾驶';
    }
}

function updateFatigueStatusBox() {
    const fi = state.fatigueIndex;
    let level = FATIGUE_LEVELS[0];
    for (const l of FATIGUE_LEVELS) {
        if (fi <= l.max) { level = l; break; }
    }
    dom.fatigueEmoji.textContent = level.emoji;
    dom.fatigueLevelText.textContent = level.text;
    dom.fatigueLevelText.style.color = level.color;
    dom.fatigueDesc.textContent = level.desc;
}

function updateExpression() {
    const expr = state.expression;

    dom.expressionEmoji.textContent = EXPRESSION_EMOJI[expr] || '\u{1F60A}';
    dom.expressionName.textContent = expr;
    dom.expressionConfidence.textContent = (state.expressionConfidence * 100).toFixed(0) + '%';

    _computeAllScores();

    EXPRESSION_ORDER.forEach(e => {
        const fill = document.getElementById('fill-' + e);
        const score = document.getElementById('score-' + e);
        const row = document.getElementById('bar-' + e);
        if (!fill || !score || !row) return;
        const pct = (state.expressionScores[e] * 100).toFixed(0);
        fill.style.width = pct + '%';
        fill.style.background = EXPRESSION_COLORS[e];
        score.textContent = pct + '%';
        row.classList.toggle('expr-bar-active', e === expr);
    });
}

function _computeAllScores() {
    const scores = state.expressionScores;
    const active = state.expression;
    const baseConf = state.expressionConfidence;

    Object.keys(scores).forEach(k => scores[k] = 0);

    if (active === '打哈欠') {
        scores.打哈欠 = baseConf;
        scores.闭眼 = Math.max(0, baseConf - 0.3);
        scores.困倦 = Math.max(0, baseConf - 0.5);
        scores.正常 = Math.max(0, 1 - baseConf);
    } else if (active === '闭眼') {
        scores.闭眼 = baseConf;
        scores.打哈欠 = state.mar >= state._YAWN_MAR_THRESHOLD ? baseConf * 0.5 : 0;
        scores.困倦 = Math.max(0, baseConf - 0.4);
        scores.睁眼 = Math.max(0, baseConf - 0.6);
    } else if (active === '睁眼') {
        scores.睁眼 = baseConf;
        scores.闭眼 = Math.max(0, baseConf - 0.4);
        scores.困倦 = Math.max(0, baseConf - 0.3);
        scores.正常 = Math.max(0, baseConf - 0.2);
    } else if (active === '困倦') {
        scores.困倦 = baseConf;
        scores.闭眼 = Math.max(0, baseConf - 0.5);
        scores.正常 = Math.max(0, 1 - baseConf);
    } else {
        scores.正常 = Math.max(baseConf, 0.6);
        scores.困倦 = Math.max(0, 1 - baseConf - 0.2);
    }

    const total = Object.values(scores).reduce((a, b) => a + b, 0);
    if (total > 1.05) Object.keys(scores).forEach(k => scores[k] /= total);
}

function updateAlertHistory() {
    fetch('/api/alert-history')
        .then(r => r.json())
        .then(alerts => {
            if (!alerts || alerts.length === 0) {
                dom.alertList.innerHTML = '<li class="empty-state">暂无告警记录</li>';
                return;
            }
            const stateLabel = {'mild': '轻度疲劳', 'severe': '重度疲劳'};
            const recent = alerts.slice(-20).reverse();
            dom.alertList.innerHTML = recent.map(a => `
                <li class="alert-${a.state}">
                    [${a.timestamp}] ${stateLabel[a.state] || a.state} 疲劳指数=${(a.fatigue_index*100).toFixed(0)}
                </li>
            `).join('');
        })
        .catch(() => {});
}

function updateSessionSummary() {
    if (!state.detectionRunning) return;
    const elapsed = Math.floor((Date.now() - state.startTime) / 1000);
    const m = Math.floor(elapsed / 60);
    const s = elapsed % 60;
    dom.sumDuration.textContent = `${m}分${s}秒`;
    if (state.sessionEars.length > 0) {
        const avgEar = state.sessionEars.reduce((a,b)=>a+b,0)/state.sessionEars.length;
        const maxPerclos = Math.max(...state.sessionPerclos);
        const maxFatigue = Math.max(...state.sessionFatigue);
        dom.sumEar.textContent = avgEar.toFixed(3);
        dom.sumPerclos.textContent = (maxPerclos*100).toFixed(1)+'%';
        dom.sumFatigue.textContent = maxFatigue.toFixed(0);
    }
}

function updateUptime() {
    const elapsed = Math.floor((Date.now() - state.startTime) / 1000);
    const m = Math.floor(elapsed / 60);
    const s = elapsed % 60;
    dom.uptimeDisplay.textContent = `${m}分${s}秒`;
}

// ===================== Tab Management =====================
function showTab(tabId) {
    document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
    document.querySelectorAll('.tab-btn').forEach(el => el.classList.remove('active'));
    document.getElementById(tabId).classList.add('active');
    event.target.classList.add('active');
}

function showAnalysisTab(tabId) {
    document.querySelectorAll('.analysis-content').forEach(el => el.classList.remove('active'));
    document.querySelectorAll('.analysis-tab-btn').forEach(el => el.classList.remove('active'));
    document.getElementById(tabId).classList.add('active');
    event.target.classList.add('active');
}

// ===================== Charts =====================
function initCharts() {
    const opts = (label, color) => ({
        type: 'bar',
        data: {
            labels: Array(50).fill(''),
            datasets: [{
                label,
                data: Array(50).fill(null),
                backgroundColor: color + '99',
                borderColor: color,
                borderWidth: 1.5,
                fill: true,
                tension: 0.3,
                pointRadius: 0,
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: { duration: 0 },
            scales: {
                x: { display: false },
                y: { min: 0, grid: { color: '#e9ecef' }, ticks: { font: { size: 9 }, color: '#9aa0ab' } }
            },
            plugins: { legend: { display: false } }
        }
    });

    const ctxEAR = $('chart-ear') && $('chart-ear').getContext('2d');
    const ctxPERCLOS = $('chart-perclos') && $('chart-perclos').getContext('2d');
    const ctxMAR = $('chart-mar') && $('chart-mar').getContext('2d');
    const ctxFatigue = $('chart-fatigue') && $('chart-fatigue').getContext('2d');

    if (ctxEAR) chartEAR = new Chart(ctxEAR, opts('EAR', '#4d8bf0'));
    if (ctxPERCLOS) chartPERCLOS = new Chart(ctxPERCLOS, opts('PERCLOS', '#dc3545'));
    if (ctxMAR) chartMAR = new Chart(ctxMAR, opts('MAR', '#fd7e14'));
    if (ctxFatigue) chartFatigue = new Chart(ctxFatigue, opts('疲劳指数', '#dc3545'));
}

function updateCharts() {
    const pad = (arr, n = 50) => [...Array(Math.max(0, n - arr.length)).fill(null), ...arr].slice(-n);

    if (chartEAR && state.earHistory.length) {
        chartEAR.data.datasets[0].data = pad(state.earHistory.map(v => Math.min(v / 0.35, 1)));
        chartEAR.update('none');
    }
    if (chartPERCLOS && state.perclosHistory.length) {
        chartPERCLOS.data.datasets[0].data = pad(state.perclosHistory.map(v => Math.min(v * 100, 100)));
        chartPERCLOS.update('none');
    }
    if (chartMAR && state.marHistory.length) {
        chartMAR.data.datasets[0].data = pad(state.marHistory.map(v => Math.min(v * 2, 1)));
        chartMAR.update('none');
    }
    if (chartFatigue && state.fatigueHistory.length) {
        chartFatigue.data.datasets[0].data = pad(state.fatigueHistory);
        chartFatigue.update('none');
    }
}

function updateEarChart() {
    // Compatibility - also update internal chart if it exists
    if (typeof earChart !== 'undefined' && earChart) {
        const padded = [...Array(100).fill(null), ...state.earHistory];
        earChart.data.datasets[0].data = padded.slice(-100);
        earChart.update('none');
    }
}

// ===================== Gauge =====================
function initGauge() {
    const canvas = dom.fatigueGauge;
    if (!canvas) return;
    canvas.width = 180;
    canvas.height = 100;
}

function updateGauge() {
    const canvas = dom.fatigueGauge;
    if (!canvas) return;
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
    ctx.strokeStyle = '#e9ecef';
    ctx.lineCap = 'round';
    ctx.stroke();

    // Progress arc (0-100 scale)
    const progress = Math.min(state.fatigueIndex / 100, 1.0);
    const sweep = progress * Math.PI;

    let color = '#28a745';
    if (state.fatigueIndex > 60) color = '#dc3545';
    else if (state.fatigueIndex > 30) color = '#fd7e14';
    else if (state.fatigueIndex > 10) color = '#ffc107';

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
    ctx.fillText(state.fatigueIndex.toFixed(0), cx, cy - 15);

    dom.gaugeValue.style.color = color;
}

// ===================== Start =====================
document.addEventListener('DOMContentLoaded', init);
