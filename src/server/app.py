"""
Flask web server for the fatigue detection dashboard.
Serves the web UI and exposes frame data as JSON API endpoints.
"""

import os
import json
import time
import threading
from flask import Flask, jsonify, Response, request, send_from_directory
from pathlib import Path


def create_app(web_dir: str, state_holder: dict):
    """
    Create and configure the Flask application.

    Args:
        web_dir: Path to the web/ directory containing HTML/CSS/JS
        state_holder: Shared dict for passing detection state between threads

    Returns:
        Configured Flask app instance
    """
    app = Flask(__name__, static_folder=web_dir, static_url_path='')

    # Shared state between camera thread and Flask
    app.state_holder = state_holder

    # Detection control state
    app.state_holder['detection_running'] = False
    app.state_holder['detection_source'] = 'camera'  # 'camera' or 'file'
    app.state_holder['detection_file'] = ''

    @app.route('/')
    def index():
        """Serve the main dashboard page"""
        return send_from_directory(web_dir, 'index.html')

    @app.route('/api/frame-data')
    def frame_data():
        """
        Returns current frame analysis data as JSON.
        This is polled by the frontend every ~100ms.
        """
        data = app.state_holder.get('latest', {})
        return jsonify(data)

    @app.route('/api/status')
    def status():
        """System status endpoint"""
        running = False
        source = 'camera'
        if hasattr(app, 'processor'):
            running = app.processor.running
            source = app.processor._source
        return jsonify({
            'fps': app.state_holder.get('fps', 0),
            'camera_ok': app.state_holder.get('camera_ok', False),
            'model_loaded': app.state_holder.get('model_loaded', False),
            'uptime': app.state_holder.get('uptime', 0),
            'server': 'ok',
            'detection_running': running,
            'detection_source': source,
        })

    @app.route('/api/detection-status')
    def detection_status():
        """Detection control status"""
        running = app.state_holder.get('detection_running', False)
        if hasattr(app, 'processor'):
            running = app.processor.running
        source = app.state_holder.get('detection_source', 'camera')
        if hasattr(app, 'processor'):
            source = app.processor._source
        return jsonify({
            'running': running,
            'source': source,
            'file_path': app.state_holder.get('detection_file', ''),
        })

    @app.route('/api/detection/start', methods=['POST'])
    def detection_start():
        """Start detection with given source"""
        data = request.json or {}
        source = data.get('source', 'camera')
        file_path = data.get('file_path', '')

        app.state_holder['detection_source'] = source
        app.state_holder['detection_file'] = file_path

        if hasattr(app, 'processor'):
            app.processor.start_detection(source=source, file_path=file_path)
        else:
            app.state_holder['detection_running'] = True

        return jsonify({'ok': True, 'source': source})

    @app.route('/api/detection/stop', methods=['POST'])
    def detection_stop():
        """Stop detection"""
        if hasattr(app, 'processor'):
            app.processor.stop_detection()
        else:
            app.state_holder['detection_running'] = False
        return jsonify({'ok': True})

    @app.route('/api/upload-video', methods=['POST'])
    def upload_video():
        """Upload a video file for analysis"""
        if 'video' not in request.files:
            return jsonify({'error': 'No video file provided'}), 400

        video_file = request.files['video']
        if video_file.filename == '':
            return jsonify({'error': 'No file selected'}), 400

        # Save to data/ directory
        data_dir = Path(__file__).parent.parent.parent / 'data'
        data_dir.mkdir(exist_ok=True)

        filename = video_file.filename
        filepath = data_dir / filename
        video_file.save(str(filepath))

        return jsonify({'ok': True, 'file_path': str(filepath), 'filename': filename})

    @app.route('/api/expression-history')
    def expression_history():
        """Recent expression history"""
        history = app.state_holder.get('expression_history', [])
        return jsonify(history[-50:])

    @app.route('/api/alert-history')
    def alert_history():
        """Recent alert history"""
        history = app.state_holder.get('alert_history', [])
        return jsonify(history[-50:])

    @app.route('/api/session-history')
    def session_history():
        """Get all historical session records"""
        history_file = Path(__file__).parent.parent.parent / 'data' / 'sessions.json'
        if history_file.exists():
            with open(history_file, 'r', encoding='utf-8') as f:
                return jsonify(json.load(f))
        return jsonify([])

    @app.route('/api/alert-acknowledge', methods=['POST'])
    def alert_acknowledge():
        """Acknowledge/dismiss an alert"""
        app.state_holder['alert_acknowledged'] = True
        return jsonify({'ok': True})

    @app.route('/api/settings', methods=['GET', 'POST'])
    def settings():
        """Get or update system settings"""
        if request.method == 'POST':
            settings = request.json or {}
            app.state_holder['settings'] = settings
            return jsonify({'ok': True})
        else:
            return jsonify(app.state_holder.get('settings', {}))

    @app.route('/video')
    def video_feed():
        """
        MJPEG video streaming endpoint.
        Returns a multipart JPEG stream of the camera feed with overlay.
        """
        def generate():
            last_frame = None
            while True:
                frame_bytes = app.state_holder.get('latest_frame')
                if frame_bytes:
                    last_frame = frame_bytes
                if last_frame:
                    yield (b'--frame\r\n'
                           b'Content-Type: image/jpeg\r\n'
                           b'Content-Length: %d\r\n\r\n' % len(last_frame)
                           + last_frame + b'\r\n')
                time.sleep(0.03)  # ~30fps stream

        return Response(generate(),
                        mimetype='multipart/x-mixed-replace; boundary=frame')

    return app
