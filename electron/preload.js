/**
 * preload.js
 * 安全上下文隔离：暴露有限的 API 到渲染进程
 */

const { contextBridge, ipcRenderer } = require('electron');

// 暴露安全的 IPC 接口到渲染进程
contextBridge.exposeInMainWorld('electronAPI', {
    // 接收 Python 推理数据
    onFrameData: (callback) => {
        ipcRenderer.on('frame-data', (event, data) => callback(data));
    },

    // 接收 Python 日志
    onPythonLog: (callback) => {
        ipcRenderer.on('python-log', (event, log) => callback(log));
    },

    // 接收 Python 退出事件
    onPythonExit: (callback) => {
        ipcRenderer.on('python-exit', (event, code) => callback(code));
    },

    // 发送命令到 Python
    sendCommand: (command) => {
        return ipcRenderer.invoke('send-command', command);
    },

    // 获取 Python 进程状态
    getPythonStatus: () => {
        return ipcRenderer.invoke('get-python-status');
    }
});
