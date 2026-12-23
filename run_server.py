import argparse
import http.server
import json
import logging
import os
import socketserver
import time
from urllib.parse import urlsplit
import webbrowser

PORT = 8000
DEFAULT_HOST = '127.0.0.1'
DIRECTORY = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'website')
SERVER_START_TIME = time.monotonic()

STATIC_CACHE_EXTENSIONS = (
    '.css', '.js', '.svg', '.png', '.jpg', '.jpeg', '.webp', '.gif', '.ico'
)
NO_CACHE_EXTENSIONS = ('.html', '.json')

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data: blob:; "
    "media-src 'self' blob:; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)
PERMISSIONS_POLICY = "camera=(self), microphone=(), geolocation=(), payment=()"

logger = logging.getLogger('silkguard.server')


def configure_logging(level=logging.INFO):
    """Configure structured JSON logging for SilkGuard server requests and errors."""
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter('%(message)s'))
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False


def get_cache_control(request_path: str) -> str:
    """Return appropriate Cache-Control header value for the requested URL path."""
    clean_path = urlsplit(request_path).path.lower()
    if clean_path == '/health' or clean_path in ('', '/') or clean_path.endswith(NO_CACHE_EXTENSIONS):
        return 'no-cache'
    if clean_path.endswith(STATIC_CACHE_EXTENSIONS):
        return 'public, max-age=3600'
    return 'no-cache'


class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def do_GET(self):
        if urlsplit(self.path).path == '/health':
            payload = json.dumps({
                'status': 'ok',
                'uptimeSeconds': round(time.monotonic() - SERVER_START_TIME, 3),
            }).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        super().do_GET()

    def end_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'strict-origin-when-cross-origin')
        self.send_header('Content-Security-Policy', CONTENT_SECURITY_POLICY)
        self.send_header('Permissions-Policy', PERMISSIONS_POLICY)
        self.send_header('Cache-Control', get_cache_control(self.path))
        super().end_headers()

    def list_directory(self, path):
        self.send_error(403, 'Directory listing is forbidden')
        return None

    def log_message(self, format, *args):
        configure_logging()
        logger.info(json.dumps({
            'timestamp': self.log_date_time_string(),
            'level': 'INFO',
            'client': self.address_string(),
            'request': self.requestline,
            'message': format % args if args else format,
        }))

    def log_error(self, format, *args):
        configure_logging()
        logger.error(json.dumps({
            'timestamp': self.log_date_time_string(),
            'level': 'ERROR',
            'client': self.address_string(),
            'request': getattr(self, 'requestline', ''),
            'message': format % args if args else format,
        }))


def start_server(host=DEFAULT_HOST, port=PORT, open_browser=True):
    configure_logging()
    server = None
    bound_port = port
    ports_to_try = [port] + [p for p in [8000, 8080, 8888, 5000, 3000] if p != port]
    for attempt_port in ports_to_try:
        try:
            server = ReusableTCPServer((host, attempt_port), Handler)
            bound_port = attempt_port
            break
        except OSError:
            continue

    if not server:
        logger.error(json.dumps({
            'level': 'ERROR',
            'event': 'server_bind_failed',
            'message': 'Could not bind to any standard port.',
        }))
        print("Error: Could not bind to any standard port. Please close running applications and retry.")
        return

    display_host = 'localhost' if host == '127.0.0.1' else host
    url = f"http://{display_host}:{bound_port}/index.html"
    logger.info(json.dumps({
        'level': 'INFO',
        'event': 'server_started',
        'host': host,
        'port': bound_port,
        'url': url,
    }))
    print("=" * 70)
    print("  SilkGuard: Biology for Engineers Mulberry Leaf Laboratory")
    print(f"  Live local server running at: {url} (bound to {host}:{bound_port})")
    print("=" * 70)
    print("  Press Ctrl+C to stop the server.")
    print("=" * 70)

    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info(json.dumps({
            'level': 'INFO',
            'event': 'server_stopped',
            'message': 'Shutting down SilkGuard server.',
        }))
        print("\nShutting down SilkGuard server.")
        server.server_close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='SilkGuard local HTTP server')
    parser.add_argument('--host', default=DEFAULT_HOST, help='Host interface to bind (default: 127.0.0.1)')
    parser.add_argument('--port', type=int, default=PORT, help='Preferred port (default: 8000)')
    parser.add_argument('--no-browser', action='store_true', help='Do not launch a web browser on startup')
    args = parser.parse_args()
    start_server(host=args.host, port=args.port, open_browser=not args.no_browser)
