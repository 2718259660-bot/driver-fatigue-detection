/**
 * Electron main process
 * Manages BrowserWindow, spawns Python backend process,
 * communicates via HTTP polling to Python's built-in HTTP server.
 */

const { app, BrowserWindow, ipcMain } = require('electron');
const { spawn } = require('child_process');
const path = require('path');
const http = require('http');
const fs = require('fs');

const PYTHON_PORT = 8765;
const PYTHON_HOST = 'localhost';

let mainWindow = null;
let pythonProcess = null;

// Get Python interpreter path
function getPythonCmd() {
    const isWindows = process.platform === 'win32';
    const venv_python = path.join(__dirname, '..', 'venv', 'Scripts', 'python.exe');
    if (fs.existsSync(venv_python)) {
        return { cmd: venv_python, args: [] };
    }
    return { cmd: isWindows ? 'python' : 'python3', args: [] };
}

// Create main window
function createWindow() {
    mainWindow = new BrowserWindow({
        width: 1200,
        height: 800,
        title: 'Driver Fatigue Detection System',
        backgroundColor: '#1a1a2e',
        webPreferences: {
            nodeIntegration: false,
            contextIsolation: true,
            preload: path.join(__dirname, 'preload.js')
        }
    });

    mainWindow.loadFile(path.join(__dirname, 'src', 'index.html'));

    if (process.argv.includes('--enable-logging')) {
        mainWindow.webContents.openDevTools();
    }

    mainWindow.on('closed', () => {
        mainWindow = null;
    });

    mainWindow.webContents.once('did-finish-load', () => {
        startPythonProcess();
    });
}

// Spawn Python backend process
function startPythonProcess() {
    const { cmd } = getPythonCmd();
    const scriptPath = path.join(__dirname, '..', 'src', 'main.py');
    const projectRoot = path.join(__dirname, '..');

    const fullArgs = [
        scriptPath,
        '--config', 'config/detection_config.yaml',
        '--alert-config', 'config/alert_config.yaml',
        '--ui-config', 'config/ui_config.yaml',
        '--no-ui'
    ];

    console.log(`[Main] Starting Python: ${cmd} ${fullArgs.join(' ')}`);

    pythonProcess = spawn(cmd, fullArgs, {
        cwd: projectRoot,
        stdio: ['pipe', 'pipe', 'pipe'],
        env: { ...process.env }
    });

    pythonProcess.stdout.on('data', (data) => {
        process.stdout.write(`[Python] ${data}`);
        if (mainWindow && !mainWindow.isDestroyed()) {
            mainWindow.webContents.send('python-log', data.toString().trim());
        }
    });

    pythonProcess.stderr.on('data', (data) => {
        process.stderr.write(`[Python ERROR] ${data}`);
    });

    pythonProcess.on('close', (code) => {
        console.log(`[Main] Python process exited, code: ${code}`);
        if (mainWindow && !mainWindow.isDestroyed()) {
            mainWindow.webContents.send('python-exit', code);
        }
    });

    pythonProcess.on('error', (err) => {
        console.error(`[Main] Python process error: ${err.message}`);
    });
}

// Poll Python HTTP server for frame data
let pollInterval = null;

function startPolling() {
    if (pollInterval) return;

    pollInterval = setInterval(() => {
        if (!mainWindow || mainWindow.isDestroyed()) {
            clearInterval(pollInterval);
            pollInterval = null;
            return;
        }

        const req = http.get({
            hostname: PYTHON_HOST,
            port: PYTHON_PORT,
            path: '/frame-data',
            timeout: 500
        }, (res) => {
            let data = '';
            res.on('data', chunk => { data += chunk; });
            res.on('end', () => {
                try {
                    const frameData = JSON.parse(data);
                    if (frameData && frameData.type === 'frame_data') {
                        mainWindow.webContents.send('frame-data', frameData);
                    }
                } catch (e) {
                    // Ignore parse errors (e.g., empty responses)
                }
            });
        });

        req.on('error', () => {
            // Python not ready yet, silently ignore
        });

        req.on('timeout', () => {
            req.destroy();
        });
    }, 100);  // Poll every 100ms
}

function stopPolling() {
    if (pollInterval) {
        clearInterval(pollInterval);
        pollInterval = null;
    }
}

// IPC handlers
ipcMain.handle('send-command', (event, command) => {
    // Write command to Python stdin if process is running
    if (pythonProcess && pythonProcess.stdin && !pythonProcess.stdin.destroyed) {
        pythonProcess.stdin.write(JSON.stringify(command) + '\n');
    }
    return { success: true };
});

ipcMain.handle('get-python-status', () => {
    return {
        running: pythonProcess !== null && !pythonProcess.killed
    };
});

// App lifecycle
app.whenReady().then(() => {
    console.log('[Main] App starting');
    createWindow();
    startPolling();

    app.on('activate', () => {
        if (BrowserWindow.getAllWindows().length === 0) {
            createWindow();
        }
    });
});

app.on('window-all-closed', () => {
    stopPolling();
    if (pythonProcess) {
        pythonProcess.kill();
        pythonProcess = null;
    }
    if (process.platform !== 'darwin') {
        app.quit();
    }
});

app.on('before-quit', () => {
    stopPolling();
    if (pythonProcess) {
        pythonProcess.kill();
    }
});
