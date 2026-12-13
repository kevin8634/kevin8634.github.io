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

# [I10] v9.3 网页版来源（对话/模型接口白名单）
ALLOWED_ORIGINS_STATIC = ("https://kevin8634.github.io",)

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


# ===== v9.4 知识库检索 + 多 Agent 并行（Gemini 生成，I12 拼接）=====
import collections
import concurrent.futures
import json
import math
import os
import queue
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

_KB_RE_CODE = re.compile(r"(?<![A-Za-z0-9])([a-zA-Z]{2}-\d{2})(?![0-9])")   # [审核 F69] 中文紧挨编号时 \b 不成立
_KB_RE_WORD = re.compile(r"[a-zA-Z0-9]{2,}")
_KB_RE_CJK = re.compile(r"[\u4e00-\u9fa5]+")


def kb_tokens(text):
    if not text:
        return []
    res = []
    text_lower = text.lower()
    for m in _KB_RE_CODE.findall(text_lower):
        res.append(m)
    for m in _KB_RE_WORD.finditer(text_lower):
        res.append(m.group(0))
    for cjk in _KB_RE_CJK.findall(text_lower):
        n = len(cjk)
        if n == 1:
            res.append(cjk)
        else:
            for i in range(n - 1):
                res.append(cjk[i : i + 2])
    return res


class KBIndex:
    def __init__(self, path):
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        self.mode = raw.get("mode", "")
        self.built = raw.get("built", "")
        self._docs = raw.get("docs", {})
        self._chunks = raw.get("chunks", [])
        self.n_docs = len(self._docs)
        self.n_chunks = len(self._chunks)

        self._k1 = 1.4
        self._b = 0.72

        self._chunk_lens = []
        self._chunk_tfs = []
        df_counter = collections.Counter()

        for c in self._chunks:
            doc_id = c.get("doc", "")
            d_meta = self._docs.get(doc_id, {})
            title = d_meta.get("title", "")
            src = c.get("src", "")
            text = c.get("text", "")
            tokens = kb_tokens(f"{title} {src} {text}")
            self._chunk_lens.append(len(tokens))
            tf = collections.Counter(tokens)
            self._chunk_tfs.append(tf)
            for tok in tf:
                df_counter[tok] += 1

        total_tokens = sum(self._chunk_lens)
        self._avgdl = total_tokens / self.n_chunks if self.n_chunks > 0 else 1.0

        self._idf = {}
        for tok, df in df_counter.items():
            self._idf[tok] = math.log(
                1.0 + (self.n_chunks - df + 0.5) / (df + 0.5)
            )

    def search(self, query, k=5):
        q_tokens = kb_tokens(query)
        if not q_tokens:
            return []
        q_codes = set(_KB_RE_CODE.findall(query.lower()))

        best_by_doc = {}

        for idx, tf in enumerate(self._chunk_tfs):
            score = 0.0
            doc_len = self._chunk_lens[idx]
            denom_len = 1.0 - self._b + self._b * (doc_len / self._avgdl)
            for tok in q_tokens:
                freq = tf.get(tok, 0)
                if freq == 0:
                    continue
                idf = self._idf.get(tok, 0.0)
                nom = freq * (self._k1 + 1.0)
                denom = freq + self._k1 * denom_len
                score += idf * (nom / denom)

            chunk_obj = self._chunks[idx]
            doc_id = chunk_obj.get("doc", "")
            if doc_id.lower() in q_codes:
                score = score * 1.8 + 2.0

            if score <= 0:
                continue

            cur = best_by_doc.get(doc_id)
            if cur is None or score > cur["score"]:
                best_by_doc[doc_id] = {
                    "score": score,
                    "chunk_idx": idx,
                    "chunk": chunk_obj,
                }

        sorted_docs = sorted(
            best_by_doc.items(), key=lambda x: x[1]["score"], reverse=True
        )[:k]

        hits = []
        for doc_id, info in sorted_docs:
            d_meta = self._docs.get(doc_id, {})
            c_data = info["chunk"]
            text = c_data.get("text", "")
            hits.append(
                {
                    "id": doc_id,
                    "title": d_meta.get("title", ""),
                    "wall": d_meta.get("wall", False),
                    "stage": d_meta.get("stage", ""),
                    "score": round(info["score"], 3),
                    "chunk": info["chunk_idx"],
                    "src": c_data.get("src", ""),
                    "snippet": text[:220],
                }
            )
        return hits

    def doc(self, doc_id):
        d_meta = self._docs.get(doc_id)
        if not d_meta:
            return None
        c_list = []
        for i, c in enumerate(self._chunks):
            if c.get("doc") == doc_id:
                c_list.append(
                    {
                        "i": i,
                        "kind": c.get("kind", ""),
                        "src": c.get("src", ""),
                        "text": c.get("text", ""),
                    }
                )
        return {
            "id": doc_id,
            "title": d_meta.get("title", ""),
            "stage": d_meta.get("stage", ""),
            "wall": d_meta.get("wall", False),
            "chunks": c_list,
        }


_KB_CACHE = {}
_KB_LOCK = threading.Lock()


def kb_get(mode):
    norm_mode = "internal" if mode in ("internal", "full") else "client"
    dirs = []
    if "root" in CONFIG and CONFIG["root"]:
        dirs.append(os.path.join(CONFIG["root"], "kb"))
    script_dir = os.path.dirname(os.path.abspath(__file__))
    dirs.append(os.path.join(script_dir, "kb"))

    candidates = []
    if norm_mode == "internal":
        candidates = ["kb_index_full.json", "kb_index_client.json"]
    else:
        candidates = ["kb_index_client.json"]

    chosen_path = None
    for cand in candidates:
        for d in dirs:
            p = os.path.join(d, cand)
            if os.path.isfile(p):
                chosen_path = p
                break
        if chosen_path:
            break

    if not chosen_path:
        return None

    try:
        mtime = os.path.getmtime(chosen_path)
    except OSError:
        return None

    with _KB_LOCK:
        cached = _KB_CACHE.get(chosen_path)
        if cached and cached[0] == mtime:
            return cached[1]
        try:
            idx = KBIndex(chosen_path)
            _KB_CACHE[chosen_path] = (mtime, idx)
            return idx
        except Exception:
            return None


def kb_snips_text(hits):
    if not hits:
        return "（无检索结果）"
    lines = []
    for h in hits:
        lines.append(f"[{h['id']}] {h['title']}：{h['snippet']}")
    return "\n".join(lines)


AGENT_ROLES = [
    {
        "id": "R1",
        "name": "查资料",
        "desc": "只依据检索片段摘录直接相关事实并标出处编号",
        "prompt": (
            "【角色：查资料】\n"
            "说明：只依据给出的材料，不编造；简体中文；不写金额与人名。\n"
            "任务：只依据【检索片段】摘出与问题直接相关的事实，每条句末用方括号标出处编号如 [GV-02]，最多 6 条，每条 ≤40 字；片段里没有的写「检索片段未覆盖」。\n"
            "总字数要求：≤220 字。\n\n"
            "【背景】\n{ctx}\n\n"
            "【检索片段】\n{snips}\n\n"
            "【问题】\n{q}"
        ),
    },
    {
        "id": "R2",
        "name": "起草",
        "desc": "依据背景与检索片段直接起草回答要点",
        "prompt": (
            "【角色：起草】\n"
            "说明：只依据给出的材料，不编造；简体中文；不写金额与人名。\n"
            "任务：依据【背景】与【检索片段】直接起草回答要点，3–5 条，每条 ≤50 字，引用时标 [编号]。\n"
            "总字数要求：≤220 字。\n\n"
            "【背景】\n{ctx}\n\n"
            "【检索片段】\n{snips}\n\n"
            "【问题】\n{q}"
        ),
    },
    {
        "id": "R3",
        "name": "自检",
        "desc": "对照阶段关口文档状态检查事实冲突或过期",
        "prompt": (
            "【角色：自检】\n"
            "说明：只依据给出的材料，不编造；简体中文；不写金额与人名。\n"
            "任务：对照【背景】里的阶段、关口、文档状态，检查问题涉及的事实有没有冲突或过期，列出 ≤4 条，每条 ≤40 字；没有问题就写「未发现冲突」。\n"
            "总字数要求：≤220 字。\n\n"
            "【背景】\n{ctx}\n\n"
            "【检索片段】\n{snips}\n\n"
            "【问题】\n{q}"
        ),
    },
    {
        "id": "R4",
        "name": "审核",
        "desc": "对外口径与保密审查，规范推断与敏感信息",
        "prompt": (
            "【角色：审核】\n"
            "说明：只依据给出的材料，不编造；简体中文；不写金额与人名。\n"
            "任务：从对外口径与保密看：不得出现金额、人名、内部文件；推断必须标「推断」；列出回答时要注意的 ≤4 条，每条 ≤40 字。\n"
            "总字数要求：≤220 字。\n\n"
            "【背景】\n{ctx}\n\n"
            "【检索片段】\n{snips}\n\n"
            "【问题】\n{q}"
        ),
    },
]


def build_synth_prompt(q, ctx, snips, agent_results):
    res_blocks = []
    for r in agent_results:
        content = r["text"] if r["ok"] else "（该角色失败）"
        res_blocks.append(f"### {r['name']}（{r['id']}）意见：\n{content}")
    roles_text = "\n\n".join(res_blocks)

    return (
        "【综合任务】\n"
        "请综合背景、检索片段以及各角色意见，对用户问题给出最终回答。\n"
        "要求：\n"
        "1. 简体中文，分点陈述（≤6 点），先结论后依据；\n"
        "2. 引用只用检索片段里出现过的编号并写成 [编号]；\n"
        "3. 推断内容必须明确标注「推断」；\n"
        "4. 绝不写金额、人名；\n"
        "5. 总字数 ≤350 字。\n\n"
        f"【问题】\n{q}\n\n"
        f"【背景】\n{ctx}\n\n"
        f"【检索片段】\n{snips}\n\n"
        f"【各角色输出】\n{roles_text}"
    )


MULTI_AGENT_SEMAPHORE = threading.Semaphore(1)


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

    # ===== v9.3 来源白名单与根路径（Gemini 生成，I10 拼接）=====
    def _origin_allowed(self) -> bool:
        """检查请求来源是否在白名单内。"""
        origin = self.headers.get("Origin")
        if origin is None:
            return True
        if origin == "null":
            return True

        normalized = origin.rstrip("/")
        parts = normalized.split("://", 1)
        if len(parts) == 2:
            scheme, rest = parts
            normalized = f"{scheme.lower()}://{rest.lower()}"
        else:
            normalized = normalized.lower()

        port = CONFIG.get("port", 25753)
        local_origins = {
            f"http://127.0.0.1:{port}",
            f"http://localhost:{port}",
        }

        static_origins = {o.rstrip("/").lower() for o in ALLOWED_ORIGINS_STATIC}
        return normalized in static_origins or normalized in local_origins

    def _send_cors_headers(self) -> None:
        """写出跨域相关响应头。"""
        origin = self.headers.get("Origin")
        if self._origin_allowed() or self.path.split("?", 1)[0] in ("/health", "/v1/health"):   # [审核 F63] /health 的 403 要能被页面读到
            if origin:
                self.send_header("Access-Control-Allow-Origin", origin)
            else:
                self.send_header("Access-Control-Allow-Origin", "*")

        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS, HEAD, PUT, DELETE")   # [审核 F63] 恢复原值
        self.send_header(
            "Access-Control-Allow-Headers",
            "Authorization, Content-Type, Accept, Range",
        )
        self.send_header(
            "Access-Control-Expose-Headers",
            "Content-Range, Accept-Ranges, Content-Length, Content-Type",   # [审核 F63]
        )
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Access-Control-Max-Age", "600")

    def do_OPTIONS(self) -> None:
        """处理预检请求。"""
        path = self.path.split("?", 1)[0]
        if path.startswith("/v1/") or path == "/health":
            if not self._origin_allowed():
                self.send_response(403)
                self.send_header("Content-Length", "0")
                self._send_cors_headers()
                self.end_headers()
                return

        self.send_response(204)
        self.send_header("Content-Length", "0")
        self._send_cors_headers()
        self.end_headers()

    def _guard_ai(self) -> bool:
        """保护服务接口免受未授权跨域访问。"""
        if not self._origin_allowed():
            try:   # [审核 F66] 读掉请求体并关闭连接
                n = int(self.headers.get("Content-Length") or 0)
                if 0 < n <= 1048576:
                    self.rfile.read(n)
            except Exception:
                pass
            self.close_connection = True
            origin = self.headers.get("Origin", "")
            self._send_json(403, {"error": "来源不在白名单内", "origin": origin})
            return False
        return True

    def _root_page(self, is_head: bool) -> None:
        """处理根路径访问，自动重定向至可用页面或输出提示页。"""
        import os

        root_dir = CONFIG.get("root", ".")
        candidates = (
            "hub9_fullperm.html",
            "hub9_internal.html",
            "hub9_client.html",
            "index.html",
        )

        for filename in candidates:
            if os.path.isfile(os.path.join(root_dir, filename)):
                self.send_response(302)
                self.send_header("Location", "/" + filename)
                self.send_header("Content-Length", "0")
                self._send_cors_headers()
                self.end_headers()
                return

        port = CONFIG.get("port", 25753)
        html_content = (
            "<!DOCTYPE html>\n"
            "<html lang=\"zh-CN\">\n"
            "<head>\n"
            "  <meta charset=\"UTF-8\">\n"
            "  <title>本地服务已运行</title>\n"
            "  <style>\n"
            "    body { font-family: -apple-system, BlinkMacSystemFont, \"Segoe UI\", Roboto, sans-serif; "
            "margin: 40px auto; max-width: 650px; line-height: 1.6; padding: 0 20px; color: #333; }\n"
            "    h1 { font-size: 1.5rem; margin-bottom: 1rem; }\n"
            "    p { margin: 0.8rem 0; }\n"
            "    a { color: #0969da; text-decoration: none; }\n"
            "    a:hover { text-decoration: underline; }\n"
            "    .footer { margin-top: 2rem; font-size: 0.85rem; color: #666; }\n"
            "  </style>\n"
            "</head>\n"
            "<body>\n"
            "  <h1>本地服务已运行</h1>\n"
            f"  <p>本机服务已启动（端口 {port}）。这个文件夹里没有工作台页面。</p>\n"
            "  <p>如果你在用网页版：回到 <a href=\"https://kevin8634.github.io/neural-workbench/\" target=\"_blank\">"
            "https://kevin8634.github.io/neural-workbench/</a> 解锁后，在对话框点「连接本机服务」。</p>\n"
            "  <p>如果你有完整的工作台文件：把 hub9_*.html 放到本文件夹后刷新本页。</p>\n"
            "  <p class=\"footer\">按 Ctrl+C 停止服务</p>\n"
            "</body>\n"
            "</html>"
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html_content)))
        self._send_cors_headers()
        self.end_headers()

        if not is_head:
            self.wfile.write(html_content)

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

        if path == "/":   # [I10] 根路径：跳转到工作台页面，或显示「本地服务已运行」说明页
            self._root_page(is_head)
            return

        if path in ("/health", "/v1/health") and not self._origin_allowed():   # [I10] 不在白名单的来源：可读的 403，页面据此提示
            self._send_json(403, {"ok": False, "error": "来源不在白名单内"})
            return

        if path in ("/health", "/v1/health"):
            data = {
                "ok": True,
                "service": "workbench_server",
                "version": "9.4",
                "kb": {"client": kb_get("client") is not None, "full": (kb_get("full") or None) is not None and kb_get("full").mode == "full"},   # [I12c] 只报告有没有索引，不含内容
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

        if path == "/v1/kbdoc":   # [I12b] v9.4 打开出处
            if not self._guard_ai():
                return
            self._api_kbdoc(parsed.query)
            return

        if path == "/v1/models":
            if not self._guard_ai():   # [I10] 来源白名单
                return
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
            if not self._guard_ai():   # [I10] 来源白名单
                return
            self._proxy_post_stream()
            return

        if path in ("/v1/retrieve", "/v1/multi"):   # [I12b] v9.4 检索 / 多 Agent（同一白名单）
            if not self._guard_ai():
                return
            if path == "/v1/retrieve":
                self._api_retrieve()
            else:
                self._api_multi()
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

    # ===== v9.4 检索 / 多 Agent 接口方法（Gemini 生成，I12 拼接）=====
    def _read_json_body(self, limit=262144):
        clen = self.headers.get("Content-Length")
        if clen is None:
            self._send_json(411, {"error": "缺少 Content-Length 头"})
            return None
        try:
            length = int(clen)
        except ValueError:
            self._send_json(400, {"error": "无效的 Content-Length"})
            return None
        if length > limit:
            self._send_json(413, {"error": "请求体过大"})
            return None
        try:
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))
        except Exception:
            self._send_json(400, {"error": "JSON 解析失败"})
            return None

    def _upstream_stream(self, prompt, model, cancel_event, on_delta):
        start_t = time.time()
        url = CONFIG.get("upstream", "").rstrip("/") + "/stream"
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content_items": [{"type": "text.done", "text": prompt}],
                }
            ],
        }
        data_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        }
        auth = self._get_auth_header()
        if auth:
            headers["Authorization"] = auth

        req = urllib.request.Request(
            url, data=data_bytes, headers=headers, method="POST"
        )
        full_text = []
        fallback_done = []
        usage_meta = None
        first_ms = None
        has_delta = False

        try:
            resp = urllib.request.urlopen(req, timeout=90)
        except urllib.error.HTTPError as e:
            return {
                "ok": False,
                "text": "",
                "usage": None,
                "first_ms": None,
                "ms": int((time.time() - start_t) * 1000),
                "error": f"上游 HTTP {e.code}",
            }
        except Exception as e:
            return {
                "ok": False,
                "text": "",
                "usage": None,
                "first_ms": None,
                "ms": int((time.time() - start_t) * 1000),
                "error": str(e),
            }

        try:
            while True:
                if cancel_event.is_set():
                    resp.close()
                    return {
                        "ok": False,
                        "text": "",
                        "usage": None,
                        "first_ms": first_ms,
                        "ms": int((time.time() - start_t) * 1000),
                        "error": "已取消",
                    }
                line = resp.readline()
                if not line:
                    break
                line_str = line.decode("utf-8", errors="replace").strip()
                if not line_str.startswith("data:"):
                    continue
                d = line_str[5:].strip()
                if not d:
                    continue
                if d == "[DONE]":
                    break
                try:
                    ev = json.loads(d)
                except Exception:
                    continue

                if "error" in ev:
                    resp.close()
                    return {
                        "ok": False,
                        "text": "".join(full_text),
                        "usage": usage_meta,
                        "first_ms": first_ms,
                        "ms": int((time.time() - start_t) * 1000),
                        "error": str(ev.get("error")),
                    }

                etype = ev.get("event_type")
                if etype == "delta":
                    for item in ev.get("content_items", []):
                        itype = item.get("type", "")
                        if "thinking" in itype:
                            continue
                        if itype == "text.delta":
                            t = item.get("text", "")
                            if t:
                                has_delta = True
                                if first_ms is None:
                                    first_ms = int(
                                        (time.time() - start_t) * 1000
                                    )
                                full_text.append(t)
                                if on_delta:
                                    on_delta(t)
                        elif itype == "text.done":
                            fallback_done.append(item.get("text", ""))
                elif etype == "stop":
                    usage_meta = ev.get("usage_metadata")
        except Exception as e:
            resp.close()
            return {
                "ok": False,
                "text": "".join(full_text),
                "usage": usage_meta,
                "first_ms": first_ms,
                "ms": int((time.time() - start_t) * 1000),
                "error": str(e),
            }
        finally:
            resp.close()

        final_text = "".join(full_text)
        if not has_delta and fallback_done:
            final_text = "".join(fallback_done)
            if first_ms is None:
                first_ms = int((time.time() - start_t) * 1000)
            if on_delta and final_text:
                on_delta(final_text)

        return {
            "ok": True,
            "text": final_text,
            "usage": usage_meta,
            "first_ms": first_ms,
            "ms": int((time.time() - start_t) * 1000),
            "error": None,
        }

    def _sse_begin(self):
        self.send_response(200)
        self._send_cors_headers()
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()

    def _sse_send(self, obj):
        try:
            line = "data: " + json.dumps(obj, ensure_ascii=False) + "\n\n"
            b = line.encode("utf-8")
            chunk = f"{len(b):X}\r\n".encode("latin-1") + b + b"\r\n"
            self.wfile.write(chunk)
            self.wfile.flush()
            return True
        except (BrokenPipeError, ConnectionResetError, OSError):
            return False

    def _sse_end(self):
        try:
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass

    def _api_retrieve(self):
        body = self._read_json_body()
        if body is None:
            return
        query = str(body.get("query", ""))[:500]
        mode = body.get("mode", "client")
        k = body.get("k", 5)
        try:
            k = max(1, min(8, int(k)))
        except (ValueError, TypeError):
            k = 5

        idx = kb_get(mode)
        if not idx:
            self._send_json(
                200,
                {
                    "ok": False,
                    "error": "本机没有知识库索引（需要本地包里的 kb 文件夹）",
                    "hits": [],
                },
            )
            return

        t0 = time.time()
        hits = idx.search(query, k=k)
        ms = round((time.time() - t0) * 1000, 1)

        self._send_json(
            200,
            {
                "ok": True,
                "mode": idx.mode,
                "index": {
                    "built": idx.built,
                    "docs": idx.n_docs,
                    "chunks": idx.n_chunks,
                },
                "ms": ms,
                "hits": hits,
            },
        )

    def _api_kbdoc(self, query_string):
        params = urllib.parse.parse_qs(query_string)
        doc_id = params.get("id", [""])[0]
        mode = params.get("mode", ["client"])[0]

        if not re.match(r"^[A-Z]{2}-\d{2}$", doc_id):
            self._send_json(400, {"error": "无效的文档编号格式"})
            return

        idx = kb_get(mode)
        if not idx:
            self._send_json(200, {"ok": False, "error": "本机没有知识库索引（需要本地包里的 kb 文件夹）"})   # [审核 F86]
            return

        d = idx.doc(doc_id)
        if not d:
            self._send_json(200, {"ok": False, "error": "本版索引里没有这篇文档"})   # [审核 F86]
            return

        self._send_json(200, {"ok": True, "doc": d})

    def _api_multi(self):
        body = self._read_json_body()
        if body is None:
            return

        q = str(body.get("query", ""))[:800]
        mode = body.get("mode", "client")
        ctx = str(body.get("ctx", ""))[:24000]
        hist = str(body.get("history", "") or "")[:4000]   # [审核 F71] 多轮对话上下文
        if hist:
            ctx = ctx + "\n【对话记录】\n" + hist
        model = body.get("model") or CONFIG.get("model", "")
        agent_cnt = body.get("agents", 4)
        if agent_cnt not in (3, 4):
            agent_cnt = 4
        k = body.get("k", 5)
        try:
            k = max(1, min(8, int(k)))
        except (ValueError, TypeError):
            k = 5

        if not MULTI_AGENT_SEMAPHORE.acquire(blocking=False):
            self._send_json(429, {"error": "已有一个多 Agent 任务在运行"})
            return

        start_time = time.time()

        def rel_ms():
            return int((time.time() - start_time) * 1000)

        cancel_event = threading.Event()
        req_counter = [0]
        usage_sum = {
            "prompt_tokens": 0,
            "thoughts_tokens": 0,
            "response_tokens": 0,
            "cached_tokens": 0,
        }

        def add_usage(u):
            if not u:
                return
            for k_key in usage_sum:
                usage_sum[k_key] += u.get(k_key, 0) or 0

        try:
            self._sse_begin()
            chosen_roles = AGENT_ROLES[:agent_cnt]
            init_agents = [
                {"id": r["id"], "name": r["name"], "desc": r["desc"]}
                for r in chosen_roles
            ]
            if not self._sse_send(
                {
                    "type": "start",
                    "t": 0,
                    "agents": init_agents,
                    "model": model,
                }
            ):
                return

            t_ret0 = time.time()
            idx = kb_get(mode)
            hits = []
            if idx:
                hits = idx.search(q, k=k)
                ret_ms = round((time.time() - t_ret0) * 1000, 1)
                ev_ret = {
                    "type": "retrieve",
                    "t": rel_ms(),
                    "ms": ret_ms,
                    "mode": idx.mode,
                    "hits": hits,
                }
            else:
                ret_ms = round((time.time() - t_ret0) * 1000, 1)
                ev_ret = {
                    "type": "retrieve",
                    "t": rel_ms(),
                    "ms": ret_ms,
                    "mode": None,
                    "hits": [],
                    "note": "本机没有知识库索引",
                }
            if not self._sse_send(ev_ret):
                return

            snips_text = kb_snips_text(hits)
            event_queue = queue.Queue()
            agent_results = [None] * agent_cnt

            def run_agent(idx_i, role):
                r_id = role["id"]
                p = role["prompt"].format(ctx=ctx, snips=snips_text, q=q)
                event_queue.put(
                    {"type": "agent", "id": r_id, "phase": "start", "t": rel_ms()}
                )

                chars = [0]

                def on_delta(d_text):
                    chars[0] += len(d_text)
                    event_queue.put(
                        {
                            "type": "delta",
                            "id": r_id,
                            "text": d_text,
                            "n": len(d_text),
                            "chars": chars[0],
                            "t": rel_ms(),
                        }
                    )

                time.sleep(0.15 * idx_i)   # [审核 F82] 错开启动
                for attempt in range(6):   # [审核 F82/F82b] 429 退避重试（上游并发上限约 3）
                    req_counter[0] += 1
                    res = self._upstream_stream(p, model, cancel_event, on_delta)
                    if res["ok"] or "429" not in str(res.get("error")) or attempt == 5 or cancel_event.is_set():
                        break
                    event_queue.put({"type": "agent", "id": r_id, "phase": "retry", "t": rel_ms(), "attempt": attempt + 1, "error": res.get("error")})
                    time.sleep(1.5 + attempt * 0.5 + (time.time() % 1) * 0.3)
                agent_results[idx_i] = {
                    "id": r_id,
                    "name": role["name"],
                    "ok": res["ok"],
                    "text": res["text"],
                    "usage": res["usage"],
                }

                if res["ok"]:
                    event_queue.put(
                        {
                            "type": "agent",
                            "id": r_id,
                            "phase": "done",
                            "t": rel_ms(),
                            "ms": res["ms"],
                            "first_ms": res["first_ms"],
                            "chars": len(res["text"]),
                            "usage": res["usage"],
                        }
                    )
                else:
                    event_queue.put(
                        {
                            "type": "agent",
                            "id": r_id,
                            "phase": "error",
                            "t": rel_ms(),
                            "ms": res["ms"],
                            "error": res["error"] or "未知错误",
                        }
                    )

            executor = concurrent.futures.ThreadPoolExecutor(
                max_workers=agent_cnt
            )
            futures = [
                executor.submit(run_agent, i, r)
                for i, r in enumerate(chosen_roles)
            ]

            done_agents = 0
            last_tick = time.time()
            client_alive = True

            while done_agents < agent_cnt:
                now = time.time()
                if now - start_time > 150:
                    cancel_event.set()
                    for r in chosen_roles:
                        event_queue.put(
                            {
                                "type": "agent",
                                "id": r["id"],
                                "phase": "error",
                                "t": rel_ms(),
                                "ms": 150000,
                                "error": "执行超时",
                            }
                        )
                    break

                if now - last_tick >= 1.0:
                    last_tick = now
                    if not self._sse_send({"type": "tick", "t": rel_ms()}):
                        client_alive = False
                        cancel_event.set()
                        break

                try:
                    item = event_queue.get(timeout=0.25)
                except queue.Empty:
                    continue

                if not self._sse_send(item):
                    client_alive = False
                    cancel_event.set()
                    break

                if (
                    item.get("type") == "agent"
                    and item.get("phase") in ("done", "error")
                ):
                    done_agents += 1

            executor.shutdown(wait=True)

            if not client_alive:   # [审核 F70] 客户端已断开：关连接，不再发
                self.close_connection = True
                return
            if cancel_event.is_set():   # [审核 F70] 超时：补发未结束角色的错误与 end，正常收尾
                while True:
                    try:
                        item = event_queue.get_nowait()
                    except queue.Empty:
                        break
                    self._sse_send(item)
                self._sse_send({"type": "end", "t": rel_ms(), "ms": rel_ms(), "requests": req_counter[0], "usage_total": usage_sum, "error": "执行超时"})
                self._sse_end()
                return

            for ar in agent_results:
                if ar and ar.get("usage"):
                    add_usage(ar["usage"])

            synth_prompt = build_synth_prompt(
                q, ctx, snips_text, agent_results
            )
            if not self._sse_send(
                {"type": "synth", "phase": "start", "t": rel_ms()}
            ):
                return

            synth_chars = [0]

            def on_synth_delta(t_part):
                synth_chars[0] += len(t_part)
                if not self._sse_send(
                    {
                        "type": "synth_delta",
                        "text": t_part,
                        "n": len(t_part),
                        "chars": synth_chars[0],
                        "t": rel_ms(),
                    }
                ):
                    cancel_event.set()   # [审核 F70]

            for attempt in range(3):   # [审核 F82] 合成同样 429 退避重试
                req_counter[0] += 1
                s_res = self._upstream_stream(
                    synth_prompt, model, cancel_event, on_synth_delta
                )
                if s_res["ok"] or "429" not in str(s_res.get("error")) or attempt == 2 or cancel_event.is_set():
                    break
                self._sse_send({"type": "synth", "phase": "retry", "t": rel_ms(), "attempt": attempt + 1, "error": s_res.get("error")})
                time.sleep((attempt + 1) * 1.0)
            if s_res.get("usage"):
                add_usage(s_res["usage"])

            if s_res["ok"]:
                if not self._sse_send(
                    {
                        "type": "synth",
                        "phase": "done",
                        "t": rel_ms(),
                        "ms": s_res["ms"],
                        "first_ms": s_res["first_ms"],
                        "chars": len(s_res["text"]),
                        "usage": s_res["usage"],
                        "error": None,
                    }
                ):
                    return
            else:
                if not self._sse_send(
                    {
                        "type": "synth",
                        "phase": "error",
                        "t": rel_ms(),
                        "ms": s_res["ms"],
                        "first_ms": s_res["first_ms"],
                        "chars": len(s_res["text"]),
                        "usage": s_res["usage"],
                        "error": s_res["error"],
                    }
                ):
                    return

            total_ms = rel_ms()
            self._sse_send(
                {
                    "type": "end",
                    "t": total_ms,
                    "ms": total_ms,
                    "requests": req_counter[0],
                    "usage_total": usage_sum,
                }
            )
            self._sse_end()

        finally:
            MULTI_AGENT_SEMAPHORE.release()

    def _static_blocked(self, parts):
        if not parts:
            return False
        if parts[0] == "kb":   # [审核 F81] 知识库索引只经接口按版本提供
            return True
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
