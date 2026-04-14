# Web UI Changelog

## v0.3 — 2026-04-13 (D: 盘迁移 + 摄像头修复)
**Project moved to D:\driver-fatigue-detection + Camera Fix + System Improvements**

### 改动内容

**摄像头修复：**
- `src/capture/camera.py` — 重写，支持多后端自动切换（CAP_DSHOW → CAP_MSMF → CAP_ANY），优先使用 DirectShow（笔记本内置摄像头最稳定）
- `src/main.py` — CameraProcessor 改用封装好的 Camera 类，支持多后端 + 自动重连
- `config/detection_config.yaml` — MAR 阈值从 0.6 降至 0.5（更敏感）
- `src/main.py` — 修复 `load_config()` UTF-8 编码问题（Windows GBK 兼容）

**表情系统（保持 v0.2）：**
- 5种疲劳状态：正常 / 困 / 闭眼 / 打哈欠 / 睁眼
- 前端基于 EAR/MAR/PERCLOS 几何推导，无需 CNN 模型

**系统清理：**
- `src/detection/expression_model.py` — 完全重写，移除 TensorFlow/CNN 依赖，改为基于 landmark 的疲劳状态估算
- `scripts/validate_setup.py` — MediaPipe 检查改为 Tasks API（与实际代码一致）

**迁移到 D: 盘：**
- 项目从 `C:\Users\bgo\driver-fatigue-detection` 迁移至 `D:\driver-fatigue-detection`
- 新建 venv: `D:\driver-fatigue-detection\venv\`
- `run.bat` 更新 venv 路径
- 模型文件（yolov8n-face.onnx、face_landmarker.task）已复制

**文件快照：**
- `snapshots/v0.3_d_drive_migration/` — 本次全部文件快照

---

## v0.2 — 2026-04-13 (上午)
**Expression System Overhaul (Fatigue-Focused)**

- Replaced all 7 emotion expressions (angry/disgust/fear/happy/sad/surprise/neutral) with 5 fatigue-specific states:
  - `normal` — 正常 (清醒, eyes open)
  - `sleepy` — 有点困 (drowsy, EAR borderline)
  - `eyes_closed` — 闭眼 (EAR below threshold, short duration)
  - `yawning` — 打哈欠 (MAR above yawn threshold)
  - `eyes_opening` — 睁眼 (transitioning from closed → open)
- Removed emotion probability bars, replaced with fatigue-state bars showing each state's confidence level
- Expression emoji uses animated CSS transitions between states
- Expression name displayed in Chinese + English bilingual label

**Files changed:**
- `index.html` — expression section redesign, emotion bars → fatigue state bars
- `app.js` — full expression logic rewrite with fatigue-state detection
- `style.css` — expression emoji animation, state color theming

---

## v0.1 — 2026-04-12
**Initial version**

- Basic Electron/web dashboard with polling
- Camera feed + fatigue gauge + EAR chart
- 7 emotion expressions (angry/disgust/fear/happy/sad/surprise/neutral)
- Alert history + uptime monitor

**Snapshot:** `snapshots/v0.1_original_index.html`, `snapshots/v0.1_original_app.js`
