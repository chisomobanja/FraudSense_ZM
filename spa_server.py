import http.server
import os
import sys

class SPAHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=sys.argv[1], **kwargs)
    
    def send_head(self):
        path = self.translate_path(self.path)
        if not os.path.exists(path) or os.path.isdir(path):
            self.path = '/index.html'
        return super().send_head()

if __name__ == '__main__':
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 3000
    directory = sys.argv[1] if len(sys.argv) > 1 else '.'
    server = http.server.HTTPServer(('0.0.0.0', port), SPAHandler)
    print(f"SPA server on port {port}, serving {directory}")
    server.serve_forever()
