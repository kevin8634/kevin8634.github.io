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


# ===== v9.1 项目写入接口（Gemini 生成，审核拼接）=====

import os
import re
import json
import time
import shutil
import tempfile
import threading
import contextlib
import urllib.parse
from datetime import datetime

try:
    import fcntl
except ImportError:
    fcntl = None

try:
    import msvcrt
except ImportError:
    msvcrt = None

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,47}$")
RESERVED_SLUGS = frozenset(["zuanmu", "new", "_trash", "projects"])
FIXED_ZUANMU_ITEM = {
    "id": "zuanmu",
    "name": "福建钻木 · 研发流程 AI 化（模拟）",
    "open": True
}

_PROJ_THREAD_LOCK = threading.Lock()

FORBIDDEN_KEY_KEYWORDS = (
    "price", "amount", "money", "fee", "cost", "budget",
    "金额", "价格", "报价", "费用"
)
MONEY_TEXT_RE = re.compile(r"[¥￥]\s*\d|\d[\d,]*\s*(万元|元)(?![器件素信数])|\d{1,3}(,\d{3})+")

ID_STAGE_RE = re.compile(r"^S[0-9]{1,2}$")
ID_GATE_RE = re.compile(r"^G[0-9]{1,2}$")
ID_AGENT_RE = re.compile(r"^[A-Z][A-Z0-9]{0,4}$")
ID_DOC_RE = re.compile(r"^[A-Z][A-Z0-9]{0,5}-[0-9]{2,3}$")
ID_TASK_RE = re.compile(r"^T[0-9]{1,3}$")


def proj_dir():
    return os.path.join(CONFIG["root"], "projects")


def get_safe_project_dir(slug):
    if not isinstance(slug, str) or not SLUG_RE.match(slug) or slug in RESERVED_SLUGS:
        return None
    base = os.path.realpath(proj_dir())
    target = os.path.realpath(os.path.join(base, slug))
    if os.path.commonpath([base, target]) == base and target != base:
        return target
    return None


@contextlib.contextmanager
def projects_lock():
    with _PROJ_THREAD_LOCK:
        base_dir = proj_dir()
        os.makedirs(base_dir, exist_ok=True)
        lock_file_path = os.path.join(base_dir, ".lock")
        fd = os.open(lock_file_path, os.O_CREAT | os.O_RDWR, 0o666)
        try:
            if fcntl:
                fcntl.flock(fd, fcntl.LOCK_EX)
            elif msvcrt:
                msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
            yield
        finally:
            try:
                if fcntl:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                elif msvcrt:
                    try:
                        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                    except OSError:
                        pass
            finally:
                os.close(fd)


def atomic_write_json(path, data):
    dir_name = os.path.dirname(path)
    os.makedirs(dir_name, exist_ok=True)
    tf = tempfile.NamedTemporaryFile("w", dir=dir_name, delete=False, encoding="utf-8")
    tmp_path = tf.name
    try:
        json.dump(data, tf, ensure_ascii=False, indent=1)
        tf.flush()
        os.fsync(tf.fileno())
        tf.close()
        os.replace(tmp_path, path)
    except Exception:
        tf.close()
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def load_index():
    index_path = os.path.join(CONFIG["root"], "projects.json")
    items = []
    if os.path.isfile(index_path):
        try:
            with open(index_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    items = data
        except Exception:
            items = []

    result = []
    found_zuanmu = False
    for item in items:
        if isinstance(item, dict) and item.get("id") == "zuanmu":
            result.append(FIXED_ZUANMU_ITEM)
            found_zuanmu = True
            break
    if not found_zuanmu:
        result.append(FIXED_ZUANMU_ITEM)

    for item in items:
        if isinstance(item, dict) and item.get("id") != "zuanmu":
            result.append(item)
    return result


def save_index(items):
    index_path = os.path.join(CONFIG["root"], "projects.json")
    result = [FIXED_ZUANMU_ITEM]
    for item in items:
        if isinstance(item, dict) and item.get("id") != "zuanmu":
            result.append(item)
    atomic_write_json(index_path, result)


def build_index_entry(proj):
    slug = proj["slug"]
    summary = proj.get("summary", "")
    sub = summary[:40]

    stages = proj.get("stages", [])
    current_stage_id = ""
    completed_stages = 0
    total_stages = len(stages)
    for s in stages:
        if s.get("status") == "完成":
            completed_stages += 1
        elif not current_stage_id:
            current_stage_id = s.get("id", "")
    if not current_stage_id and stages:
        current_stage_id = stages[-1].get("id", "")

    docs = proj.get("docs", [])
    total_docs = len(docs)
    done_docs = sum(1 for d in docs if d.get("status") == "已出")
    docs_str = f"{done_docs}/{total_docs}"
    status_str = f"关口 {completed_stages}/{total_stages}"

    return {
        "id": slug,
        "name": proj.get("name", ""),
        "sub": sub,
        "type": proj.get("type", ""),
        "stage": current_stage_id,
        "docs": docs_str,
        "status": status_str,
        "open": True,
        "client_visible": bool(proj.get("client_visible", False)),
        "example": bool(proj.get("example", False)),
        "href": f"project.html?p={slug}",
        "created_at": proj.get("created_at", "")
    }


def validate_project(obj):
    errs = []
    if not isinstance(obj, dict):
        return ["根节点必须为对象"]

    try:
        raw_bytes = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        if len(raw_bytes) > 262144:
            errs.append("方案序列化后大小超过 256KB 限制")
    except Exception:
        errs.append("对象无法序列化为 JSON")
        return errs

    def check_prohibited(val, path=""):
        if isinstance(val, dict):
            for k, v in val.items():
                k_lower = k.lower()
                for fk in FORBIDDEN_KEY_KEYWORDS:
                    if fk in k_lower:
                        errs.append(f"字段「{path + '.' + k if path else k}」含有违禁金额关键词「{fk}」")
                check_prohibited(v, f"{path}.{k}" if path else k)
        elif isinstance(val, list):
            for idx, item in enumerate(val):
                check_prohibited(item, f"{path}[{idx}]")
        elif isinstance(val, str):
            if MONEY_TEXT_RE.search(val):
                errs.append(f"字段「{path}」包含金额文本")

    check_prohibited(obj)

    allowed_top = {
        "schema", "id", "slug", "name", "summary", "type",
        "client_visible", "example", "inferred", "created_at",
        "stages", "docs", "agents", "links", "tasks"
    }
    extra_top = set(obj.keys()) - allowed_top
    if extra_top:
        errs.append(f"根节点包含不允许的多余字段: {list(extra_top)}")

    req_fields = ["schema", "id", "slug", "name", "summary", "type", "client_visible", "stages", "docs", "agents", "tasks"]
    for rf in req_fields:
        if rf not in obj:
            errs.append(f"缺少必填字段: {rf}")

    if obj.get("schema") != "v9.project/1":
        errs.append("schema 必须固定为 'v9.project/1'")

    slug_val = obj.get("slug")
    id_val = obj.get("id")
    if not isinstance(slug_val, str) or not SLUG_RE.match(slug_val):
        errs.append("slug 格式不符合规范")
    elif slug_val in RESERVED_SLUGS:
        errs.append(f"slug 使用了保留名称: {slug_val}")

    if not isinstance(id_val, str) or not SLUG_RE.match(id_val):
        errs.append("id 格式不符合规范")
    if slug_val and id_val and slug_val != id_val:
        errs.append("slug 与 id 必须相同")

    name_val = obj.get("name")
    if not isinstance(name_val, str) or len(name_val) < 2 or len(name_val) > 60:
        errs.append("name 长度必须在 2 到 60 之间")

    summary_val = obj.get("summary")
    if not isinstance(summary_val, str) or len(summary_val) > 400:
        errs.append("summary 长度不能超过 400")

    type_val = obj.get("type")
    if not isinstance(type_val, str) or len(type_val) > 30:
        errs.append("type 长度不能超过 30")

    if not isinstance(obj.get("client_visible"), bool):
        errs.append("client_visible 必须为布尔值")

    if "example" in obj and not isinstance(obj["example"], bool):
        errs.append("example 必须为布尔值")

    if "created_at" in obj and (not isinstance(obj["created_at"], str) or len(obj["created_at"]) > 40):
        errs.append("created_at 必须为不超过 40 字符的字符串")

    if "inferred" in obj:
        inf = obj["inferred"]
        if not isinstance(inf, list) or len(inf) > 40:
            errs.append("inferred 必须为列表且最多 40 项")
        else:
            for idx, item in enumerate(inf):
                if not isinstance(item, str) or len(item) > 120:
                    errs.append(f"inferred[{idx}] 必须为不超过 120 字符的字符串")

    valid_stage_ids = set()
    valid_gate_ids = set()
    valid_agent_ids = set()

    stages = obj.get("stages")
    if not isinstance(stages, list) or len(stages) < 1 or len(stages) > 12:
        errs.append("stages 必须是长度在 1 到 12 之间的列表")
    else:
        stage_ids_seen = set()
        for idx, s in enumerate(stages):
            if not isinstance(s, dict):
                errs.append(f"stages[{idx}] 必须是对象")
                continue
            extra_s = set(s.keys()) - {"id", "name", "gate", "status"}
            if extra_s:
                errs.append(f"stages[{idx}] 包含多余字段: {list(extra_s)}")
            for f in ["id", "name", "gate", "status"]:
                if f not in s:
                    errs.append(f"stages[{idx}] 缺少必填字段: {f}")

            s_id = s.get("id")
            if not isinstance(s_id, str) or not ID_STAGE_RE.match(s_id):
                errs.append(f"stages[{idx}].id 格式不合规")
            elif s_id in stage_ids_seen:
                errs.append(f"stages[{idx}].id 重复: {s_id}")
            else:
                stage_ids_seen.add(s_id)
                valid_stage_ids.add(s_id)

            s_name = s.get("name")
            if not isinstance(s_name, str) or len(s_name) < 1 or len(s_name) > 40:
                errs.append(f"stages[{idx}].name 长度须在 1 到 40 之间")

            s_status = s.get("status")
            if s_status not in ["待开始", "进行中", "完成"]:
                errs.append(f"stages[{idx}].status 取值无效")

            gate = s.get("gate")
            if not isinstance(gate, dict):
                errs.append(f"stages[{idx}].gate 必须是对象")
            else:
                extra_g = set(gate.keys()) - {"id", "name"}
                if extra_g:
                    errs.append(f"stages[{idx}].gate 包含多余字段: {list(extra_g)}")
                g_id = gate.get("id")
                if not isinstance(g_id, str) or not ID_GATE_RE.match(g_id):
                    errs.append(f"stages[{idx}].gate.id 格式不合规")
                else:
                    valid_gate_ids.add(g_id)
                g_name = gate.get("name")
                if not isinstance(g_name, str) or len(g_name) > 80:
                    errs.append(f"stages[{idx}].gate.name 长度不能超过 80")

    docs = obj.get("docs")
    if not isinstance(docs, list) or len(docs) > 200:
        errs.append("docs 必须是长度不超过 200 的列表")
    else:
        doc_ids_seen = set()
        for idx, d in enumerate(docs):
            if not isinstance(d, dict):
                errs.append(f"docs[{idx}] 必须是对象")
                continue
            extra_d = set(d.keys()) - {"id", "name", "stage", "audience", "status", "inferred"}
            if extra_d:
                errs.append(f"docs[{idx}] 包含多余字段: {list(extra_d)}")
            for f in ["id", "name", "stage", "audience"]:
                if f not in d:
                    errs.append(f"docs[{idx}] 缺少必填字段: {f}")

            d_id = d.get("id")
            if not isinstance(d_id, str) or not ID_DOC_RE.match(d_id):
                errs.append(f"docs[{idx}].id 格式不合规")
            elif d_id in doc_ids_seen:
                errs.append(f"docs[{idx}].id 重复: {d_id}")
            else:
                doc_ids_seen.add(d_id)

            d_name = d.get("name")
            if not isinstance(d_name, str) or len(d_name) < 1 or len(d_name) > 60:
                errs.append(f"docs[{idx}].name 长度须在 1 到 60 之间")

            d_stage = d.get("stage")
            if d_stage not in valid_stage_ids:
                errs.append(f"docs[{idx}].stage 引用了不存在的 stage id: {d_stage}")

            if d.get("audience") not in ["client", "internal"]:
                errs.append(f"docs[{idx}].audience 取值无效")

            if "status" in d and d["status"] not in ["待出", "已出"]:
                errs.append(f"docs[{idx}].status 取值无效")

            if "inferred" in d and not isinstance(d["inferred"], bool):
                errs.append(f"docs[{idx}].inferred 必须为布尔值")

    agents = obj.get("agents")
    if not isinstance(agents, list) or len(agents) > 40:
        errs.append("agents 必须是长度不超过 40 的列表")
    else:
        agent_ids_seen = set()
        for idx, a in enumerate(agents):
            if not isinstance(a, dict):
                errs.append(f"agents[{idx}] 必须是对象")
                continue
            extra_a = set(a.keys()) - {"id", "name", "role", "stage", "inferred"}
            if extra_a:
                errs.append(f"agents[{idx}] 包含多余字段: {list(extra_a)}")
            for f in ["id", "name"]:
                if f not in a:
                    errs.append(f"agents[{idx}] 缺少必填字段: {f}")

            a_id = a.get("id")
            if not isinstance(a_id, str) or not ID_AGENT_RE.match(a_id):
                errs.append(f"agents[{idx}].id 格式不合规")
            elif a_id in agent_ids_seen:
                errs.append(f"agents[{idx}].id 重复: {a_id}")
            else:
                agent_ids_seen.add(a_id)
                valid_agent_ids.add(a_id)

            a_name = a.get("name")
            if not isinstance(a_name, str) or len(a_name) > 40:
                errs.append(f"agents[{idx}].name 长度不能超过 40")

            if "role" in a and (not isinstance(a["role"], str) or len(a["role"]) > 80):
                errs.append(f"agents[{idx}].role 长度不能超过 80")

            if "stage" in a and a["stage"] not in valid_stage_ids:
                errs.append(f"agents[{idx}].stage 引用了不存在的 stage id: {a['stage']}")

            if "inferred" in a and not isinstance(a["inferred"], bool):
                errs.append(f"agents[{idx}].inferred 必须为布尔值")

    if "links" in obj:
        links = obj["links"]
        if not isinstance(links, list) or len(links) > 120:
            errs.append("links 必须是长度不超过 120 的列表")
        else:
            all_valid_nodes = valid_stage_ids | valid_gate_ids | valid_agent_ids
            for idx, link in enumerate(links):
                if not isinstance(link, list) or len(link) != 2:
                    errs.append(f"links[{idx}] 必须是包含 2 个端点的数组")
                    continue
                for p_idx, endpoint in enumerate(link):
                    if not isinstance(endpoint, str) or len(endpoint) > 12:
                        errs.append(f"links[{idx}][{p_idx}] 格式不合规")
                    elif endpoint not in all_valid_nodes:
                        errs.append(f"links[{idx}] 引用的节点不存在: {endpoint}")

    tasks = obj.get("tasks")
    if not isinstance(tasks, list) or len(tasks) > 100:
        errs.append("tasks 必须是长度不超过 100 的列表")
    else:
        task_ids_seen = set()
        for idx, t in enumerate(tasks):
            if not isinstance(t, dict):
                errs.append(f"tasks[{idx}] 必须是对象")
                continue
            extra_t = set(t.keys()) - {"id", "title", "stage", "col", "owner", "inferred"}
            if extra_t:
                errs.append(f"tasks[{idx}] 包含多余字段: {list(extra_t)}")
            for f in ["id", "title", "stage", "col"]:
                if f not in t:
                    errs.append(f"tasks[{idx}] 缺少必填字段: {f}")

            t_id = t.get("id")
            if not isinstance(t_id, str) or not ID_TASK_RE.match(t_id):
                errs.append(f"tasks[{idx}].id 格式不合规")
            elif t_id in task_ids_seen:
                errs.append(f"tasks[{idx}].id 重复: {t_id}")
            else:
                task_ids_seen.add(t_id)

            t_title = t.get("title")
            if not isinstance(t_title, str) or len(t_title) < 1 or len(t_title) > 80:
                errs.append(f"tasks[{idx}].title 长度须在 1 到 80 之间")

            t_stage = t.get("stage")
            if t_stage not in valid_stage_ids:
                errs.append(f"tasks[{idx}].stage 引用了不存在的 stage id: {t_stage}")

            if t.get("col") not in ["待办", "进行中", "完成"]:
                errs.append(f"tasks[{idx}].col 取值无效")

            if "owner" in t and (not isinstance(t["owner"], str) or len(t["owner"]) > 20):
                errs.append(f"tasks[{idx}].owner 长度不能超过 20")

            if "inferred" in t and not isinstance(t["inferred"], bool):
                errs.append(f"tasks[{idx}].inferred 必须为布尔值")

    return errs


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
                "version": "9.1",
                "upstream_host": CONFIG["upstream_host"],
            }
            self._send_json(200, data)
            return

        if path == "/api/projects":   # [I5c] v9.1
            self._api_projects_get(parsed.query)
            return
        if path.startswith("/api/projects/"):
            self._api_project_get(urllib.parse.unquote(path[len("/api/projects/"):]), parsed.query)
            return
        if False:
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

        if path == "/api/projects":   # [I5d] v9.1
            self._api_projects_post(parsed.query)
            return

        if path == "/v1/stream":
            self._proxy_post_stream()
            return

        self._send_json(404, {"error": "未找到请求的接口"})

    def do_PUT(self):
        if urllib.parse.urlsplit(self.path).path == "/api/projects":
            self._send_json(405, {"error": "请用 POST（?overwrite=1 覆盖）"})
        else:
            self._send_json(404, {"error": "Not Found"})

    def do_DELETE(self):   # [I5e] v9.1
        sp = urllib.parse.urlsplit(self.path)
        if sp.path.startswith("/api/projects/"):
            self._api_projects_delete(urllib.parse.unquote(sp.path[len("/api/projects/"):]), sp.query)
        else:
            self._send_json(404, {"error": "Not Found"})

    # ===== v9.1 项目接口方法（Gemini 生成）=====
    def _is_local_write(self):
        client_ip = self.client_address[0]
        if client_ip not in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
            return False, "只允许本地回环地址访问"

        header_workbench = self.headers.get("X-Workbench")
        if header_workbench != "v9":
            return False, "请求头 X-Workbench 缺失或不匹配"

        origin = self.headers.get("Origin")
        if origin is not None:
            port = CONFIG.get("port")
            allowed_origins = [f"http://127.0.0.1:{port}", f"http://localhost:{port}"]
            if origin not in allowed_origins:
                return False, "跨域 Origin 不在白名单内"

        return True, ""

    def _api_projects_get(self, query):
        parsed = urllib.parse.parse_qs(query)
        is_client_mode = parsed.get("v", [""])[0] == "client"
        items = load_index()
        if is_client_mode:
            items = [item for item in items if item.get("id") == "zuanmu" or item.get("client_visible") is True]
        self._send_json(200, items)

    def _api_project_get(self, slug, query=""):
        if not isinstance(slug, str) or not SLUG_RE.match(slug):
            self._send_json(400, {"error": "项目标识格式无效"})
            return

        if slug == "zuanmu":
            proj_path = os.path.join(proj_dir(), "zuanmu", "project.json")
        else:
            safe_dir = get_safe_project_dir(slug)
            if not safe_dir:
                self._send_json(404, {"error": "项目不存在"})
                return
            proj_path = os.path.join(safe_dir, "project.json")

        if not os.path.isfile(proj_path):
            self._send_json(404, {"error": "项目不存在"})
            return

        try:
            with open(proj_path, "r", encoding="utf-8") as f:
                proj_data = json.load(f)
        except Exception:
            self._send_json(500, {"error": "读取项目文件失败"})
            return

        parsed = urllib.parse.parse_qs(query)
        is_client_mode = parsed.get("v", [""])[0] == "client"
        if is_client_mode:
            if slug != "zuanmu" and not proj_data.get("client_visible"):
                self._send_json(404, {"error": "项目不存在"})
                return
            if "docs" in proj_data and isinstance(proj_data["docs"], list):
                proj_data["docs"] = [d for d in proj_data["docs"] if isinstance(d, dict) and d.get("audience") == "client"]

        self._send_json(200, proj_data)

    def _api_projects_post(self, query):
        ok, reason = self._is_local_write()
        if not ok:
            self._send_json(403, {"error": f"写入拒绝: {reason}"})
            return

        ct = self.headers.get("Content-Type", "")
        if "application/json" not in ct:
            self._send_json(400, {"error": "Content-Type 必须包含 application/json"})
            return

        cl = self.headers.get("Content-Length")
        if cl is None:
            self._send_json(411, {"error": "缺少 Content-Length 请求头"})
            return

        try:
            length = int(cl)
        except ValueError:
            self._send_json(400, {"error": "Content-Length 无效"})
            return

        if length > 262144:
            self._send_json(413, {"error": "请求体大小超过 256KB 限制"})
            return

        try:
            raw_body = self.rfile.read(length)
            data = json.loads(raw_body.decode("utf-8"))
        except Exception:
            self._send_json(400, {"error": "JSON 解析失败"})
            return

        errs = validate_project(data)
        if errs:
            self._send_json(422, {"error": "方案校验未通过", "details": errs})
            return

        slug = data["slug"]
        parsed = urllib.parse.parse_qs(query)
        overwrite = parsed.get("overwrite", ["0"])[0] == "1"

        target_dir = get_safe_project_dir(slug)
        if not target_dir:
            self._send_json(400, {"error": "项目标识不合法或使用了保留名称"})
            return

        with projects_lock():
            if os.path.exists(target_dir):
                if not overwrite:
                    self._send_json(409, {"error": "项目已存在", "slug": slug})
                    return
                now_tag = datetime.now().strftime("%Y%m%d-%H%M%S")
                trash_base = os.path.join(proj_dir(), "_trash")
                os.makedirs(trash_base, exist_ok=True)
                trash_dest = os.path.join(trash_base, f"{slug}-{now_tag}")
                try:
                    shutil.move(target_dir, trash_dest)
                except Exception:
                    self._send_json(500, {"error": "归档旧项目失败"})
                    return

            data["created_at"] = datetime.now().isoformat(timespec="seconds")
            os.makedirs(target_dir, exist_ok=True)
            proj_file = os.path.join(target_dir, "project.json")
            try:
                atomic_write_json(proj_file, data)
            except Exception:
                self._send_json(500, {"error": "项目文件写入失败"})
                return

            new_entry = build_index_entry(data)
            idx_items = load_index()
            replaced = False
            for i, it in enumerate(idx_items):
                if it.get("id") == slug:
                    idx_items[i] = new_entry
                    replaced = True
                    break
            if not replaced:
                idx_items.append(new_entry)

            try:
                save_index(idx_items)
            except Exception:
                self._send_json(500, {"error": "索引更新失败"})
                return

        self._send_json(201, {"ok": True, "slug": slug, "href": f"project.html?p={slug}"})

    def _api_projects_delete(self, slug, query):
        ok, reason = self._is_local_write()
        if not ok:
            self._send_json(403, {"error": f"写入拒绝: {reason}"})
            return

        if not isinstance(slug, str) or not SLUG_RE.match(slug):
            self._send_json(400, {"error": "项目标识格式无效"})
            return

        if slug == "zuanmu":
            self._send_json(403, {"error": "固定项目不可删除"})
            return

        if slug in RESERVED_SLUGS:
            self._send_json(400, {"error": "不能删除保留路径"})
            return

        parsed = urllib.parse.parse_qs(query)
        confirm_val = parsed.get("confirm", [""])[0]
        if confirm_val != slug:
            self._send_json(428, {"error": "需要二次确认"})
            return

        target_dir = get_safe_project_dir(slug)
        if not target_dir or not os.path.exists(target_dir):
            self._send_json(404, {"error": "项目不存在"})
            return

        with projects_lock():
            if not os.path.exists(target_dir):
                self._send_json(404, {"error": "项目不存在"})
                return

            now_tag = datetime.now().strftime("%Y%m%d-%H%M%S")
            trash_base = os.path.join(proj_dir(), "_trash")
            os.makedirs(trash_base, exist_ok=True)
            rel_trash = os.path.join("projects", "_trash", f"{slug}-{now_tag}")
            trash_dest = os.path.join(trash_base, f"{slug}-{now_tag}")

            try:
                shutil.move(target_dir, trash_dest)
            except Exception:
                self._send_json(500, {"error": "移入回收区失败"})
                return

            idx_items = load_index()
            idx_items = [it for it in idx_items if it.get("id") != slug]
            try:
                save_index(idx_items)
            except Exception:
                self._send_json(500, {"error": "更新索引失败"})
                return

        self._send_json(200, {"ok": True, "trash": rel_trash})

    def _static_blocked(self, parts):
        if not parts:
            return False
        if parts[0] == "projects":
            if len(parts) > 1 and parts[1].startswith("_"):
                return True
            if parts[-1] == ".lock":
                return True
        return False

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
        if self._static_blocked(parts):   # [I5g] 回收区不对外
            self._send_json(403, {"error": "禁止访问"})
            return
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
