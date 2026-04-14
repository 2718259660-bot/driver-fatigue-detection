"""
DataSender - HTTP Server for UI Communication
Python acts as HTTP server, Electron renderer polls for data.
Simple polling approach: Electron fetches /frame-data every push_interval_ms.
"""

import json
import time
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Optional, Dict, Any
from loguru import logger


class DataHandler(BaseHTTPRequestHandler):
    """
    HTTP request handler.
    Serves frame data at /frame-data as JSON.
    """

    sender: Optional['DataSender'] = None

    def log_message(self, format, *args):
        """Suppress default HTTP logging"""
        pass

    def do_GET(self):
        if self.path == '/frame-data' or self.path == '/data':
            try:
                data = DataHandler.sender.get_latest_data() if DataHandler.sender else {}
                response = json.dumps(data).encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.send_header('Content-Length', len(response))
                self.end_headers()
                self.wfile.write(response)
            except Exception as e:
                logger.error(f"Error serving frame data: {e}")
                self.send_error(500)
        elif self.path == '/status':
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'OK')
        else:
            self.send_error(404)

    def do_OPTIONS(self):
        """CORS preflight"""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()


class DataSender:
    """
    HTTP Server that serves frame data as JSON.
    Electron renderer polls GET /frame-data at regular intervals.
    """

    def __init__(self, host: str = "localhost", port: int = 8765):
        self.host = host
        self.port = port
        self._running = False
        self._server: Optional[HTTPServer] = None
        self._thread: Optional[threading.Thread] = None

        # Latest frame data (updated by main thread, read by HTTP thread)
        self._latest_data: Dict[str, Any] = {}
        self._lock = threading.Lock()

    def start(self) -> None:
        """Start HTTP server in background thread"""
        if self._running:
            return

        self._running = True
        DataHandler.sender = self

        try:
            self._server = HTTPServer((self.host, self.port), DataHandler)
            self._thread = threading.Thread(target=self._serve, daemon=True)
            self._thread.start()
            logger.info(f"HTTP data server started (http://{self.host}:{self.port})")
        except Exception as e:
            logger.error(f"Failed to start HTTP server: {e}")
            self._running = False

    def _serve(self) -> None:
        """Serve HTTP requests (runs in background thread)"""
        try:
            self._server.serve_forever()
        except Exception as e:
            logger.debug(f"HTTP server stopped: {e}")

    def stop(self) -> None:
        """Stop HTTP server"""
        self._running = False
        if self._server:
            try:
                self._server.shutdown()
            except Exception:
                pass
            self._server = None
        DataHandler.sender = None
        logger.info("HTTP data server stopped")

    def send_frame_data(self, frame_id: int, fatigue_index: float,
                       ear: float, mar: float, pitch: float,
                       fps: float, state: str,
                       face_box=None) -> None:
        """Update latest frame data (called from main thread)"""
        data = {
            "type": "frame_data",
            "frame_id": frame_id,
            "fatigue_index": fatigue_index,
            "ear": ear,
            "mar": mar,
            "pitch": pitch,
            "fps": fps,
            "state": state,
            "face_box": list(face_box) if face_box else None,
            "timestamp": time.time()
        }
        with self._lock:
            self._latest_data = data

    def send_alert(self, alert_type: str, fatigue_index: float,
                   state: str) -> None:
        """Send alert notification"""
        data = {
            "type": "alert",
            "alert_type": alert_type,
            "fatigue_index": fatigue_index,
            "state": state,
            "timestamp": time.time()
        }
        with self._lock:
            self._latest_data = data

    def get_latest_data(self) -> Dict[str, Any]:
        """Get the latest frame data (called from HTTP handler thread)"""
        with self._lock:
            return self._latest_data.copy()
