import http.server
import http.client
import os
import sys
from urllib.parse import urlsplit

class SPAHandler(http.server.SimpleHTTPRequestHandler):
    backend_url = urlsplit(os.environ.get("BACKEND_URL", "http://127.0.0.1:8001"))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=sys.argv[1], **kwargs)

    def _proxy_to_backend(self):
        body = None
        content_length = self.headers.get("Content-Length")
        if content_length:
            body = self.rfile.read(int(content_length))

        connection = http.client.HTTPConnection(
            self.backend_url.hostname,
            self.backend_url.port or 80,
            timeout=30,
        )
        headers = {k: v for k, v in self.headers.items() if k.lower() != "host"}
        headers["Host"] = self.backend_url.netloc

        try:
            connection.request(self.command, self.path, body=body, headers=headers)
            response = connection.getresponse()
            self.send_response(response.status)
            for key, value in response.getheaders():
                if key.lower() not in {"connection", "transfer-encoding"}:
                    self.send_header(key, value)
            self.end_headers()
            self.wfile.write(response.read())
        finally:
            connection.close()

    def _should_proxy(self):
        return self.path.startswith(("/api/", "/health", "/uploads/", "/ws"))

    def do_GET(self):
        if self._should_proxy():
            self._proxy_to_backend()
            return
        super().do_GET()

    def do_HEAD(self):
        if self._should_proxy():
            self._proxy_to_backend()
            return
        super().do_HEAD()

    def do_POST(self):
        self._proxy_to_backend()

    def do_PUT(self):
        self._proxy_to_backend()

    def do_PATCH(self):
        self._proxy_to_backend()

    def do_DELETE(self):
        self._proxy_to_backend()
    
    def send_head(self):
        if self._should_proxy():
            return None
        path = self.translate_path(self.path)
        if not os.path.exists(path) or os.path.isdir(path):
            self.path = '/index.html'
        return super().send_head()

if __name__ == '__main__':
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 3000
    directory = sys.argv[1] if len(sys.argv) > 1 else '.'
    server = http.server.HTTPServer(('0.0.0.0', port), SPAHandler)
    print(f"SPA server on port {port}, serving {directory}, proxying to {SPAHandler.backend_url.geturl()}")
    server.serve_forever()
