#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI 智能工作台 v9 本地服务 (workbench_server.py)

用途：
  - 本地静态资源服务（支持 Range 断点续传，适配音频播放）
  - 项目配置只读接口 (/api/projects)
  - 兼容 /v1 流式代理与健康检查，支持自动填充默认模型与本地环境变量鉴权

启动方法：
  python workbench_server.py
  启动后浏览器访问：http://127.0.0.1:25753/
"""

import argparse
import html
import json
import mimetypes
import os
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn

CONFIG = {
    "host": "127.0.0.1",
    "port": 25753,
    "upstream": "https://go.penguin.ooo/api/v1",
    "root": os.path.dirname(os.path.abspath(__file__)),
    "model": "gemini-3.8-flash",
    "upstream_host": "go.penguin.ooo",
}

MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".ogg": "audio/ogg",
    ".mp3": "audio/mpeg",
    ".py": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
    ".woff2": "font/woff2",
}


class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class WorkbenchHandler(BaseHTTPRequestHandler):
    server_version = "WorkbenchServer/9.0"
    protocol_version = "HTTP/1.1"   # [审核修补1] chunked 分块必须走 HTTP/1.1

    def log_message(self, fmt, *args):
        # 仅记录方法、路径、状态码，不打印敏感数据
        code = args[1] if len(args) > 1 else "-"
        sys.stderr.write(f"[{self.log_date_time_string()}] {self.command} {self.path} -> {code}\n")

    def _send_cors_headers(self):
        origin = self.headers.get("Origin")
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
        else:
            self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS, HEAD, PUT, DELETE")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, Accept, Range")
        self.send_header("Access-Control-Expose-Headers", "Content-Range, Accept-Ranges, Content-Length")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Access-Control-Max-Age", "600")

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _get_auth_header(self):
        auth = self.headers.get("Authorization")
        if not auth:
            env_key = os.environ.get("PENGUIN_GO_KEY", "").strip()
            if env_key:
                auth = f"Bearer {env_key}"
        return auth

    def _send_json(self, status_code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._handle_get_or_head(is_head=False)

    def do_HEAD(self):
        self._handle_get_or_head(is_head=True)

    def _handle_get_or_head(self, is_head=False):
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path

        if path in ("/health", "/v1/health"):
            data = {
                "ok": True,
                "service": "workbench_server",
                "version": "9.0",
                "upstream_host": CONFIG["upstream_host"],
            }
            self._send_json(200, data)
            return

        if path == "/api/projects":
            proj_file = os.path.join(CONFIG["root"], "projects.json")
            if os.path.isfile(proj_file):
                try:
                    with open(proj_file, "rb") as f:
                        raw = f.read()
                    data = json.loads(raw.decode("utf-8"))
                except Exception:
                    data = [{"id": "zuanmu", "name": "福建钻木 · 研发流程 AI 化（模拟）", "open": True}]
            else:
                data = [{"id": "zuanmu", "name": "福建钻木 · 研发流程 AI 化（模拟）", "open": True}]
            self._send_json(200, data)
            return

        if path == "/v1/models":
            self._proxy_get_models(is_head)
            return

        # 静态文件服务
        self._serve_static(path, is_head)

    def do_POST(self):
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path

        if path == "/api/projects":
            self._send_json(405, {"error": "本期只读，第二期开放对话建项目"})
            return

        if path == "/v1/stream":
            self._proxy_post_stream()
            return

        self._send_json(404, {"error": "未找到请求的接口"})

    def do_PUT(self):
        if urllib.parse.urlsplit(self.path).path == "/api/projects":
            self._send_json(405, {"error": "本期只读，第二期开放对话建项目"})
        else:
            self._send_json(404, {"error": "Not Found"})

    def do_DELETE(self):
        if urllib.parse.urlsplit(self.path).path == "/api/projects":
            self._send_json(405, {"error": "本期只读，第二期开放对话建项目"})
        else:
            self._send_json(404, {"error": "Not Found"})

    def _proxy_get_models(self, is_head):
        upstream_url = CONFIG["upstream"].rstrip("/") + "/models"
        req = urllib.request.Request(upstream_url, method="GET")
        auth = self._get_auth_header()
        if auth:
            req.add_header("Authorization", auth)
        if self.headers.get("Accept"):
            req.add_header("Accept", self.headers.get("Accept"))

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                status = resp.status
                headers = resp.headers
                body = resp.read()
        except urllib.error.HTTPError as e:
            status = e.code
            headers = e.headers
            body = e.read()
        except Exception as e:
            self._send_json(502, {"error": f"上游连接失败: {str(e)}"})
            return

        self.send_response(status)
        self._send_cors_headers()
        c_type = headers.get("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Type", c_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not is_head:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _proxy_post_stream(self):
        length_header = self.headers.get("Content-Length")
        if not length_header:
            self._send_json(411, {"error": "缺少 Content-Length 请求头"})
            return
        try:
            content_length = int(length_header)
        except ValueError:
            self._send_json(400, {"error": "无效的 Content-Length 请求头"})
            return

        if content_length > 2 * 1024 * 1024:
            self._send_json(413, {"error": "请求体过大，上限 2MB"})
            return

        req_bytes = self.rfile.read(content_length)
        try:
            payload = json.loads(req_bytes.decode("utf-8"))
        except Exception:
            self._send_json(400, {"error": "请求体 JSON 解析失败"})
            return

        if not payload.get("model"):
            payload["model"] = CONFIG["model"]

        forward_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        upstream_url = CONFIG["upstream"].rstrip("/") + "/stream"
        req = urllib.request.Request(upstream_url, data=forward_bytes, method="POST")
        req.add_header("Content-Type", "application/json; charset=utf-8")

        auth = self._get_auth_header()
        if auth:
            req.add_header("Authorization", auth)
        if self.headers.get("Accept"):
            req.add_header("Accept", self.headers.get("Accept"))

        try:
            upstream_resp = urllib.request.urlopen(req, timeout=120)
            status = upstream_resp.status
            resp_headers = upstream_resp.headers
            resp_stream = upstream_resp
            is_error = False
        except urllib.error.HTTPError as e:
            status = e.code
            resp_headers = e.headers
            resp_stream = e
            is_error = True
        except Exception as e:
            self._send_json(502, {"error": f"上游连接失败: {str(e)}"})
            return

        if is_error:
            body = resp_stream.read()
            self.send_response(status)
            self._send_cors_headers()
            self.send_header("Content-Type", resp_headers.get("Content-Type", "application/json; charset=utf-8"))
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return

        # 流式传输 (Transfer-Encoding: chunked)
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", resp_headers.get("Content-Type", "text/event-stream; charset=utf-8"))
        self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        try:
            while True:
                chunk = resp_stream.read1(8192) if hasattr(resp_stream, "read1") else resp_stream.read(8192)
                if not chunk:
                    break
                header = f"{len(chunk):X}\r\n".encode("ascii")
                self.wfile.write(header + chunk + b"\r\n")
                self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            resp_stream.close()

    def _serve_static(self, path, is_head):
        clean_path = urllib.parse.unquote(path)
        rel_path = clean_path.lstrip("/")
        parts = [p for p in rel_path.split("/") if p]
        for part in parts:
            if part.startswith("."):
                self._send_json(403, {"error": "禁止访问隐藏路径"})
                return

        root_real = os.path.realpath(CONFIG["root"])
        full_path = os.path.realpath(os.path.join(root_real, *parts))

        if not (full_path == root_real or full_path.startswith(root_real + os.sep)):
            self._send_json(403, {"error": "越界访问禁止"})
            return

        if os.path.isdir(full_path):
            index_path = os.path.join(full_path, "index.html")
            if os.path.isfile(index_path):
                full_path = index_path
            else:
                self._serve_directory_list(full_path, path, is_head)
                return

        if not os.path.isfile(full_path):
            self._send_json(404, {"error": "静态文件不存在"})
            return

        _, ext = os.path.splitext(full_path)
        ext = ext.lower()
        base_name = os.path.basename(full_path)

        if ext == ".py" and base_name not in ("workbench_server.py", "lab_proxy.py"):
            self._send_json(403, {"error": "禁止下载此脚本源码"})
            return

        content_type = MIME_TYPES.get(ext)
        if not content_type:
            content_type, _ = mimetypes.guess_type(full_path)
        if not content_type:
            content_type = "application/octet-stream"

        try:
            file_size = os.path.getsize(full_path)
        except OSError:
            self._send_json(404, {"error": "无法读取文件信息"})
            return

        range_header = self.headers.get("Range")
        if range_header and range_header.startswith("bytes="):
            self._serve_range_file(full_path, file_size, content_type, range_header, is_head)
            return

        self.send_response(200)
        self._send_cors_headers()
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(file_size))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()

        if not is_head:
            try:
                with open(full_path, "rb") as f:
                    while True:
                        buf = f.read(65536)
                        if not buf:
                            break
                        self.wfile.write(buf)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _serve_range_file(self, full_path, file_size, content_type, range_header, is_head):
        match = re.match(r"bytes=(\d*)-(\d*)", range_header.strip())
        if not match:
            self.send_response(416)
            self._send_cors_headers()
            self.send_header("Content-Range", f"bytes */{file_size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        start_str, end_str = match.groups()
        if start_str and end_str:
            start = int(start_str)
            end = int(end_str)
        elif start_str and not end_str:
            start = int(start_str)
            end = file_size - 1
        elif not start_str and end_str:
            suffix_len = int(end_str)
            start = max(0, file_size - suffix_len)
            end = file_size - 1
        else:
            start = 0
            end = file_size - 1

        if start > end or start >= file_size:
            self.send_response(416)
            self._send_cors_headers()
            self.send_header("Content-Range", f"bytes */{file_size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        end = min(end, file_size - 1)
        length = end - start + 1

        self.send_response(206)
        self._send_cors_headers()
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()

        if not is_head:
            try:
                with open(full_path, "rb") as f:
                    f.seek(start)
                    remaining = length
                    while remaining > 0:
                        chunk_size = min(65536, remaining)
                        buf = f.read(chunk_size)
                        if not buf:
                            break
                        self.wfile.write(buf)
                        remaining -= len(buf)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _serve_directory_list(self, dir_path, req_path, is_head):
        items = []
        try:
            for name in sorted(os.listdir(dir_path)):
                if name.startswith("."):
                    continue
                if name.lower().endswith(".html"):
                    items.append(name)
        except OSError:
            self._send_json(403, {"error": "读取目录失败"})
            return

        display_path = html.escape(req_path)
        lis = "".join(
            f'<li><a href="{urllib.parse.quote(name)}">{html.escape(name)}</a></li>'
            for name in items
        )
        if not lis:
            lis = "<li><em>当前目录下无 HTML 文件</em></li>"

        content = (
            "<!DOCTYPE html>"
            "<html lang=\"zh-CN\">"
            "<head><meta charset=\"utf-8\"><title>目录列表</title>"
            "<style>body{font-family:system-ui,-apple-system,sans-serif;padding:30px;line-height:1.6}ul{padding-left:20px}</style>"
            "</head>"
            f"<body><h2>目录：{display_path}</h2><ul>{lis}</ul></body>"
            "</html>"
        ).encode("utf-8")

        self.send_response(200)
        self._send_cors_headers()
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        if not is_head:
            try:
                self.wfile.write(content)
            except (BrokenPipeError, ConnectionResetError):
                pass


def main():
    parser = argparse.ArgumentParser(description="AI 智能工作台 v9 本地服务")
    parser.add_argument("--host", default="127.0.0.1", help="绑定地址 (默认: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=25753, help="监听端口 (默认: 25753)")
    parser.add_argument("--upstream", default="https://go.penguin.ooo/api/v1", help="上游接口基础地址")
    parser.add_argument("--root", default=os.path.dirname(os.path.abspath(__file__)), help="静态根目录")
    parser.add_argument("--model", default="gemini-3.8-flash", help="缺省补充模型名称")
    parser.add_argument("--open", action="store_true", help="启动后使用浏览器自动打开首页")

    args = parser.parse_args()

    CONFIG["host"] = args.host
    CONFIG["port"] = args.port
    CONFIG["upstream"] = args.upstream.rstrip("/")
    CONFIG["root"] = os.path.realpath(args.root)
    CONFIG["model"] = args.model
    CONFIG["upstream_host"] = urllib.parse.urlsplit(CONFIG["upstream"]).netloc

    try:
        server = ThreadingHTTPServer((CONFIG["host"], CONFIG["port"]), WorkbenchHandler)
    except OSError as e:
        if e.errno in (48, 98, 10048):
            sys.stderr.write(f"【错误】端口 {CONFIG['port']} 已被占用，请先关闭占用进程或使用其他端口。\n")
        else:
            sys.stderr.write(f"【错误】服务启动失败: {e}\n")
        sys.exit(1)

    url = f"http://{CONFIG['host']}:{CONFIG['port']}/"
    print(f"本地服务已启动: {url}")
    print(f"AI 接口 /v1 → {CONFIG['upstream']}")
    print("提示：服务不保存任何密钥；可设置环境变量 PENGUIN_GO_KEY，或在页面设置里填写。")
    print("按 Ctrl+C 停止服务。")

    if args.open:
        threading.Timer(0.3, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在停止服务...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
