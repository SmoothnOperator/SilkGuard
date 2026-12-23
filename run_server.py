import argparse
import http.server
import os
import socketserver
import webbrowser

PORT = 8000
DEFAULT_HOST = '127.0.0.1'
DIRECTORY = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'website')


class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def end_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'strict-origin-when-cross-origin')
        super().end_headers()

    def list_directory(self, path):
        self.send_error(403, 'Directory listing is forbidden')
        return None


def start_server(host=DEFAULT_HOST, port=PORT, open_browser=True):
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
        print("Error: Could not bind to any standard port. Please close running applications and retry.")
        return

    display_host = 'localhost' if host == '127.0.0.1' else host
    url = f"http://{display_host}:{bound_port}/index.html"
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
        print("\nShutting down SilkGuard server.")
        server.server_close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='SilkGuard local HTTP server')
    parser.add_argument('--host', default=DEFAULT_HOST, help='Host interface to bind (default: 127.0.0.1)')
    parser.add_argument('--port', type=int, default=PORT, help='Preferred port (default: 8000)')
    parser.add_argument('--no-browser', action='store_true', help='Do not launch a web browser on startup')
    args = parser.parse_args()
    start_server(host=args.host, port=args.port, open_browser=not args.no_browser)
