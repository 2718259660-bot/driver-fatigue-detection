/**
 * app.js - Electron 渲染进程主逻辑
 * 处理来自 Python 的 WebSocket 数据，更新 UI
 */

// ============= 全局状态 =============
const state = {
    fps: 0,
    fatigueIndex: 0,
    ear: 0,
    mar: 0,
    pitch: 0,
    state: 'normal',   // 'normal' | 'mild' | 'severe'
    faceBox: null,
    earHistory: [],    // EAR 历史数据（用于画曲线）
    alertHistory: [],
    maxAlertHistory: 20,
    pythonConnected: false,
    lastFrameTime: Date.now(),
    frameCount: 0,
    fpsUpdateInterval: 500,  // ms
    threshold: 0.40,
    muted: false
};

// ============= DOM 元素 =============
const $ = (id) => document.getElementById(id);

const dom = {
    pythonDot: $('python-dot'),
    pythonText: $('python-text'),
    fpsDisplay: $('fps-display'),
    videoCanvas: $('video-canvas'),
    videoPlaceholder: $('video-placeholder'),
    overlayEar: $('overlay-ear'),
    overlayMar: $('overlay-mar'),
    stateIndicator: $('state-indicator'),
    stateIcon: $('state-icon'),
    stateText: $('state-text'),
    fatigueValue: $('fatigue-value'),
    fatigueGauge: $('fatigue-gauge'),
    earChart: $('ear-chart'),
    earCurrent: $('ear-current'),
    alertList: $('alert-list'),
    thresholdSlider: $('threshold-slider'),
    thresholdValue: $('threshold-value'),
    muteToggle: $('mute-toggle'),
    logContent: $('log-content')
};

// ============= Canvas 2D 上下文 =============
const gaugeCtx = dom.fatigueGauge.getContext('2d');
const earCtx = dom.earChart.getContext('2d');

// ============= 初始化 =============
function init() {
    log('info', 'UI 初始化中...');

    // 初始化 Canvas 尺寸
    resizeCanvases();
    window.addEventListener('resize', resizeCanvases);

    // 绑定设置控件
    bindControls();

    // 监听 Python 数据
    if (window.electronAPI) {
        window.electronAPI.onFrameData((data) => {
            handleFrameData(data);
        });

        window.electronAPI.onPythonLog((logText) => {
            log('info', logText.trim());
        });

        window.electronAPI.onPythonExit((code) => {
            log('warn', `Python 进程已退出，code: ${code}`);
            setPythonStatus(false);
        });

        // 检查 Python 状态
        checkPythonStatus();
    } else {
        log('warn', 'electronAPI 不可用（可能不在 Electron 环境中运行）');
    }

    // 启动绘制循环
    requestAnimationFrame(drawLoop);

    log('info', 'UI 初始化完成');
}

function resizeCanvases() {
    // 设置 Canvas 实际尺寸
    const gaugeW = 200;
    const gaugeH = 120;
    dom.fatigueGauge.width = gaugeW;
    dom.fatigueGauge.height = gaugeH;

    const chartW = dom.earChart.offsetWidth || 300;
    const chartH = 100;
    dom.earChart.width = chartW;
    dom.earChart.height = chartH;
}

// ============= 控件绑定 =============
function bindControls() {
    dom.thresholdSlider.addEventListener('input', (e) => {
        state.threshold = e.target.value / 100;
        dom.thresholdValue.textContent = state.threshold.toFixed(2);
        // 发送命令到 Python
        sendCommand('set_threshold', { threshold: state.threshold });
    });

    dom.muteToggle.addEventListener('change', (e) => {
        state.muted = e.target.checked;
        sendCommand('toggle_mute', { muted: state.muted });
    });
}

function sendCommand(cmd, params = {}) {
    if (window.electronAPI) {
        window.electronAPI.sendCommand({ command: cmd, params });
    }
}

async function checkPythonStatus() {
    if (!window.electronAPI) return;
    const status = await window.electronAPI.getPythonStatus();
    setPythonStatus(status.running);
}

function setPythonStatus(connected) {
    state.pythonConnected = connected;
    dom.pythonDot.className = 'dot ' + (connected ? 'connected' : 'disconnected');
    dom.pythonText.textContent = connected ? '运行中' : '未连接';
}

// ============= 数据处理 =============
function handleFrameData(data) {
    if (!data) return;

    setPythonStatus(true);

    const { frame_id, fatigue_index, ear, mar, pitch, fps, state: fatigue_state, face_box } = data;

    // 更新状态
    state.fatigueIndex = fatigue_index;
    state.ear = ear;
    state.mar = mar;
    state.pitch = pitch;
    state.fps = fps;
    state.state = fatigue_state || 'normal';
    state.faceBox = face_box;

    // 更新 EAR 历史
    state.earHistory.push(ear);
    if (state.earHistory.length > 100) {
        state.earHistory.shift();
    }

    // FPS 计算
    state.frameCount++;
    const now = Date.now();
    if (now - state.lastFrameTime >= state.fpsUpdateInterval) {
        const elapsed = (now - state.lastFrameTime) / 1000;
        state.fps = Math.round(state.frameCount / elapsed);
        state.frameCount = 0;
        state.lastFrameTime = now;
        dom.fpsDisplay.textContent = `FPS: ${state.fps}`;
    }

    // 更新告警历史
    if (fatigue_state === 'mild' || fatigue_state === 'severe') {
        addAlert(fatigue_state, fatigue_index);
    }

    // 更新覆盖层文字
    dom.overlayEar.textContent = `EAR: ${ear.toFixed(3)}`;
    dom.overlayMar.textContent = `MAR: ${mar.toFixed(3)}`;
    dom.earCurrent.textContent = `EAR: ${ear.toFixed(3)}`;

    // 隐藏占位符
    dom.videoPlaceholder.style.display = 'none';
}

function addAlert(fatigueState, fatigueIndex) {
    const now = new Date();
    const timeStr = now.toTimeString().slice(0, 8);

    state.alertHistory.unshift({
        time: timeStr,
        state: fatigueState,
        index: fatigueIndex
    });

    if (state.alertHistory.length > state.maxAlertHistory) {
        state.alertHistory.pop();
    }

    renderAlertList();
}

function renderAlertList() {
    if (state.alertHistory.length === 0) {
        dom.alertList.innerHTML = '<li class="empty-state">暂无告警记录</li>';
        return;
    }

    dom.alertList.innerHTML = state.alertHistory.map(alert => `
        <li class="alert-${alert.state}">
            [${alert.time}] ${alert.state.toUpperCase()} - 疲劳指数: ${alert.index.toFixed(3)}
        </li>
    `).join('');
}

// ============= 绘制循环 =============
function drawLoop() {
    drawFatigueGauge();
    drawEARChart();
    updateStateIndicator();
    requestAnimationFrame(drawLoop);
}

function drawFatigueGauge() {
    const ctx = gaugeCtx;
    const w = ctx.canvas.width;
    const h = ctx.canvas.height;

    ctx.clearRect(0, 0, w, h);

    const cx = w / 2;
    const cy = h;
    const radius = Math.min(w, h * 2) * 0.85;
    const startAngle = Math.PI;
    const endAngle = 2 * Math.PI;

    // 背景弧
    ctx.beginPath();
    ctx.arc(cx, cy, radius, startAngle, endAngle);
    ctx.lineWidth = 16;
    ctx.strokeStyle = '#2a3a5a';
    ctx.stroke();

    // 疲劳进度弧
    const progress = Math.min(state.fatigueIndex, 1.0);
    const sweepAngle = progress * Math.PI;

    // 颜色
    let color = '#00d26a';
    if (state.state === 'mild') color = '#ffc107';
    if (state.state === 'severe') color = '#ff4757';

    ctx.beginPath();
    ctx.arc(cx, cy, radius, startAngle, startAngle + sweepAngle);
    ctx.lineWidth = 16;
    ctx.strokeStyle = color;
    ctx.lineCap = 'round';
    ctx.stroke();

    // 中心文字
    ctx.fillStyle = color;
    ctx.font = 'bold 32px Segoe UI';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(state.fatigueIndex.toFixed(2), cx, cy - 20);

    ctx.fillStyle = '#a0a0a0';
    ctx.font = '12px Segoe UI';
    ctx.fillText(state.state.toUpperCase(), cx, cy + 10);
}

function drawEARChart() {
    const ctx = earCtx;
    const w = ctx.canvas.width;
    const h = ctx.canvas.height;

    ctx.clearRect(0, 0, w, h);

    if (state.earHistory.length < 2) return;

    const maxPoints = 100;
    const data = state.earHistory.slice(-maxPoints);

    // 阈值线
    const threshold = 0.25;
    const thresholdY = h - (threshold * h);

    ctx.beginPath();
    ctx.moveTo(0, thresholdY);
    ctx.lineTo(w, thresholdY);
    ctx.strokeStyle = 'rgba(255, 193, 7, 0.3)';
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 4]);
    ctx.stroke();
    ctx.setLineDash([]);

    // EAR 曲线
    const step = w / (maxPoints - 1);
    ctx.beginPath();
    for (let i = 0; i < data.length; i++) {
        const x = (i - (data.length - maxPoints)) * step + (w - data.length * step);
        const y = h - (data[i] * h);
        if (i === 0) {
            ctx.moveTo(x, y);
        } else {
            ctx.lineTo(x, y);
        }
    }

    ctx.strokeStyle = '#00d26a';
    ctx.lineWidth = 2;
    ctx.stroke();

    // 填充
    ctx.lineTo(w, h);
    ctx.lineTo(0, h);
    ctx.closePath();
    const gradient = ctx.createLinearGradient(0, 0, 0, h);
    gradient.addColorStop(0, 'rgba(0, 210, 106, 0.1)');
    gradient.addColorStop(1, 'rgba(0, 210, 106, 0)');
    ctx.fillStyle = gradient;
    ctx.fill();
}

function updateStateIndicator() {
    const { state } = state;
    const indicator = dom.stateIndicator;

    indicator.className = `state-${state}`;

    if (state === 'normal') {
        dom.stateIcon.textContent = '✅';
        dom.stateText.textContent = '状态正常';
    } else if (state === 'mild') {
        dom.stateIcon.textContent = '⚠️';
        dom.stateText.textContent = '轻度疲劳 - 请休息';
    } else {
        dom.stateIcon.textContent = '🚨';
        dom.stateText.textContent = '重度疲劳 - 请立即停车';
    }

    dom.fatigueValue.textContent = state.fatigueIndex.toFixed(2);
    dom.fatigueValue.style.color =
        state === 'severe' ? '#ff4757' :
        state === 'mild' ? '#ffc107' : '#00d26a';
}

// ============= 日志 =============
function log(level, message) {
    const time = new Date().toTimeString().slice(0, 8);
    const line = document.createElement('div');
    line.className = `log-${level}`;
    line.textContent = `[${time}] ${message}`;
    dom.logContent.appendChild(line);
    dom.logContent.scrollTop = dom.logContent.scrollHeight;

    // 限制日志行数
    while (dom.logContent.children.length > 200) {
        dom.logContent.removeChild(dom.logContent.firstChild);
    }
}

// ============= 启动 =============
document.addEventListener('DOMContentLoaded', init);
