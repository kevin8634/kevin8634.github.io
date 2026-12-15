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


# ===== v9.5 项目文件夹监听 / Git 提交 / 卡点规则（Gemini 生成，I14 拼接）=====
# 项目文件夹监听、轻量级 Git 读取、规范规则计算及面向客户视图脱敏模块

import os
import re
import csv
import json
import zlib
import time
import queue
import struct
import shutil
import datetime
import subprocess
import threading   # [审核] 单独测试时需要（拼入服务后服务已导入）
from collections import deque

LIVE_ID_RE = re.compile(r"(?<![A-Za-z0-9])([A-Z]{2}-\d{2})(?![0-9])")
CLIENT_UNSAFE_RE = re.compile(
    r"报价|让价|谈判|底线|压价|内部|决策日志|干系人|商业论证|风险登记|假设日志|经营异常|[¥￥]|\d[\d,]*(\.\d+)?\s*(元|万元)|Rhett|王磊|锐特|起士妙动|[Hh]ark|e[p]_|go\.penguin|lab_proxy|Gemini|gemini|Penguin|penguin"
)


def live_safe(text):
    """检测输入文本是否满足客户安全检查条件。"""
    if not text:
        return True
    return CLIENT_UNSAFE_RE.search(str(text)) is None


def live_ignored(relpath):
    """判断给定的统一正斜杠相对路径是否应被项目监控忽略。"""
    parts = relpath.replace("\\", "/").strip("/").split("/")
    for p in parts:
        if not p:
            continue
        if p.startswith(".") or p.startswith("~$") or p.endswith("~") or p == "__pycache__":
            return True
        if p.lower() in ("thumbs.db", "desktop.ini"):
            return True
    last = parts[-1].lower() if parts else ""
    for ext in (".tmp", ".swp", ".part", ".crdownload"):
        if last.endswith(ext):
            return True
    return False


def live_now_ms():
    """获取当前本地时间的毫秒级整数时间戳。"""
    return int(time.time() * 1000)


def live_today():
    """获取当前本地日期对象。"""
    return datetime.date.today()


def read_text_any(path):
    """读取指定路径文件文本内容，限制前2MB且兼容主流编码。"""
    try:
        with open(path, "rb") as f:
            raw = f.read(2 * 1024 * 1024)
        for enc in ("utf-8-sig", "utf-8", "gb18030"):
            try:
                return raw.decode(enc)
            except Exception:
                continue
        return raw.decode("utf-8", errors="replace")
    except Exception:
        return ""


def read_csv_rows(path):
    """读取CSV表格并规范化表头与单元格字段，文件缺失返回空列表。"""
    txt = read_text_any(path)
    if not txt.strip():
        return []
    try:
        lines = txt.splitlines()
        reader = csv.reader(lines)
        raw_header = next(reader, None)
        if not raw_header:
            return []
        header = [h.strip().lstrip("\ufeff") for h in raw_header]
        rows = []
        for r in reader:
            if not r or not any(x.strip() for x in r):
                continue
            item = {}
            for i, h in enumerate(header):
                val = r[i].strip() if i < len(r) else ""
                item[h] = val
            rows.append(item)
        return rows
    except Exception:
        return []


def parse_date(s):
    """解析日期字符串为本地日期对象。"""
    if not s:
        return None
    s = str(s).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"):
        try:
            return datetime.datetime.strptime(s, fmt).date()
        except Exception:
            pass
    m = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        try:
            return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except Exception:
            pass
    return None


def parse_dt(s):
    """解析包含日期与可选时间的字符串为本地时间对象。"""
    if not s:
        return None
    s = str(s).strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M", "%Y.%m.%d %H:%M", "%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"):
        try:
            return datetime.datetime.strptime(s, fmt)
        except Exception:
            pass
    m = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:\s+(\d{1,2}):(\d{1,2}))?", s)
    if m:
        try:
            hh = int(m.group(4)) if m.group(4) else 0
            mm = int(m.group(5)) if m.group(5) else 0
            return datetime.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), hh, mm)
        except Exception:
            pass
    return None


class GitReader:
    """不依赖外部命令的纯Python轻量级Git版本库解析器。"""

    def __init__(self, root):
        """初始化Git仓库解析器并确定git目录位置。"""
        self.root = os.path.abspath(root)
        self.git_dir = os.path.join(self.root, ".git")
        if os.path.isfile(self.git_dir):
            try:
                txt = read_text_any(self.git_dir).strip()
                if txt.startswith("gitdir:"):
                    gd = txt.split(":", 1)[1].strip()
                    self.git_dir = os.path.normpath(os.path.join(self.root, gd))
            except Exception:
                pass
        self._commit_cache = {}
        self._pack_idx_cache = {}

    def available(self):
        """检测当前项目是否存在可读取的HEAD标识。"""
        return os.path.exists(os.path.join(self.git_dir, "HEAD"))

    def signature(self):
        """低成本读取关键引用文件的修改时间与大小作为变动签名。"""
        items = ["HEAD"]
        h = self._raw_head_content()
        if h and h.startswith("ref:"):
            items.append(h.split(":", 1)[1].strip())
        items.extend(["packed-refs", os.path.join("logs", "HEAD")])
        sig = []
        for rel in items:
            p = os.path.join(self.git_dir, rel)
            try:
                st = os.stat(p)
                sig.append((st.st_mtime_ns, st.st_size))
            except Exception:
                sig.append(None)
        return tuple(sig)

    def _raw_head_content(self):
        """读取HEAD文件的原始单行文本。"""
        p = os.path.join(self.git_dir, "HEAD")
        try:
            with open(p, "r", encoding="utf-8", errors="ignore") as f:
                return f.read().strip()
        except Exception:
            return None

    def head(self):
        """解析当前仓库HEAD指向的40位SHA。"""
        try:
            txt = self._raw_head_content()
            if not txt:
                return None
            if not txt.startswith("ref:"):
                sha = txt.split()[0]
                return sha if len(sha) == 40 else None
            ref = txt.split(":", 1)[1].strip()
            ref_path = os.path.join(self.git_dir, ref)
            if os.path.exists(ref_path):
                try:
                    with open(ref_path, "r", encoding="utf-8", errors="ignore") as f:
                        line = f.read().strip()
                        if len(line) >= 40:
                            return line[:40]
                except Exception:
                    pass
            pk = os.path.join(self.git_dir, "packed-refs")
            if os.path.exists(pk):
                try:
                    with open(pk, "r", encoding="utf-8", errors="ignore") as f:
                        for line in f:
                            line = line.strip()
                            if not line or line.startswith("#") or line.startswith("^"):
                                continue
                            parts = line.split()
                            if len(parts) >= 2 and parts[1] == ref:
                                return parts[0]
                except Exception:
                    pass
        except Exception:
            pass
        return None

    def _load_pack_idx(self, idx_path):
        """按规范解析v2版本的pack索引文件。"""
        try:
            st = os.stat(idx_path)
            cached = self._pack_idx_cache.get(idx_path)
            if cached and cached[0] == st.st_mtime_ns:
                return cached[1]
            with open(idx_path, "rb") as f:
                header = f.read(8)
                if len(header) < 8 or header[:4] != b"\xfftOc":
                    return None
                ver = struct.unpack(">I", header[4:8])[0]
                if ver != 2:
                    return None
                fanout_raw = f.read(256 * 4)
                fanout = struct.unpack(">256I", fanout_raw)
                total = fanout[-1]
                sha_list_raw = f.read(total * 20)
                f.read(total * 4)
                offsets_raw = f.read(total * 4)
                offsets = struct.unpack(f">{total}I", offsets_raw)
                large_offsets_raw = f.read()
                data = {
                    "total": total,
                    "fanout": fanout,
                    "shas": sha_list_raw,
                    "offsets": offsets,
                    "large": large_offsets_raw,
                }
                self._pack_idx_cache[idx_path] = (st.st_mtime_ns, data)
                return data
        except Exception:
            return None

    def _find_in_pack(self, sha_bytes, pack_dir):
        """在所有pack包中二分查找指定SHA的对象。"""
        try:
            if not os.path.isdir(pack_dir):
                return None
            for fname in os.listdir(pack_dir):
                if not fname.endswith(".idx"):
                    continue
                idx_path = os.path.join(pack_dir, fname)
                pack_path = os.path.join(pack_dir, fname[:-4] + ".pack")
                if not os.path.exists(pack_path):
                    continue
                idx = self._load_pack_idx(idx_path)
                if not idx or idx["total"] == 0:
                    continue
                first_byte = sha_bytes[0]
                low = 0 if first_byte == 0 else idx["fanout"][first_byte - 1]
                high = idx["fanout"][first_byte]
                found_idx = -1
                shas_blob = idx["shas"]
                while low < high:
                    mid = (low + high) // 2
                    cur = shas_blob[mid * 20 : (mid + 1) * 20]
                    if cur < sha_bytes:
                        low = mid + 1
                    elif cur > sha_bytes:
                        high = mid
                    else:
                        found_idx = mid
                        break
                if found_idx < 0:
                    continue
                off = idx["offsets"][found_idx]
                if off & 0x80000000:
                    loff_idx = off & 0x7FFFFFFF
                    large_blob = idx["large"]
                    off = struct.unpack(">Q", large_blob[loff_idx * 8 : (loff_idx + 1) * 8])[0]
                res = self._read_pack_object(pack_path, off, pack_dir)
                if res:
                    return res
        except Exception:
            return None
        return None

    def _read_pack_object(self, pack_path, offset, pack_dir, depth=0):
        """解析并还原pack中的单条对象数据，支持delta链条重构。"""
        if depth > 50:
            return None
        try:
            with open(pack_path, "rb") as f:
                f.seek(offset)
                b = f.read(1)[0]
                obj_type = (b >> 4) & 7
                size = b & 0x0F
                shift = 4
                while b & 0x80:
                    b = f.read(1)[0]
                    size |= (b & 0x7F) << shift
                    shift += 7
                base_info = None
                if obj_type == 6:
                    b = f.read(1)[0]
                    base_offset = b & 0x7F
                    while b & 0x80:
                        b = f.read(1)[0]
                        base_offset = ((base_offset + 1) << 7) | (b & 0x7F)
                    base_info = ("ofs", offset - base_offset)
                elif obj_type == 7:
                    base_info = ("ref", f.read(20))
                d = zlib.decompressobj()   # [审核 F98] 分块解压，不整包读入
                _parts = []
                while not d.eof:
                    _chunk = f.read(65536)
                    if not _chunk:
                        break
                    _parts.append(d.decompress(_chunk))
                decomp = b"".join(_parts)
            type_map = {1: "commit", 2: "tree", 3: "blob", 4: "tag"}
            if obj_type in type_map:
                return type_map[obj_type], decomp
            if obj_type in (6, 7):
                if base_info[0] == "ofs":
                    base_res = self._read_pack_object(pack_path, base_info[1], pack_dir, depth + 1)
                else:
                    base_res = self._read_object_internal(base_info[1].hex(), pack_dir, depth + 1)
                if not base_res:
                    return None
                real_type, base_data = base_res
                patched = self._apply_delta(base_data, decomp)
                return real_type, patched
        except Exception:
            return None
        return None

    def _apply_delta(self, base, delta):
        """执行Git打包对象的增量补丁还原算法。"""
        pos = 0

        def read_varint():
            nonlocal pos
            res = 0
            shift = 0
            while True:
                b = delta[pos]
                pos += 1
                res |= (b & 0x7F) << shift
                if not (b & 0x80):
                    break
                shift += 7
            return res

        read_varint()
        read_varint()
        out = bytearray()
        dlen = len(delta)
        while pos < dlen:
            op = delta[pos]
            pos += 1
            if op & 0x80:
                cp_off = 0
                cp_size = 0
                if op & 0x01:
                    cp_off |= delta[pos]
                    pos += 1
                if op & 0x02:
                    cp_off |= delta[pos] << 8
                    pos += 1
                if op & 0x04:
                    cp_off |= delta[pos] << 16
                    pos += 1
                if op & 0x08:
                    cp_off |= delta[pos] << 24
                    pos += 1
                if op & 0x10:
                    cp_size |= delta[pos]
                    pos += 1
                if op & 0x20:
                    cp_size |= delta[pos] << 8
                    pos += 1
                if op & 0x40:
                    cp_size |= delta[pos] << 16
                    pos += 1
                if cp_size == 0:
                    cp_size = 0x10000
                out.extend(base[cp_off : cp_off + cp_size])
            elif op > 0:
                out.extend(delta[pos : pos + op])
                pos += op
        return bytes(out)

    def _read_object_internal(self, sha, pack_dir=None, depth=0):
        """内部按松散或打包流程读取任意对象二进制。"""
        if not sha or len(sha) != 40:
            return None
        try:
            loose = os.path.join(self.git_dir, "objects", sha[:2], sha[2:])
            if os.path.exists(loose):
                with open(loose, "rb") as f:
                    raw = zlib.decompress(f.read())
                null_idx = raw.find(b"\x00")
                if null_idx > 0:
                    hdr = raw[:null_idx].decode("ascii", errors="ignore")
                    t = hdr.split()[0]
                    return t, raw[null_idx + 1 :]
        except Exception:
            pass
        pdir = pack_dir or os.path.join(self.git_dir, "objects", "pack")
        try:
            sha_bytes = bytes.fromhex(sha)
            return self._find_in_pack(sha_bytes, pdir)
        except Exception:
            return None

    def read_object(self, sha):
        """通过松散文件或pack文件读取对象类型及正文。"""
        try:
            return self._read_object_internal(sha)
        except Exception:
            return None

    def parse_commit(self, data):
        """解析提交对象的正文内容，提取树、父节点、作者及提交说明。"""
        try:
            txt = data.decode("utf-8", errors="replace")
            header, _, msg = txt.partition("\n\n")
            lines = header.splitlines()
            tree = None
            parents = []
            author_name = "未知"
            t_ms = 0
            tz = "+0800"
            for line in lines:
                if line.startswith("tree "):
                    tree = line.split()[1]
                elif line.startswith("parent "):
                    parents.append(line.split()[1])
                elif line.startswith("author "):
                    parts = line.split()
                    if len(parts) >= 3:
                        tz = parts[-1]
                        try:
                            t_ms = int(parts[-2]) * 1000
                        except Exception:
                            t_ms = 0
                        email_idx = -1
                        for idx, p in enumerate(parts):
                            if p.endswith(">"):
                                email_idx = idx
                                break
                        if email_idx >= 1:
                            author_name = " ".join(parts[1:email_idx])
                            if author_name.startswith("<"):
                                author_name = author_name.strip("<>")
                            author_name = author_name.split("<")[0].strip()
                        else:
                            author_name = parts[1]
            return {
                "tree": tree,
                "parents": parents,
                "author_name": author_name or "未知",
                "t": t_ms,
                "tz": tz,
                "msg": msg.strip(),
            }
        except Exception:
            return None

    def tree_entries(self, sha):
        """解析树对象获取文件名、文件模式与哈希映射。"""
        entries = {}
        if not sha:
            return entries
        res = self.read_object(sha)
        if not res or res[0] != "tree":
            return entries
        raw = res[1]
        i = 0
        l = len(raw)
        while i < l:
            space = raw.find(b" ", i)
            if space < 0:
                break
            mode = raw[i:space].decode("ascii", errors="ignore")
            null = raw.find(b"\x00", space)
            if null < 0:
                break
            name = raw[space + 1 : null].decode("utf-8", errors="replace")
            sub_sha = raw[null + 1 : null + 21].hex()
            entries[name] = (mode, sub_sha)
            i = null + 21
        return entries

    def diff_trees(self, a_sha, b_sha, prefix=""):
        """递归比较两棵Git树对象并生成文件增删改差异列表。"""
        diffs = []

        def recurse(t_a, t_b, pfx):
            if len(diffs) >= 300:
                return
            ea = self.tree_entries(t_a) if t_a else {}
            eb = self.tree_entries(t_b) if t_b else {}
            all_keys = sorted(set(ea.keys()) | set(eb.keys()))
            for k in all_keys:
                if len(diffs) >= 300:
                    break
                path = f"{pfx}{k}" if not pfx else f"{pfx}/{k}"
                in_a = k in ea
                in_b = k in eb
                if in_a and not in_b:
                    mode_a, sha_a = ea[k]
                    if mode_a.startswith("40"):
                        recurse(sha_a, None, path)
                    else:
                        diffs.append({"path": path, "op": "D"})
                elif not in_a and in_b:
                    mode_b, sha_b = eb[k]
                    if mode_b.startswith("40"):
                        recurse(None, sha_b, path)
                    else:
                        diffs.append({"path": path, "op": "A"})
                else:
                    mode_a, sha_a = ea[k]
                    mode_b, sha_b = eb[k]
                    is_dir_a = mode_a.startswith("40")
                    is_dir_b = mode_b.startswith("40")
                    if is_dir_a and is_dir_b:
                        if sha_a != sha_b:
                            recurse(sha_a, sha_b, path)
                    elif not is_dir_a and not is_dir_b:
                        if sha_a != sha_b:
                            diffs.append({"path": path, "op": "M"})
                    else:
                        if is_dir_a:
                            recurse(sha_a, None, path)
                        else:
                            diffs.append({"path": path, "op": "D"})
                        if is_dir_b:
                            recurse(None, sha_b, path)
                        else:
                            diffs.append({"path": path, "op": "A"})

        recurse(a_sha, b_sha, prefix)
        diffs.sort(key=lambda x: x["path"])
        return diffs[:300]

    def _fallback_git_cli(self, limit):
        """调用本地命令行Git程序降级提取提交记录。"""
        if not shutil.which("git"):
            return None
        cmd = [
            "git",
            "-C",
            self.root,
            "log",
            f"-n{limit}",
            "--name-status",
            "--pretty=format:%H%x1f%P%x1f%an%x1f%at%x1f%s%x1e",
        ]
        kw = {"timeout": 5, "encoding": "utf-8", "errors": "replace", "capture_output": True}
        if os.name == "nt":
            kw["creationflags"] = 0x08000000
        try:
            res = subprocess.run(cmd, **kw)
            if res.returncode != 0:
                return None
            out = res.stdout
            items = []
            records = [r for r in out.split("\x1e") if r.strip()]
            for rec in records:
                parts = rec.strip().split("\x1f")
                if len(parts) < 5:
                    continue
                sha = parts[0].strip()
                parents = parts[1].strip().split() if parts[1].strip() else []
                author = parts[2].strip()
                t = int(parts[3].strip()) * 1000 if parts[3].strip().isdigit() else 0
                rest = parts[4]
                lines = rest.splitlines()
                msg = lines[0].strip() if lines else ""
                files = []
                for fl in lines[1:]:
                    fl = fl.strip()
                    if not fl:
                        continue
                    segs = fl.split("\t")
                    if len(segs) >= 2:
                        op_raw = segs[0][0]
                        op = "A" if op_raw == "A" else ("D" if op_raw == "D" else "M")
                        files.append({"path": segs[-1].replace("\\", "/"), "op": op})
                files.sort(key=lambda x: x["path"])
                items.append({
                    "sha": sha,
                    "short": sha[:7],
                    "msg": msg[:200],
                    "author": author,
                    "t": t,
                    "parents": parents,
                    "files": files[:300],
                })
            return items
        except Exception:
            return None

    def _fallback_logs_head(self, limit):
        """从Git的logs/HEAD引用日志中提取提交历史作为兜底手段。"""
        p = os.path.join(self.git_dir, "logs", "HEAD")
        if not os.path.exists(p):
            return []
        try:
            txt = read_text_any(p)
            lines = [l for l in txt.splitlines() if l.strip()]
            items = []
            for line in reversed(lines):
                if len(items) >= limit:
                    break
                hpart, _, msgpart = line.partition("\t")
                tokens = hpart.split()
                if len(tokens) < 6:
                    continue
                new_sha = tokens[1]
                t = int(tokens[4]) * 1000 if tokens[4].isdigit() else 0
                name = tokens[2]
                msg = msgpart.strip()
                for prefix in ("commit (initial): ", "commit: "):
                    if msg.startswith(prefix):
                        msg = msg[len(prefix) :]
                        break
                items.append({
                    "sha": new_sha,
                    "short": new_sha[:7],
                    "msg": msg.splitlines()[0][:200] if msg else "",
                    "author": name,
                    "t": t,
                    "parents": [tokens[0]] if tokens[0] != "0000000000000000000000000000000000000000" else [],
                    "files": [],
                })
            return items
        except Exception:
            return []

    def log(self, limit=200):
        """按首父提交链读取版本历史，支持缓存与多级容灾降级。"""
        cur = self.head()
        if not cur:
            return []
        res_list = []
        visited = set()
        ptr = cur
        pure_ok = True
        while ptr and len(res_list) < limit and ptr not in visited:
            visited.add(ptr)
            if ptr in self._commit_cache:
                c_item = self._commit_cache[ptr]
                res_list.append(c_item)
                parents = c_item.get("parents", [])
                ptr = parents[0] if parents else None
                continue
            obj = self.read_object(ptr)
            if not obj or obj[0] != "commit":
                pure_ok = False
                break
            info = self.parse_commit(obj[1])
            if not info:
                pure_ok = False
                break
            parent_sha = info["parents"][0] if info["parents"] else None
            p_tree = None
            if parent_sha:
                p_obj = self.read_object(parent_sha)
                if p_obj and p_obj[0] == "commit":
                    p_info = self.parse_commit(p_obj[1])
                    if p_info:
                        p_tree = p_info["tree"]
            diffs = self.diff_trees(p_tree, info["tree"])
            first_line = info["msg"].splitlines()[0] if info["msg"] else ""
            item = {
                "sha": ptr,
                "short": ptr[:7],
                "msg": first_line[:200],
                "author": info["author_name"],
                "t": info["t"],
                "parents": info["parents"],
                "files": diffs,
            }
            self._commit_cache[ptr] = item
            res_list.append(item)
            ptr = parent_sha
        if pure_ok and res_list:
            return res_list
        fb = self._fallback_git_cli(limit)
        if fb is not None:
            return fb
        return self._fallback_logs_head(limit)

    def new_since(self, old_head):
        """获取自旧HEAD以来产生的新提交，按时间先后顺序排列。"""
        cur = self.head()
        if not cur or cur == old_head:
            return []
        commits = self.log(limit=200)
        news = []
        for c in commits:
            if c["sha"] == old_head:
                break
            news.append(c)
        news.reverse()
        return news


def _parse_md_tables(text):
    """解析Markdown文本中全部标准的管道线表格数据。"""
    tables = []
    lines = text.splitlines()
    i = 0
    l = len(lines)
    while i < l:
        line = lines[i].strip()
        if line.startswith("|") and line.endswith("|"):
            blk = []
            start_line = i + 1
            while i < l and lines[i].strip().startswith("|") and lines[i].strip().endswith("|"):
                blk.append(lines[i].strip())
                i += 1
            if len(blk) >= 2:
                hdr_cells = [re.sub(r"(?i)<br\s*/?>", " ", c).strip() for c in blk[0].strip("|").split("|")]
                sepl_line = blk[1].strip("|")
                is_sep = bool(re.match(r"^[\s|\-:]+$", sepl_line))
                if is_sep:
                    rows = []
                    for r_idx, r_str in enumerate(blk[2:]):
                        cells = [re.sub(r"(?i)<br\s*/?>", " ", c).strip() for c in r_str.strip("|").split("|")]
                        if any(c for c in cells):
                            row_dict = {
                                hdr_cells[ci]: cells[ci] if ci < len(cells) else ""
                                for ci in range(len(hdr_cells))
                            }
                            row_dict["__line__"] = start_line + 2 + r_idx
                            rows.append(row_dict)
                    tables.append({"header": hdr_cells, "rows": rows, "line": start_line})
        else:
            i += 1
    return tables


def live_compute(root, files_index, today=None, now_ms=None):
    """依据全量真实文件索引重算项目进度、关口、任务及全量卡点。"""
    if today is None:
        today = live_today()
    if now_ms is None:
        now_ms = live_now_ms()

    doc_reg_rows = []
    task_rows = []
    gate_rows = []
    map_rows = []
    try:
        doc_reg_rows = read_csv_rows(os.path.join(root, "_登记", "文档登记.csv"))
    except Exception:
        pass
    try:
        task_rows = read_csv_rows(os.path.join(root, "_登记", "任务.csv"))
    except Exception:
        pass
    try:
        gate_rows = read_csv_rows(os.path.join(root, "_登记", "关口.csv"))
    except Exception:
        pass
    try:
        map_rows = read_csv_rows(os.path.join(root, "_登记", "映射.csv"))
    except Exception:
        pass

    reg_doc_set = set()
    client_docs = set()
    doc_meta = {}
    for r in doc_reg_rows:
        did = r.get("编号", "").strip()
        if not did:
            continue
        reg_doc_set.add(did)
        is_client = r.get("对客户", "是").strip() != "否"
        if is_client:
            client_docs.add(did)
        doc_meta[did] = {
            "name": r.get("名称", "").strip(),
            "stage": r.get("阶段", "").strip(),
            "client": is_client,
            "out": r.get("包外已出", "否").strip() == "是",
        }

    doc_of = {}
    doc_files = {did: [] for did in reg_doc_set}
    for relpath in sorted(files_index.keys()):
        fname = os.path.basename(relpath)
        m = LIVE_ID_RE.search(fname)
        found_id = None
        if m and m.group(1) in reg_doc_set:
            found_id = m.group(1)
        else:
            norm_rel = relpath.replace("\\", "/")
            for mr in map_rows:
                frag = mr.get("路径片段", "").strip()
                mid = mr.get("编号", "").strip()
                if frag and frag in norm_rel and mid in reg_doc_set:
                    found_id = mid
                    break
        doc_of[relpath] = found_id
        if found_id:
            doc_files.setdefault(found_id, []).append(relpath)

    progress_made = 0
    progress_total = len(doc_reg_rows)
    by_stage = {}
    docs_list = []
    for r in doc_reg_rows:
        did = r.get("编号", "").strip()
        if not did:
            continue
        meta = {"name": r.get("名称", "").strip(), "stage": r.get("阶段", "").strip(), "client": r.get("对客户", "是").strip() != "否", "out": r.get("包外已出", "否").strip() == "是"}   # [审核 F103] 逐行
        has_file = did != "··" and len(doc_files.get(did, [])) > 0
        is_out = meta.get("out", False)
        made = has_file or is_out
        if made:
            progress_made += 1
        stg = meta.get("stage", "")
        if stg:
            if stg not in by_stage:
                by_stage[stg] = {"made": 0, "total": 0}
            by_stage[stg]["total"] += 1
            if made:
                by_stage[stg]["made"] += 1
        docs_list.append({
            "id": did,
            "name": meta.get("name", ""),
            "stage": stg,
            "made": made,
            "file": has_file,
            "client": meta.get("client", True),
        })

    issues = {"total": 0, "open": 0, "closed": 0, "high_open": 0, "by_file": {}}
    issue_high_open_files = {}

    def parse_issues():
        for relpath in files_index:
            fname = os.path.basename(relpath)
            is_review = fname.startswith("review_") and fname.endswith(".md")
            is_issue_list = fname == "问题清单.md"
            if not (is_review or is_issue_list):
                continue
            full_path = os.path.join(root, relpath)
            txt = read_text_any(full_path)
            if not txt.strip():
                continue
            tables = _parse_md_tables(txt)
            for tbl in tables:
                hdr = tbl["header"]
                if is_review:
                    has_sev = any("严重度" in h for h in hdr)
                    has_close = any("关闭确认" in h for h in hdr)
                    if not (has_sev and has_close):
                        continue
                    sev_col = next(h for h in hdr if "严重度" in h)
                    cls_col = next(h for h in hdr if "关闭确认" in h)
                    for row in tbl["rows"]:
                        issues["total"] += 1
                        s_val = row.get(sev_col, "").lower()
                        c_val = row.get(cls_col, "")
                        sev = "mid"
                        if any(x in s_val for x in ("严重", "高", "阻断", "critical", "high")):
                            sev = "high"
                        elif any(x in s_val for x in ("建议", "低", "low")):
                            sev = "low"
                        closed = any(x in c_val for x in ("关闭", "已改", "已采用", "已在")) and ("未关闭" not in c_val)
                        if closed:
                            issues["closed"] += 1
                        else:
                            if sev != "low":
                                issues["open"] += 1
                            if sev == "high":
                                issues["high_open"] += 1
                                issue_high_open_files[relpath] = issue_high_open_files.get(relpath, 0) + 1
                        f_entry = issues["by_file"].setdefault(relpath, {"total": 0, "open": 0, "high_open": 0})
                        f_entry["total"] += 1
                        if not closed and sev != "low":
                            f_entry["open"] += 1
                        if not closed and sev == "high":
                            f_entry["high_open"] += 1
                elif is_issue_list:
                    has_q = any("问题" in h for h in hdr)
                    has_st = any("状态" in h for h in hdr)
                    if not (has_q and has_st):
                        continue
                    st_col = next(h for h in reversed(hdr) if "状态" in h)
                    sev_col = next((h for h in hdr if "严重度" in h), None)
                    for row in tbl["rows"]:
                        q_val = row.get(hdr[0], "").strip()
                        if not q_val:
                            continue
                        issues["total"] += 1
                        if sev_col:
                            s_val = row.get(sev_col, "").lower()
                            sev = "mid"
                            if any(x in s_val for x in ("严重", "高", "阻断", "critical", "high")):
                                sev = "high"
                            elif any(x in s_val for x in ("建议", "低", "low")):
                                sev = "low"
                        else:
                            row_txt = " ".join(v for v in row.values() if isinstance(v, str))   # [审核 F120]
                            sev = "high" if "【高】" in row_txt else "mid"
                        c_val = row.get(st_col, "").strip()
                        closed = any(x in c_val for x in ("关闭", "已决", "已采纳", "已有控制", "已在", "已改", "已完成", "关（", "模拟关"))   # [审核 F100]
                        if not closed and c_val.startswith("关"):
                            closed = True
                        if closed:
                            issues["closed"] += 1
                        else:
                            if sev != "low":
                                issues["open"] += 1
                            if sev == "high":
                                issues["high_open"] += 1
                                issue_high_open_files[relpath] = issue_high_open_files.get(relpath, 0) + 1
                        f_entry = issues["by_file"].setdefault(relpath, {"total": 0, "open": 0, "high_open": 0})
                        f_entry["total"] += 1
                        if not closed and sev != "low":
                            f_entry["open"] += 1
                        if not closed and sev == "high":
                            f_entry["high_open"] += 1

    try:
        parse_issues()
    except Exception:
        pass

    made_doc_set = {d["id"] for d in docs_list if d["made"]}
    gates_list = []
    try:
        for gr in gate_rows:
            gid = gr.get("关口", "").strip()
            gstg = gr.get("阶段", "").strip()
            gst = gr.get("状态", "").strip()
            gdt_s = gr.get("评审日期", "").strip()
            req_s = gr.get("必需材料", "").strip()
            req_ids = [x.strip() for x in re.split(r"[、;；,\s]+", req_s) if x.strip()]
            missing = [x for x in req_ids if x not in made_doc_set]
            gates_list.append({
                "id": gid,
                "stage": gstg,
                "status": gst,
                "date": gdt_s,
                "required": req_ids,
                "missing": missing,
            })
    except Exception:
        pass

    tasks_list = []
    try:
        for idx, tr in enumerate(task_rows):
            tid = tr.get("编号", f"T{idx+1}").strip()
            t_idx = idx
            m_tid = re.search(r"\d+", tid)
            if m_tid:
                t_idx = int(m_tid.group(0)) - 1
            title = tr.get("任务", "").strip()
            owner = tr.get("负责", "").strip()
            start = tr.get("开始", "").strip()
            end = tr.get("结束", "").strip()
            status = tr.get("状态", "").strip()
            end_date = parse_date(end)
            overdue_days = 0
            if end_date and end_date < today:
                if status not in ("完成", "已完成", "done"):
                    overdue_days = (today - end_date).days
            tasks_list.append({
                "id": tid,
                "idx": t_idx,
                "title": title,
                "owner": owner,
                "start": start,
                "end": end,
                "status": status,
                "overdue_days": overdue_days,
            })
    except Exception:
        pass

    alerts = []
    try:
        for t in tasks_list:
            if t["overdue_days"] > 0:
                end_str = t["end"]
                end_d = parse_date(end_str)
                mmdd = end_d.strftime("%m-%d") if end_d else end_str
                alerts.append({
                    "id": f"B1:{t['id']}",
                    "rule": "B1",
                    "rule_name": "任务超期",
                    "level": "red",
                    "title": f"{t['id']} {t['title']} 超期 {t['overdue_days']} 天（结束 {mmdd}）",
                    "src": "_登记/任务.csv",
                    "line": None,
                    "since": None,
                    "targets": [{"k": "sc", "key": t["idx"]}],
                })
    except Exception:
        pass

    try:
        for g in gates_list:
            if g["status"] == "待评审" and g["missing"] and g["date"]:
                g_date = parse_date(g["date"])
                if g_date and g_date <= (today + datetime.timedelta(days=3)):
                    mmdd = g_date.strftime("%m-%d")
                    miss_str = "、".join(g["missing"])
                    tgts = [{"k": "g", "key": g["stage"]}]
                    for m_id in g["missing"]:
                        tgts.append({"k": "doc", "key": m_id})
                    alerts.append({
                        "id": f"B2:{g['id']}",
                        "rule": "B2",
                        "rule_name": "关口缺材料",
                        "level": "red",
                        "title": f"{g['id']} 评审 {mmdd} 缺材料：{miss_str}",
                        "src": "_登记/关口.csv",
                        "line": None,
                        "since": None,
                        "targets": tgts,
                    })
    except Exception:
        pass

    try:
        for relpath in files_index:
            fname = os.path.basename(relpath)
            if not (fname.startswith("review_") and fname.endswith(".md")):
                continue
            full_p = os.path.join(root, relpath)
            txt = read_text_any(full_p)
            lines = txt.splitlines()
            conclusion_lines = []
            in_conclusion = False
            for line in lines:
                if line.startswith("##") and "结论" in line:
                    in_conclusion = True
                    conclusion_lines.append(line)
                    continue
                if in_conclusion:
                    if line.startswith("## "):
                        break
                    conclusion_lines.append(line)
            concl_txt = "\n".join(conclusion_lines)
            checked = bool(re.search(r"[☑■✓✔]|\[[xX]\]", concl_txt))
            if conclusion_lines and not checked:   # [审核 F101] 必须有结论小节
                sub_dt = None
                m_sub = re.search(r"提交(?:时间)?\s*[:：]\s*(\d{4}[-/.]\d{1,2}[-/.]\d{1,2}(?:\s+\d{1,2}:\d{1,2})?)", txt)
                if m_sub:
                    sub_dt = parse_dt(m_sub.group(1))
                if not sub_dt:
                    mtime_ns = files_index[relpath][0]
                    sub_dt = datetime.datetime.fromtimestamp(mtime_ns / 1e9)
                hours = int((now_ms - sub_dt.timestamp() * 1000) / (3600 * 1000))
                if hours > 24:
                    doc_id = doc_of.get(relpath) or "QA-01"   # [审核 F111]
                    alerts.append({
                        "id": f"B3:{relpath}",
                        "rule": "B3",
                        "rule_name": "人审超24小时",
                        "level": "red",
                        "title": f"人审单 {fname} 待审 {hours} 小时",
                        "src": relpath,
                        "line": None,
                        "since": int(sub_dt.timestamp() * 1000),
                        "targets": [{"k": "doc", "key": doc_id}],
                    })
    except Exception:
        pass

    try:
        for relpath, cnt in issue_high_open_files.items():
            fname = os.path.basename(relpath)
            prefix_title = fname if fname != "问题清单.md" else "问题清单"
            if prefix_title.endswith(".md"):
                prefix_title = prefix_title[:-3]
            doc_id = doc_of.get(relpath) or ("QA-01" if fname.startswith("review_") else None)   # [审核 F111]
            alerts.append({
                "id": f"B4:{relpath}",
                "rule": "B4",
                "rule_name": "高严重度未关闭",
                "level": "red",
                "title": f"{prefix_title}：高严重度问题 {cnt} 条未关闭",
                "src": relpath,
                "line": None,
                "since": None,
                "targets": [{"k": "doc", "key": doc_id}] if doc_id else [],
            })
    except Exception:
        pass

    return {
        "progress": {"made": progress_made, "total": progress_total, "by_stage": by_stage, "docs": docs_list},
        "issues": issues,
        "gates": gates_list,
        "tasks": tasks_list,
        "alerts": alerts,
        "alerts_n": len(alerts),
        "doc_of": doc_of,
        "client_docs": client_docs,
    }


def live_filter_alert(a, client_docs, mode):
    """根据访问权限模式对单个卡点信息的标题及路径进行脱敏过滤。"""
    if mode != "client":
        return dict(a)
    filtered = dict(a)
    has_internal = False
    for t in a.get("targets", []):
        if t.get("k") == "doc" and t.get("key") not in client_docs:
            has_internal = True
            break
    if has_internal:
        filtered["title"] = "内部材料卡点"
        filtered["src"] = "内部文件"
    else:
        if not live_safe(filtered.get("title", "")):
            filtered["title"] = "（卡点详情已隐藏）"
        if not live_safe(filtered.get("src", "")):
            filtered["src"] = "未登记文件"
    return filtered


def live_filter_state(state_raw, mode):
    """过滤项目汇总状态字典，抹去服务端私有数据并按需隐藏内部资料。"""
    st = {
        "progress": {
            "made": state_raw["progress"]["made"],
            "total": state_raw["progress"]["total"],
            "by_stage": dict(state_raw["progress"]["by_stage"]),
            "docs": [],
        },
        "issues": {
            "total": state_raw["issues"]["total"],
            "open": state_raw["issues"]["open"],
            "closed": state_raw["issues"]["closed"],
            "high_open": state_raw["issues"]["high_open"],
            "by_file": {},
        },
        "gates": [dict(g) for g in state_raw.get("gates", [])],
        "tasks": [dict(t) for t in state_raw.get("tasks", [])],
        "alerts_n": state_raw.get("alerts_n", 0),
    }
    client_docs = state_raw.get("client_docs", set())
    for d in state_raw["progress"]["docs"]:
        item = dict(d)
        if mode == "client" and not item.get("client", True):
            item["id"] = "··"
            item["name"] = "内部文件"
        st["progress"]["docs"].append(item)
    doc_of = state_raw.get("doc_of", {})
    for path, val in state_raw["issues"]["by_file"].items():
        k = path
        if mode == "client":
            did = doc_of.get(path)
            if did and did not in client_docs:
                k = "内部文件"
            elif not did:
                fname = os.path.basename(path)
                k = fname if live_safe(fname) else "未登记文件"
        st["issues"]["by_file"][k] = dict(val)
    return st


def live_filter_file_event(ev, state_raw, mode):
    """过滤文件变更事件信息，对非客户公开文档屏蔽路径与登记名称。"""
    res = dict(ev)
    if mode != "client":
        return res
    did = ev.get("doc")
    client_docs = state_raw.get("client_docs", set())
    if did:
        if did not in client_docs:
            res["path"] = "内部文件"
            res["doc"] = "··"
            res["name"] = "内部文件"
    else:
        fname = os.path.basename(ev.get("path", ""))
        res["path"] = fname if live_safe(fname) else "未登记文件"
        res["doc"] = None
        res["name"] = None
    return res


def live_filter_commit(c, state_raw, mode):
    """脱敏提交信息中的作者名称、提交说明及所涉及的内部文档文件。"""
    if not c:
        return None
    res = dict(c)
    if mode != "client":
        return res
    author = res.get("author", "")
    if author:
        res["author"] = "模拟" if "模拟" in author else (author[0] + "*" if len(author) > 0 else "*")
    msg = res.get("msg", "")
    if not live_safe(msg):
        res["msg"] = "（提交说明已隐藏）"
    mod_files = []
    client_docs = state_raw.get("client_docs", set())
    doc_of = state_raw.get("doc_of", {})
    for f in res.get("files", []):
        mf = dict(f)
        p = mf.get("path", "")
        did = mf.get("doc") or doc_of.get(p)
        if did:
            if did not in client_docs:
                mf["path"] = "内部文件"
                mf["doc"] = "··"
            else:
                mf["doc"] = did
        else:
            fname = os.path.basename(p)
            mf["path"] = fname if live_safe(fname) else "未登记文件"
            mf["doc"] = None
        mod_files.append(mf)
    res["files"] = mod_files
    return res


class LiveHub:
    """项目文件夹监听、提交扫描、规则计算与事件广播核心控制器。"""

    def __init__(self, root, interval=1.0):
        """初始化项目监听中心及其后台监控线程所需的状态队列。"""
        self.root = os.path.abspath(root)
        self.interval = max(0.2, float(interval))
        self.watching = os.path.isdir(self.root)
        self.git = GitReader(self.root)
        self.state_raw = {}
        self.commits = []
        self.journal = deque(maxlen=500)
        self.subscribers = set()
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread = None
        self._files_snapshot = {}
        self._git_sig = None
        self._head_sha = None
        self._last_state_cmp = None
        self._last_alert_ids = None

    def start(self):
        """启动后台守护监控轮询线程。"""
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True, name="LiveHubWorker")
        self._thread.start()

    def stop(self):
        """通知并停止后台监控轮询线程。"""
        self._stop_event.set()

    def _broadcast(self, raw_ev):
        """向所有事件队列推入最新原始事件，满溢时丢弃旧事件。"""
        with self._lock:
            self.journal.append(raw_ev)
            subs = list(self.subscribers)
        for q in subs:
            try:
                q.put_nowait(raw_ev)
            except queue.Full:
                try:
                    q.get_nowait()
                except queue.Empty:
                    pass
                try:
                    q.put_nowait(raw_ev)
                except Exception:
                    pass

    def subscribe(self):
        """为客户端创建并注册新的事件流队列。"""
        q = queue.Queue(maxsize=1000)
        with self._lock:
            self.subscribers.add(q)
        return q

    def unsubscribe(self, q):
        """注销不再消费的客户端事件流队列。"""
        with self._lock:
            self.subscribers.discard(q)

    def _scan_files(self):
        """扫描项目根目录下的所有真实文件及其时间戳与大小索引。"""
        if not os.path.isdir(self.root):
            return {}
        idx = {}
        count = 0
        for dirpath, dirnames, filenames in os.walk(self.root, topdown=True):
            rel_dir = os.path.relpath(dirpath, self.root).replace("\\", "/")
            if rel_dir == ".":
                rel_dir = ""
            dirnames[:] = [
                d for d in dirnames
                if not live_ignored(f"{rel_dir}/{d}" if rel_dir else d)
            ]
            for fn in filenames:
                rel_file = f"{rel_dir}/{fn}" if rel_dir else fn
                if live_ignored(rel_file):
                    continue
                full_path = os.path.join(dirpath, fn)
                try:
                    st = os.stat(full_path)
                    idx[rel_file] = (st.st_mtime_ns, st.st_size)
                    count += 1
                    if count >= 5000:
                        return idx
                except Exception:
                    continue
        return idx

    def _run_loop(self):
        """后台轮询主循环，按固定间隔检测文件与Git变动。"""
        first_round = True
        while not self._stop_event.is_set():
            t0 = time.time()
            try:
                self.watching = os.path.isdir(self.root)
                if not self.watching:
                    time.sleep(self.interval)
                    continue

                cur_files = self._scan_files()
                file_events = []
                if first_round:
                    self._files_snapshot = cur_files
                    self._git_sig = self.git.signature()
                    self._head_sha = self.git.head()
                    self.commits = self.git.log(60)
                    self.state_raw = live_compute(self.root, cur_files)
                    self._last_state_cmp = json.dumps(
                        live_filter_state(self.state_raw, "full"), sort_keys=True
                    )
                    self._last_alert_ids = {a["id"] for a in self.state_raw.get("alerts", [])}
                    first_round = False
                else:
                    old_files = self._files_snapshot
                    for p, (mt, sz) in cur_files.items():
                        if p not in old_files:
                            file_events.append(("add", p, sz))
                        elif old_files[p] != (mt, sz):
                            file_events.append(("mod", p, sz))
                    for p in old_files:
                        if p not in cur_files:
                            file_events.append(("del", p, 0))
                    self._files_snapshot = cur_files
                    _old_state = self.state_raw   # [审核 F99] 先重算，新增/修改用新映射，删除用旧映射
                    if file_events:
                        self.state_raw = live_compute(self.root, cur_files)

                    for op, p, sz in file_events:
                        _st = _old_state if op == "del" else self.state_raw
                        doc_id = _st.get("doc_of", {}).get(p)
                        meta = None
                        stage = None
                        if doc_id:
                            for d in _st.get("progress", {}).get("docs", []):
                                if d["id"] == doc_id:
                                    meta = d.get("name")
                                    stage = d.get("stage")
                                    break
                        fev = {
                            "type": "file",
                            "op": op,
                            "path": p,
                            "doc": doc_id,
                            "name": meta,
                            "stage": stage,
                            "size": sz,
                            "t": live_now_ms(),
                        }
                        self._broadcast(fev)

                    sig = self.git.signature()
                    new_commits_events = []
                    if sig != self._git_sig:
                        self._git_sig = sig
                        cur_head = self.git.head()
                        if cur_head != self._head_sha:
                            news = self.git.new_since(self._head_sha)
                            self._head_sha = cur_head
                            self.commits = self.git.log(60)
                            for c in news:
                                cev = dict(c)
                                cev["type"] = "commit"
                                cev["live"] = True
                                new_commits_events.append(cev)
                                self._broadcast(cev)

                    if file_events or new_commits_events or time.time() - getattr(self, "_last_full", 0) >= 30:   # [审核 F102] 时间型规则定期重算
                        self._last_full = time.time()
                        self.state_raw = live_compute(self.root, self._files_snapshot)
                        cur_state_json = json.dumps(
                            live_filter_state(self.state_raw, "full"), sort_keys=True
                        )
                        if cur_state_json != self._last_state_cmp:
                            self._last_state_cmp = cur_state_json
                            self._broadcast({"type": "state", "t": live_now_ms()})
                        cur_alerts = self.state_raw.get("alerts", [])
                        cur_alert_ids = {a["id"] for a in cur_alerts}
                        if cur_alert_ids != self._last_alert_ids:
                            added = list(cur_alert_ids - self._last_alert_ids)
                            cleared = list(self._last_alert_ids - cur_alert_ids)
                            self._last_alert_ids = cur_alert_ids
                            self._broadcast({
                                "type": "alerts",
                                "t": live_now_ms(),
                                "added": added,
                                "cleared": cleared,
                            })
            except Exception:
                pass
            elapsed = time.time() - t0
            rem = self.interval - elapsed
            if rem > 0:
                time.sleep(rem)

    def snapshot(self, mode):
        """生成与当前权限模式对应的全套看板数据快照。"""
        if not self.state_raw:
            self._files_snapshot = self._scan_files()
            self.state_raw = live_compute(self.root, self._files_snapshot)
            self.commits = self.git.log(60)
        filtered_state = live_filter_state(self.state_raw, mode)
        client_docs = self.state_raw.get("client_docs", set())
        filtered_alerts = [live_filter_alert(a, client_docs, mode) for a in self.state_raw.get("alerts", [])]
        filtered_commits = [live_filter_commit(c, self.state_raw, mode) for c in self.commits[:60]]
        recent_events = []
        with self._lock:
            for ev in reversed(self.journal):
                if ev.get("type") == "file":
                    recent_events.append(live_filter_file_event(ev, self.state_raw, mode))
                    if len(recent_events) >= 50:
                        break
        return {
            "ok": True,
            "watching": self.watching,
            "root": os.path.basename(self.root.rstrip("\\/")) or "project",
            "git": self.git.available(),
            "today": live_today().strftime("%Y-%m-%d"),
            "state": filtered_state,
            "commits": filtered_commits,
            "alerts": filtered_alerts,
            "recent": recent_events,
        }

    def filter_event(self, ev, mode):
        """将内部原始流事件格式化脱敏为可下发给前端的标准事件。"""
        ev_type = ev.get("type")
        if ev_type == "file":
            return live_filter_file_event(ev, self.state_raw, mode)
        elif ev_type == "commit":
            return live_filter_commit(ev, self.state_raw, mode)
        elif ev_type == "state":
            return {"type": "state", "t": ev.get("t", live_now_ms()), "state": live_filter_state(self.state_raw, mode)}
        elif ev_type == "alerts":
            client_docs = self.state_raw.get("client_docs", set())
            cur_alerts = [live_filter_alert(a, client_docs, mode) for a in self.state_raw.get("alerts", [])]
            return {
                "type": "alerts",
                "t": ev.get("t", live_now_ms()),
                "alerts": cur_alerts,
                "added": ev.get("added", []),
                "cleared": ev.get("cleared", []),
            }
        elif ev_type == "ping":
            return {"type": "ping", "t": ev.get("t", live_now_ms())}
        return ev

    def alert(self, aid):
        """按标识查找原始未脱敏卡点详情对象。"""
        for a in self.state_raw.get("alerts", []):
            if a["id"] == aid:
                return a
        return None

    def brief_state(self):
        """读取最近一次简报生成时的历史快照基线数据。"""
        p = os.path.join(self.root, ".workbench", "brief.json")
        if not os.path.exists(p):
            return None
        try:
            return json.loads(read_text_any(p))
        except Exception:
            return None

    def save_brief_state(self, t_ms):
        """将当前项目进展与卡点基准安全保存至工作区目录。"""
        wb_dir = os.path.join(self.root, ".workbench")
        os.makedirs(wb_dir, exist_ok=True)
        cur_p = self.state_raw.get("progress", {})
        cur_iss = self.state_raw.get("issues", {})
        data = {
            "t": t_ms,
            "progress": {"made": cur_p.get("made", 0), "total": cur_p.get("total", 0)},
            "issues": {
                "total": cur_iss.get("total", 0),
                "open": cur_iss.get("open", 0),
                "high_open": cur_iss.get("high_open", 0),
            },
            "alerts": [a["id"] for a in self.state_raw.get("alerts", [])],
            "head": self.git.head(),
        }
        tmp_p = os.path.join(wb_dir, f"brief.{t_ms}.tmp")
        target_p = os.path.join(wb_dir, "brief.json")
        try:
            with open(tmp_p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp_p, target_p)
        except Exception:
            try:
                if os.path.exists(tmp_p):
                    os.remove(tmp_p)
            except Exception:
                pass

    def facts_since(self, since_ms, mode):
        """提取自指定时间戳以来所有经过权限过滤的真实改动事实列表。"""
        now = live_now_ms()
        if since_ms is None:
            since_ms = now - 24 * 3600 * 1000
        bs = self.brief_state()
        journal_events = []
        seen_paths = set()
        with self._lock:
            for ev in reversed(self.journal):
                if ev.get("type") == "file" and ev.get("t", 0) >= since_ms:
                    p = ev.get("path")
                    if p not in seen_paths:
                        seen_paths.add(p)
                        fev = live_filter_file_event(ev, self.state_raw, mode)
                        journal_events.append({
                            "op": fev["op"],
                            "path": fev["path"],
                            "doc": fev["doc"],
                            "name": fev["name"],
                            "t": fev["t"],
                        })
        for p, (mt, _) in self._files_snapshot.items():
            t_file = int(mt / 1e6)
            if t_file >= since_ms and p not in seen_paths:
                seen_paths.add(p)
                did = self.state_raw.get("doc_of", {}).get(p)
                raw_item = {
                    "op": "mod",
                    "path": p,
                    "doc": did,
                    "name": None,
                    "t": t_file,
                    "seen": "mtime",
                }
                fev = live_filter_file_event(raw_item, self.state_raw, mode)
                journal_events.append({
                    "op": fev["op"],
                    "path": fev["path"],
                    "doc": fev["doc"],
                    "name": fev.get("name"),
                    "t": fev["t"],
                })
        journal_events = journal_events[:40]
        commits_out = []
        for c in self.commits:
            if c.get("t", 0) >= since_ms:
                filtered_c = live_filter_commit(c, self.state_raw, mode)
                docs = list({
                    f["doc"] for f in filtered_c.get("files", []) if f.get("doc") and f.get("doc") != "··"
                })
                commits_out.append({
                    "short": filtered_c.get("short"),
                    "msg": filtered_c.get("msg"),
                    "t": filtered_c.get("t"),
                    "files": len(filtered_c.get("files", [])),
                    "docs": docs,
                })
                if len(commits_out) >= 20:
                    break
        client_docs = self.state_raw.get("client_docs", set())
        cur_alerts = [live_filter_alert(a, client_docs, mode) for a in self.state_raw.get("alerts", [])]
        brief_alert_ids = set(bs.get("alerts", [])) if bs else set()
        alerts_out = [
            {"id": a["id"], "rule_name": a["rule_name"], "title": a["title"], "src": a["src"]}
            for a in cur_alerts
        ]
        alerts_new = [a["id"] for a in cur_alerts if a["id"] not in brief_alert_ids]
        cur_p = self.state_raw.get("progress", {})
        cur_iss = self.state_raw.get("issues", {})
        return {
            "since": since_ms,
            "files": journal_events,
            "commits": commits_out,
            "alerts": alerts_out,
            "progress": {
                "from": bs.get("progress") if bs else None,
                "to": {"made": cur_p.get("made", 0), "total": cur_p.get("total", 0)},
            },
            "issues": {
                "from": bs.get("issues") if bs else None,
                "to": {
                    "total": cur_iss.get("total", 0),
                    "open": cur_iss.get("open", 0),
                    "high_open": cur_iss.get("high_open", 0),
                },
            },
            "alerts_new": alerts_new,
        }

    def known_ids(self, mode):
        """获取项目登记的所有文档编号集合并做权限剔除。"""
        docs = self.state_raw.get("progress", {}).get("docs", [])
        if mode == "client":
            return {d["id"] for d in docs if d.get("client", True) and d["id"] != "··"}
        return {d["id"] for d in docs}


LIVE = None


def live_init(root, interval=1.0):
    """初始化全局监听中心单例并启动监控线程。"""
    global LIVE
    hub = LiveHub(root, interval)
    hub.start()
    LIVE = hub
    return hub

_LIVE_SSE_MAX_CONNS = 8
_LIVE_SSE_LOCK = threading.Lock()
_LIVE_SSE_COUNT = 0
_LIVE_BRIEF_LOCK = threading.Lock()

def _clean_err_url(msg):
    """移除报错文本中可能包含的网址与地址信息"""
    if not msg:
        return ""
    return re.sub(r'https?://[^\s]+', '[URL]', str(msg))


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
            env_key = os.environ.get(_prov()["env"], "").strip() or _saved_key()   # [审核 F133]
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
                "version": "9.5",
                "live": self._live_health(),   # [I14c] v9.5
                "kb": {"client": kb_get("client") is not None, "full": (kb_get("full") or None) is not None and kb_get("full").mode == "full"},   # [I12c] 只报告有没有索引，不含内容
                "upstream_host": CONFIG["upstream_host"],
                "key_ready": bool(os.environ.get(_prov()["env"], "").strip() or _saved_key()),   # [审核 F133] 只报告有没有
                "model": CONFIG.get("model", ""),
                "provider": CONFIG.get("provider", "glm"),   # [审核 F136]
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

        if path in ("/v1/live", "/v1/events"):   # [I14b] v9.5 实时快照 / 事件流（同一白名单）
            if not self._guard_ai():
                return
            if path == "/v1/live":
                self._api_live(parsed.query)
            else:
                self._api_events(parsed.query)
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

        if path in ("/v1/brief", "/v1/explain"):   # [I14b] v9.5 简报 / 卡点解释（同一白名单）
            if not self._guard_ai():
                return
            if path == "/v1/brief":
                self._api_brief()
            else:
                self._api_explain()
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

    # ===== v9.5 实时事件 / 简报 / 卡点解释接口方法（Gemini 生成，I14 拼接）=====
    def _live_mode(self, value):
        """规约客户端传入的访问模式参数"""
        if isinstance(value, str) and value.strip().lower() in ("internal", "full"):
            return value.strip().lower()
        return "client"

    def _api_live(self, query_string):
        """处理实时状态快照请求并返回 JSON 响应"""
        try:
            params = urllib.parse.parse_qs(query_string or "")
            mode = self._live_mode(params.get("mode", ["client"])[0] if params.get("mode") else "client")
            if LIVE is None:
                today_str = time.strftime("%Y-%m-%d", time.localtime())
                return self._send_json(200, {
                    "ok": True,
                    "watching": False,
                    "root": None,
                    "git": False,
                    "today": today_str,
                    "state": None,
                    "commits": [],
                    "alerts": [],
                    "recent": []
                })
            return self._send_json(200, LIVE.snapshot(mode))
        except Exception:
            return self._send_json(200, {"ok": False, "error": "服务内部错误"})

    def _api_events(self, query_string):
        """建立实时事件流长连接并分发状态推送"""
        global _LIVE_SSE_COUNT
        try:
            params = urllib.parse.parse_qs(query_string or "")
            mode = self._live_mode(params.get("mode", ["client"])[0] if params.get("mode") else "client")

            with _LIVE_SSE_LOCK:
                if _LIVE_SSE_COUNT >= _LIVE_SSE_MAX_CONNS:
                    return self._send_json(429, {"ok": False, "error": "事件流连接过多"})
                _LIVE_SSE_COUNT += 1

            q = None
            try:
                self._sse_begin()
                if LIVE is None:
                    today_str = time.strftime("%Y-%m-%d", time.localtime())
                    empty_snap = {
                        "ok": True, "watching": False, "root": None, "git": False,
                        "today": today_str, "state": None, "commits": [], "alerts": [], "recent": []
                    }
                    self._sse_send({"type": "hello", "t": live_now_ms(), "snapshot": empty_snap})
                    self._sse_send({"type": "end", "reason": "未配置项目文件夹"})
                    return

                q = LIVE.subscribe()
                hello_ev = {"type": "hello", "t": live_now_ms(), "snapshot": LIVE.snapshot(mode)}
                if not self._sse_send(hello_ev):
                    return

                max_duration = 6 * 3600
                start_time = time.time()

                while True:
                    if time.time() - start_time >= max_duration:
                        self._sse_send({"type": "end", "reason": "重连"})
                        break
                    try:
                        ev = q.get(timeout=15.0)
                        filtered = LIVE.filter_event(ev, mode)
                        if filtered is not None:
                            if not self._sse_send(filtered):
                                break
                    except Exception as e:
                        if e.__class__.__name__ == "Empty":
                            if not self._sse_send({"type": "ping", "t": live_now_ms()}):
                                break
                        else:
                            break
            finally:
                if q is not None and LIVE is not None:
                    try:
                        LIVE.unsubscribe(q)
                    except Exception:
                        pass
                self.close_connection = True
                try:
                    self._sse_end()
                except Exception:
                    pass
                with _LIVE_SSE_LOCK:
                    _LIVE_SSE_COUNT = max(0, _LIVE_SSE_COUNT - 1)
        except Exception:
            self.close_connection = True

    def _live_upstream_text(self, prompt, model):
        """向上游发送请求获取文本响应并在遇到限流时自动退避重试"""
        delays = [1.5, 2.5, 3.5, 4.5]
        target_model = model or CONFIG.get("model")
        t0 = time.time()
        attempt = 0
        last_err = ""
        while True:
            cancel_ev = threading.Event()
            res = self._upstream_stream(prompt, target_model, cancel_ev, None)
            if res.get("ok"):
                cost_ms = int((time.time() - t0) * 1000)
                return True, res.get("text") or "", res.get("usage"), cost_ms, ""
            err_str = str(res.get("error") or "")
            last_err = _clean_err_url(err_str)
            if "429" in err_str and attempt < len(delays):
                time.sleep(delays[attempt])
                attempt += 1
                continue
            cost_ms = int((time.time() - t0) * 1000)
            return False, "", res.get("usage"), cost_ms, last_err

    def _api_brief(self):
        """汇总近期项目变化并调用上游生成中文语音简报"""
        try:
            body = self._read_json_body()
            if body is None:
                return
            mode = self._live_mode(body.get("mode"))
            model = body.get("model")
            peek = bool(body.get("peek"))

            if LIVE is None:
                return self._send_json(200, {
                    "ok": False,
                    "error": "本机服务没有监听项目文件夹（启动时加 --watch 或在服务旁放 project 文件夹）"
                })

            bs = LIVE.brief_state()
            since = bs.get("t") if (bs and isinstance(bs, dict)) else None
            facts = LIVE.facts_since(since, mode)

            if peek:
                return self._send_json(200, {
                    "ok": True,
                    "since": since,
                    "facts": facts,
                    "text": "",
                    "sentences": [],
                    "ms": 0,
                    "usage": None,
                    "model": None
                })

            acquired = _LIVE_BRIEF_LOCK.acquire(blocking=False)
            if not acquired:
                return self._send_json(200, {"ok": False, "error": "已有一个简报在生成，请稍候"})

            try:
                prompt_lines = [
                    "你是项目进度播报员。下面是本项目自上次简报以来的真实变化（JSON）。",
                    "请写一段口语化的中文语音简报：3 到 5 句，总长不超过 120 个汉字（朗读约 30 秒内）；",
                    "第一句说总体进度（用 progress.to 的 已出/总数，如有 from 说明变化）；",
                    "然后按重要性说：新增或修改的文档（必须写出文档编号，如 SC-08）、新的提交、卡点（说规则名和对象）、问题数变化；",
                    "没有变化就如实说「自上次简报以来没有新变化」。",
                    "只依据给出的事实，不编造，不写金额、人名、公司名；编号用半角，如 GV-06；不要用 Markdown、不要列表符号、不要引号。只输出简报正文。"
                ]
                if mode == "client":
                    prompt_lines.append("这是给客户看的版本：不提内部文件名称。")
                prompt_lines.append(json.dumps(facts, ensure_ascii=False, separators=(",", ":")))
                full_prompt = "\n".join(prompt_lines)

                ok, raw_text, usage, ms, err = self._live_upstream_text(full_prompt, model)
                if not ok:
                    return self._send_json(200, {
                        "ok": False,
                        "error": "生成简报失败：" + (err or "上游响应异常"),
                        "facts": facts
                    })

                clean_text = raw_text.strip()
                clean_text = re.sub(r'[*#`>]', '', clean_text)
                clean_text = re.sub(r'^\s*[-+*]\s+', '', clean_text, flags=re.MULTILINE).strip()

                raw_parts = re.split(r'([。！？!?\n]+)', clean_text)
                sentences = []
                known = set(LIVE.known_ids(mode)) if LIVE else set()
                _gate_miss = {g.get("id"): [x for x in g.get("missing", []) if x in known] for g in (LIVE.state_raw.get("gates", []) if LIVE else [])}   # [审核 F113]

                for i in range(0, len(raw_parts) - 1, 2):
                    s = (raw_parts[i] + raw_parts[i + 1]).strip()
                    if s:
                        matched_ids = []
                        for m in LIVE_ID_RE.finditer(s):
                            doc_id = m.group(1) if m.groups() else m.group(0)
                            if doc_id in known and doc_id not in matched_ids:
                                matched_ids.append(doc_id)
                        for _g in re.findall(r"(?<![A-Za-z0-9])(G\d)(?![0-9])", s):   # [审核 F113]
                            for _x in _gate_miss.get(_g, []):
                                if _x not in matched_ids:
                                    matched_ids.append(_x)
                        sentences.append({"text": s, "ids": matched_ids})
                        if len(sentences) >= 8:
                            break

                if len(raw_parts) % 2 == 1 and raw_parts[-1].strip() and len(sentences) < 8:
                    s = raw_parts[-1].strip()
                    matched_ids = []
                    for m in LIVE_ID_RE.finditer(s):
                        doc_id = m.group(1) if m.groups() else m.group(0)
                        if doc_id in known and doc_id not in matched_ids:
                            matched_ids.append(doc_id)
                    sentences.append({"text": s, "ids": matched_ids})

                LIVE.save_brief_state(live_now_ms())
                target_model = model or CONFIG.get("model")
                return self._send_json(200, {
                    "ok": True,
                    "since": since,
                    "facts": facts,
                    "text": clean_text,
                    "sentences": sentences,
                    "ms": ms,
                    "usage": usage,
                    "model": target_model
                })
            finally:
                _LIVE_BRIEF_LOCK.release()
        except Exception:
            return self._send_json(200, {"ok": False, "error": "服务内部错误"})

    def _api_explain(self):
        """调用上游针对指定阻断卡点生成简要成因与处置指引"""
        try:
            body = self._read_json_body()
            if body is None:
                return
            mode = self._live_mode(body.get("mode"))
            alert_id = body.get("id")
            model = body.get("model")

            if LIVE is None or not alert_id:
                return self._send_json(200, {"ok": False, "error": "没有这条卡点（可能已经解除）"})

            target_alert = LIVE.alert(alert_id)
            if target_alert is None:
                return self._send_json(200, {"ok": False, "error": "没有这条卡点（可能已经解除）"})

            client_docs = LIVE.state_raw.get("client_docs", set()) if getattr(LIVE, "state_raw", None) else set()
            filtered_alert = live_filter_alert(target_alert, client_docs, mode)
            if not filtered_alert:
                return self._send_json(200, {"ok": False, "error": "没有这条卡点（可能已经解除）"})

            alert_json = json.dumps(filtered_alert, ensure_ascii=False, separators=(",", ":"))
            prompt = (
                "下面是项目看板上的一条卡点（规则自动从真实文件算出）。"
                "用一句中文（不超过 60 个汉字）说明它为什么重要、下一步该谁做什么。"
                "不编造事实，不写金额、人名，只输出这一句。\n" + alert_json
            )

            ok, raw_text, usage, ms, err = self._live_upstream_text(prompt, model)
            if not ok:
                return self._send_json(200, {"ok": False, "error": "解释卡点失败：" + (err or "上游响应异常")})

            lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
            first_line = lines[0] if lines else ""
            clean_text = re.sub(r'[*#`>]', '', first_line).strip()
            clean_text = clean_text[:80]

            return self._send_json(200, {"ok": True, "text": clean_text, "ms": ms})
        except Exception:
            return self._send_json(200, {"ok": False, "error": "服务内部错误"})

    def _live_health(self):
        """获取当前服务监听与版本控制模块的健康状态字典"""
        if LIVE is None:
            return {"watching": False, "git": False}
        is_watching = bool(getattr(LIVE, "watching", False))
        is_git = False
        git_obj = getattr(LIVE, "git", None)
        if git_obj and hasattr(git_obj, "available"):
            try:
                is_git = bool(git_obj.available())
            except Exception:
                is_git = False
        return {"watching": is_watching, "git": is_git}

    def _static_blocked(self, parts):
        if not parts:
            return False
        if parts[0] == "kb":   # [审核 F81] 知识库索引只经接口按版本提供
            return True
        if parts[0] in ("project", ".workbench") or any(p.startswith(".") for p in parts):   # [I14e] v9.5 项目文件夹与隐藏目录不提供静态访问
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


# ===== [审核 F136] AI 接口提供方：glm（默认，智谱开放平台）/ penguin =====
PROVIDERS = {
    "glm": {"upstream": "https://open.bigmodel.cn/api/paas/v4", "model": "glm-4-flash", "env": "ZHIPU_API_KEY",
            "key_file": "zhipu_key.txt", "label": "智谱 GLM", "models": ["glm-4-flash", "glm-4-flash-250414", "glm-4.5-flash", "glm-4.7-flash"]},
    "penguin": {"upstream": "https://go.penguin.ooo/api/v1", "model": "gemini-3.8-flash", "env": "PENGUIN_GO_KEY",
                "key_file": "penguin_key.txt", "label": "Penguin Go"},
}


def _prov():
    return PROVIDERS.get(CONFIG.get("provider", "glm"), PROVIDERS["glm"])


def _key_path(name=None):
    return os.path.join(os.path.expanduser("~"), ".neural_workbench", (PROVIDERS[name]["key_file"] if name else _prov()["key_file"]))


class _GlmStream:
    """把智谱 OpenAI 兼容的流式回包，翻译成工作台原有的流式事件（event_type=delta/stop）。"""
    def __init__(self, resp):
        self._r = resp
        self.status = 200
        self.headers = {"Content-Type": "text/event-stream; charset=utf-8"}
        self._buf = b""
        self._done = False
        self._usage = None

    def _ev(self, obj):
        return ("data: " + json.dumps(obj, ensure_ascii=False) + "\n\n").encode("utf-8")

    def _fill(self):
        while not self._buf and not self._done:
            line = self._r.readline()
            if not line:
                self._buf += self._ev({"event_type": "stop", "usage_metadata": self._usage or {}}) + b"data: [DONE]\n\n"
                self._done = True
                break
            s = line.decode("utf-8", errors="replace").strip()
            if not s.startswith("data:"):
                continue
            d = s[5:].strip()
            if d == "[DONE]":
                continue
            try:
                j = json.loads(d)
            except Exception:
                continue
            if j.get("error"):
                self._buf += self._ev({"error": j.get("error")})
                continue
            u = j.get("usage")
            if u:
                self._usage = {"prompt_tokens": u.get("prompt_tokens", 0), "response_tokens": u.get("completion_tokens", 0),
                               "thoughts_tokens": 0, "cached_tokens": (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0)}
            for ch in j.get("choices") or []:
                t = (ch.get("delta") or {}).get("content") or ""
                if t:
                    self._buf += self._ev({"event_type": "delta", "content_items": [{"type": "text.delta", "text": t}]})

    def readline(self):
        self._fill()
        i = self._buf.find(b"\n")
        if i < 0:
            out, self._buf = self._buf, b""
        else:
            out, self._buf = self._buf[:i + 1], self._buf[i + 1:]
        return out

    def read1(self, n=8192):
        self._fill()
        out, self._buf = self._buf[:n], self._buf[n:]
        return out

    read = read1

    def close(self):
        try:
            self._r.close()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class _Body:
    def __init__(self, b):
        self._b = b
        self.status = 200
        self.headers = {"Content-Type": "application/json; charset=utf-8"}

    def read(self, *a):
        b, self._b = self._b, b""
        return b

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


def _to_openai_messages(msgs):
    out = []
    for m in msgs or []:
        role = m.get("role", "user")
        role = {"ai": "assistant", "model": "assistant"}.get(role, role)
        if role not in ("system", "user", "assistant"):
            role = "user"
        if isinstance(m.get("content"), str):
            text = m["content"]
        else:
            text = "".join(it.get("text", "") for it in (m.get("content_items") or []) if "thinking" not in it.get("type", ""))
        out.append({"role": role, "content": text})
    return out or [{"role": "user", "content": ""}]


_orig_urlopen = urllib.request.urlopen


def _urlopen(req, *a, **kw):
    """[审核 F136] provider=glm 时拦截发往上游 /stream 与 /models 的请求，翻译成智谱接口。其余请求原样放行。"""
    if CONFIG.get("provider", "glm") != "glm" or not isinstance(req, urllib.request.Request):
        return _orig_urlopen(req, *a, **kw)
    base = CONFIG["upstream"].rstrip("/")
    url = req.full_url
    if not url.startswith(base):
        return _orig_urlopen(req, *a, **kw)
    if url == base + "/models":
        ids = PROVIDERS["glm"]["models"]
        return _Body(json.dumps({"object": "list", "data": [{"id": i, "object": "model"} for i in ids]}).encode("utf-8"))
    if url == base + "/stream":
        try:
            p = json.loads((req.data or b"{}").decode("utf-8"))
        except Exception:
            p = {}
        model = p.get("model") or CONFIG["model"]
        if not str(model).lower().startswith("glm"):   # 页面里残留的旧模型名（如 gemini-3.8-flash）统一换成默认 GLM 模型
            model = CONFIG["model"]
        body = {"model": model, "messages": _to_openai_messages(p.get("messages")), "stream": True,
                "stream_options": {"include_usage": True}}
        if p.get("system"):
            body["messages"].insert(0, {"role": "system", "content": str(p["system"])})
        r2 = urllib.request.Request(base + "/chat/completions", data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST")
        r2.add_header("Content-Type", "application/json; charset=utf-8")
        r2.add_header("Accept", "text/event-stream")
        auth = req.get_header("Authorization") or req.headers.get("Authorization") if hasattr(req, "headers") else None
        if auth:
            r2.add_header("Authorization", auth)
        return _GlmStream(_orig_urlopen(r2, *a, **kw))
    return _orig_urlopen(req, *a, **kw)


urllib.request.urlopen = _urlopen

KEY_FILE = os.path.join(os.path.expanduser("~"), ".neural_workbench", "penguin_key.txt")   # [审核 F133]（F136 起改用 _key_path()，按提供方分文件）


def _saved_key():
    try:
        with open(_key_path(), encoding="utf-8") as f:   # [审核 F136]
            return f.read().strip()
    except Exception:
        return ""


def _ensure_key(reset=False):
    if os.environ.get(_prov()["env"], "").strip() and not reset:   # [审核 F136]
        return "env"
    # [审核 F136] 迁移：12-14 版只有 penguin_key.txt；若里面存的其实是智谱 Key（不含 Penguin 前缀），搬到 zhipu_key.txt
    if CONFIG.get("provider", "glm") == "glm" and not _saved_key() and not reset:
        try:
            with open(_key_path("penguin"), encoding="utf-8") as f:
                old = f.read().strip()
            if old and ("e" + "p_") not in old:
                os.makedirs(os.path.dirname(_key_path()), exist_ok=True)
                with open(_key_path(), "w", encoding="utf-8") as f:
                    f.write(old)
                os.remove(_key_path("penguin"))
                print("已把之前保存的智谱密钥移到 " + _key_path())
        except Exception:
            pass
    if _saved_key() and not reset:
        return "file"
    if not (sys.stdin and sys.stdin.isatty()):
        return ""
    import getpass
    print("首次使用：请粘贴" + _prov()["label"] + " API Key 后按回车（只保存在本机 " + _key_path() + "，输入时不显示；直接回车跳过）")
    try:
        k = getpass.getpass("密钥：").strip()
    except Exception:
        k = ""
    if not k:
        return ""
    os.makedirs(os.path.dirname(_key_path()), exist_ok=True)
    with open(_key_path(), "w", encoding="utf-8") as f:
        f.write(k)
    try:
        os.chmod(_key_path(), 0o600)
    except Exception:
        pass
    print("已保存。以后启动自动使用，不用再填。")
    return "file"


def main():
    parser = argparse.ArgumentParser(description="AI 智能工作台 v9 本地服务")
    parser.add_argument("--host", default="127.0.0.1", help="绑定地址 (默认: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=25753, help="监听端口 (默认: 25753)")
    parser.add_argument("--provider", default="glm", choices=["glm", "penguin"], help="AI 接口提供方（默认 glm 智谱；penguin 为原接口）")   # [审核 F136]
    parser.add_argument("--upstream", default="", help="上游接口基础地址（默认按提供方）")
    parser.add_argument("--root", default=os.path.dirname(os.path.abspath(__file__)), help="静态根目录")
    parser.add_argument("--model", default="", help="缺省模型（默认按提供方：glm-4-flash / gemini-3.8-flash）")
    parser.add_argument("--open", action="store_true", help="启动后使用浏览器自动打开首页")
    parser.add_argument("--reset-key", action="store_true", help="重新填写本机保存的 AI 接口密钥")   # [审核 F133]
    parser.add_argument("--watch", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "project"), help="监听的项目文件夹（默认: 服务旁的 project）")   # [I14d] v9.5

    args = parser.parse_args()

    CONFIG["host"] = args.host
    CONFIG["port"] = args.port
    CONFIG["provider"] = args.provider   # [审核 F136]
    CONFIG["upstream"] = (args.upstream or PROVIDERS[args.provider]["upstream"]).rstrip("/")
    CONFIG["root"] = os.path.realpath(args.root)
    CONFIG["model"] = args.model or PROVIDERS[args.provider]["model"]
    CONFIG["upstream_host"] = urllib.parse.urlsplit(CONFIG["upstream"]).netloc

    try:
        server = ThreadingHTTPServer((CONFIG["host"], CONFIG["port"]), WorkbenchHandler)
    except OSError as e:
        if e.errno in (48, 98, 10048):
            sys.stderr.write(f"【错误】端口 {CONFIG['port']} 已被占用，请先关闭占用进程或使用其他端口。\n")
        else:
            sys.stderr.write(f"【错误】服务启动失败: {e}\n")
        sys.exit(1)

    CONFIG["watch"] = os.path.realpath(args.watch)   # [I14d] v9.5 启动项目文件夹监听（文件夹不存在时等待它出现）
    live_init(CONFIG["watch"], 1.0)
    url = f"http://{CONFIG['host']}:{CONFIG['port']}/"
    print(f"本地服务已启动: {url}")
    print(f"AI 接口：{_prov()['label']}（{CONFIG['upstream']}），默认模型 {CONFIG['model']}")   # [审核 F136]
    _src = _ensure_key(args.reset_key)   # [审核 F133]
    print({"env": "AI 密钥：使用环境变量", "file": "AI 密钥：已从本机读取，页面无需填写"}.get(_src, "AI 密钥：未设置（重新运行加 --reset-key 填写，或在页面设置里填）"))
    print(f"项目文件夹监听：{CONFIG['watch']}" + ("" if os.path.isdir(CONFIG["watch"]) else "（尚不存在，创建后自动开始）"))   # [I14d]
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
