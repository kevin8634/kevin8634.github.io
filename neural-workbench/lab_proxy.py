#!/usr/bin/env python3
# 神经网络工作台 v8.8 · AI 实验室 LAB 本地代理（模拟项目 · 仅自用）
# 作用：Penguin Go 接口没有 CORS 头，浏览器（file:// 或 github.io 打开的工作台）不能直接调用。
#       本代理只用 Python 标准库，监听 127.0.0.1:25753，加 CORS 头，把
#         POST /v1/stream  → https://go.penguin.ooo/api/v1/stream   （SSE 流式透传）
#         GET  /v1/models  → https://go.penguin.ooo/api/v1/models
#       原样透传 Authorization 头。代理不保存、不打印、不记录密钥。
# 启动：python lab_proxy.py            （可选：--port 25753  --upstream https://go.penguin.ooo/api/v1）
# 停止：Ctrl+C
import argparse, http.server, socketserver, sys, urllib.request, urllib.error, ssl

ap = argparse.ArgumentParser(description="LAB 本地代理（CORS + 转发 Penguin Go）")
ap.add_argument("--host", default="127.0.0.1")
ap.add_argument("--port", type=int, default=25753)
ap.add_argument("--upstream", default="https://go.penguin.ooo/api/v1")
args = ap.parse_args()
UP = args.upstream.rstrip("/")
ROUTES = {"/v1/stream": "/stream", "/v1/models": "/models"}
CTX = ssl.create_default_context()


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "LabProxy/1.0"

    def log_message(self, fmt, *a):   # 只记方法、路径、状态，不记头（不出现密钥）
        sys.stderr.write("[lab_proxy] %s %s\n" % (self.address_string(), fmt % a))

    def cors(self):
        o = self.headers.get("Origin")
        self.send_header("Access-Control-Allow-Origin", o if o else "*")
        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, Accept")
        self.send_header("Access-Control-Allow-Private-Network", "true")   # Chrome：https 页面访问本机
        self.send_header("Access-Control-Max-Age", "600")

    def err(self, code, msg):
        b = ('{"error":{"code":"proxy_%d","message":"%s"}}' % (code, msg.replace('"', "'"))).encode()
        self.send_response(code); self.cors()
        self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_OPTIONS(self):
        self.send_response(204); self.cors(); self.send_header("Content-Length", "0"); self.end_headers()

    def do_GET(self):
        p = self.path.split("?")[0]
        if p in ("/", "/health"):
            b = b'{"ok":true,"service":"lab_proxy"}'
            self.send_response(200); self.cors(); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        if p != "/v1/models": return self.err(404, "只支持 GET /v1/models 与 POST /v1/stream")
        self.forward("GET", None)

    def do_POST(self):
        if self.path.split("?")[0] != "/v1/stream": return self.err(404, "只支持 GET /v1/models 与 POST /v1/stream")
        n = int(self.headers.get("Content-Length") or 0)
        if n > 2_000_000: return self.err(413, "请求体过大")
        self.forward("POST", self.rfile.read(n) if n else b"")

    def forward(self, method, body):
        url = UP + ROUTES[self.path.split("?")[0]]
        hd = {"User-Agent": "lab_proxy/1.0", "Accept": self.headers.get("Accept") or "*/*"}
        if self.headers.get("Authorization"): hd["Authorization"] = self.headers["Authorization"]
        if body is not None: hd["Content-Type"] = self.headers.get("Content-Type") or "application/json"
        req = urllib.request.Request(url, data=body, headers=hd, method=method)
        try:
            r = urllib.request.urlopen(req, timeout=120, context=CTX)
        except urllib.error.HTTPError as e:
            r = e
        except Exception as e:
            return self.err(502, "代理连不上上游：%s" % type(e).__name__)
        code = getattr(r, "status", None) or r.getcode()
        ctype = r.headers.get("Content-Type") or "application/octet-stream"
        self.send_response(code); self.cors()
        self.send_header("Content-Type", ctype); self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no"); self.send_header("Transfer-Encoding", "chunked"); self.end_headers()
        try:
            while True:
                chunk = r.read1(8192) if hasattr(r, "read1") else r.read(8192)
                if not chunk: break
                self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk)); self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n"); self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass   # 浏览器点了「停止」
        finally:
            try: r.close()
            except Exception: pass


class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


if __name__ == "__main__":
    try:
        s = S((args.host, args.port), H)
    except OSError:
        print("端口 %d 已被占用：代理可能已在运行（可直接使用），或用 --port 换一个端口并在页面设置里同步修改 baseURL。" % args.port); sys.exit(1)
    print("LAB 代理已启动：http://%s:%d/v1  →  %s（不保存密钥；Ctrl+C 停止）" % (args.host, args.port, UP), flush=True)
    try: s.serve_forever()
    except KeyboardInterrupt: print("\n已停止")
