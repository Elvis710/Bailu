# -*- coding: utf-8 -*-
"""
白鹿 记忆管理（多用户版）
缓存按 user_id 分区，所有函数接收 UserContext。
"""
import time
import sys
import os
import copy
import threading
from config import RECENT_MESSAGES_LIMIT, PROMPT_CACHE_TTL, STATE_CACHE_TTL
import json as _json

def _log(msg):
    print(msg, file=sys.stderr, flush=True)


# ============ Prompt 缓存（按 file_path，多用户天然隔离）============
# O-003: SWR (Stale-While-Revalidate) 缓存策略
# - 先返回缓存（即使 stale），后台刷新
# - 大幅降低首次请求延迟

_TMP_CACHE_DIR = "/tmp/bailu_prompts"

class PromptCache:
    """Memory 文件缓存：内存 → /tmp 磁盘 → 本地文件（三级缓存 + SWR）"""

    def __init__(self):
        self._cache = {}  # {file_path: {"content": str, "expire_time": float, "swr_expire_time": float}}
        self._lock = threading.Lock()
        self._refreshing = set()  # 正在后台刷新的 key
        os.makedirs(_TMP_CACHE_DIR, exist_ok=True)

    def _tmp_path(self, file_path):
        safe = file_path.replace("/", "_").replace(" ", "_").replace(os.sep, "_")
        return os.path.join(_TMP_CACHE_DIR, safe)

    def get(self, file_path, io=None, swr=True):
        """读取文件内容（SWR 缓存）。
        swr=True: 启用 Stale-While-Revalidate，缓存过期后先返回旧值，后台刷新
        """
        now = time.time()

        # 1. 内存缓存（热数据）
        with self._lock:
            cached = self._cache.get(file_path)
        if cached:
            # 缓存仍热：直接返回
            if cached["expire_time"] > now:
                return cached["content"]
            # 缓存过期但 SWR 未过期：返回旧值 + 后台刷新
            if swr and cached.get("swr_expire_time", 0) > now:
                if file_path not in self._refreshing:
                    self._refreshing.add(file_path)
                    threading.Thread(
                        target=self._background_refresh,
                        args=(file_path, io),
                        daemon=True
                    ).start()
                _log(f"[PromptCache] SWR 命中（后台刷新）: {file_path}")
                return cached["content"]

        # 2. /tmp 磁盘缓存（温数据）
        tmp_file = self._tmp_path(file_path)
        disk_content = None
        try:
            if os.path.exists(tmp_file):
                mtime = os.path.getmtime(tmp_file)
                age = now - mtime
                if age < PROMPT_CACHE_TTL:
                    with open(tmp_file, "r", encoding="utf-8") as f:
                        disk_content = f.read()
                    # 更新内存缓存
                    with self._lock:
                        self._cache[file_path] = {
                            "content": disk_content,
                            "expire_time": now + PROMPT_CACHE_TTL,
                            "swr_expire_time": now + PROMPT_CACHE_TTL * 2  # SWR 窗口 = 2x TTL
                        }
                    return disk_content
                elif swr and age < PROMPT_CACHE_TTL * 2:
                    # SWR 窗口内：返回磁盘缓存 + 后台刷新
                    with open(tmp_file, "r", encoding="utf-8") as f:
                        disk_content = f.read()
                    with self._lock:
                        self._cache[file_path] = {
                            "content": disk_content,
                            "expire_time": now,  # 已过期，触发后台刷新
                            "swr_expire_time": now + PROMPT_CACHE_TTL * 2
                        }
                    if file_path not in self._refreshing:
                        self._refreshing.add(file_path)
                        threading.Thread(
                            target=self._background_refresh,
                            args=(file_path, io),
                            daemon=True
                        ).start()
                    _log(f"[PromptCache] 磁盘 SWR 命中（后台刷新）: {file_path}")
                    return disk_content
        except Exception:
            pass

        # 3. 回源读取（冷数据）
        _log(f"[PromptCache] 缓存未命中，回源读取: {file_path}")
        return self._fetch_and_cache(file_path, io)

    def _fetch_and_cache(self, file_path, io):
        """回源读取并更新缓存"""
        if io is None:
            from storage import create_storage
            io = create_storage()
        content = io.read_text(file_path) or ""
        now = time.time()
        with self._lock:
            self._cache[file_path] = {
                "content": content,
                "expire_time": now + PROMPT_CACHE_TTL,
                "swr_expire_time": now + PROMPT_CACHE_TTL * 2
            }
        # 写入 /tmp
        try:
            tmp_file = self._tmp_path(file_path)
            with open(tmp_file, "w", encoding="utf-8") as f:
                f.write(content)
        except Exception:
            pass
        return content

    def _background_refresh(self, file_path, io):
        """后台刷新缓存"""
        try:
            _log(f"[PromptCache] 后台刷新开始: {file_path}")
            self._fetch_and_cache(file_path, io)
            _log(f"[PromptCache] 后台刷新完成: {file_path}")
        except Exception as e:
            _log(f"[PromptCache] 后台刷新失败: {file_path}, {e}")
        finally:
            self._refreshing.discard(file_path)

    def invalidate(self, file_path=None):
        """清除缓存（全部或指定文件）"""
        with self._lock:
            if file_path:
                self._cache.pop(file_path, None)
                try:
                    tmp_file = self._tmp_path(file_path)
                    if os.path.exists(tmp_file):
                        os.remove(tmp_file)
                except Exception:
                    pass
            else:
                self._cache.clear()
                try:
                    for f in os.listdir(_TMP_CACHE_DIR):
                        os.remove(os.path.join(_TMP_CACHE_DIR, f))
                except Exception:
                    pass


_prompt_cache = PromptCache()


def load_memory(ctx):
    """加载某个用户的 memory.md"""
    return _prompt_cache.get(ctx.memory_file, io=ctx.IO)


# ============ 对话窗口管理 ============

def format_recent_messages(state):
    """从 state 中提取最近 N 条消息，格式化为文本。"""
    recent = state.get("recent_messages", [])[-RECENT_MESSAGES_LIMIT:]
    if not recent:
        return "（暂无最近对话）"

    lines = []
    for m in recent:
        role_val = m.get("role", "")
        if role_val == "system":
            lines.append(m.get("content", ""))
            continue
        role = "用户" if role_val == "user" else "白鹿"
        t = m.get("time", "")
        content = m.get("content", "")
        if len(content) > 500:
            content = content[:500] + "..."
        lines.append(f"[{t}] {role}: {content}")
    return "\n".join(lines)


def add_message_to_state(state, role, content):
    """往 state 的对话窗口中追加一条消息。"""
    from datetime import datetime, timezone, timedelta
    beijing_tz = timezone(timedelta(hours=8))
    now_str = datetime.now(beijing_tz).strftime("%Y-%m-%d %H:%M")

    messages = state.setdefault("recent_messages", [])
    messages.append({
        "role": role,
        "content": content[:1000],
        "time": now_str
    })

    if len(messages) > RECENT_MESSAGES_LIMIT:
        state["recent_messages"] = maybe_compress_messages(messages)


def maybe_compress_messages(messages):
    """对话压缩：保留最近 6 条原始消息，旧消息压缩为摘要（每条 100 字，总上限 800 字）。"""
    COMPRESS_KEEP_RECENT = 6  # 保留最近 6 条原始消息

    if len(messages) <= RECENT_MESSAGES_LIMIT:
        return messages

    to_compress = messages[:-COMPRESS_KEEP_RECENT]
    to_keep = messages[-COMPRESS_KEEP_RECENT:]

    summary_parts = []
    for m in to_compress:
        if m.get("role") == "system" and m.get("content", "").startswith("[对话摘要]"):
            summary_parts.append(m["content"])
            continue
        role = "用户" if m.get("role") == "user" else "白鹿"
        content = m.get("content", "")
        # 截取关键部分（保留足够语义）
        if len(content) > 200:
            content = content[:200] + "..."
        summary_parts.append(f"{role}: {content}")

    time_range = ""
    if to_compress:
        first_time = to_compress[0].get("time", "")
        last_time = to_compress[-1].get("time", "")
        if first_time and last_time:
            time_range = f"({first_time} ~ {last_time})"

    summary_text = f"[对话摘要] {time_range} " + " | ".join(summary_parts)
    if len(summary_text) > 1500:
        summary_text = summary_text[:1500] + "..."

    summary_msg = {
        "role": "system",
        "content": summary_text,
        "time": to_compress[-1].get("time", "") if to_compress else ""
    }

    result = [summary_msg] + to_keep
    _log(f"[记忆] 对话压缩: {len(to_compress)} 条 → 1 条摘要, 保留 {len(to_keep)} 条原始")
    return result


# ============ 长期记忆更新 ============

def apply_memory_updates(updates, ctx):
    """将 LLM 返回的 memory_updates 应用到该用户的 memory.md。"""
    if not updates:
        return

    memory_file = ctx.memory_file
    memory_text = ctx.IO.read_text(memory_file)
    if memory_text is None:
        _log(f"[记忆] 无法读取 memory.md ({ctx.user_id})，跳过记忆更新")
        return

    changed = False
    for item in updates:
        if isinstance(item, str):
            _log(f"[记忆] 跳过非法格式的 memory_update: {item[:50]}")
            continue
        if not isinstance(item, dict):
            continue
        section = item.get("section", "")
        action = item.get("action", "add")
        content = item.get("content", "")
        if not section or not content:
            continue

        section_header = f"## {section}"

        if action == "delete":
            if section_header not in memory_text:
                continue
            parts = memory_text.split(section_header, 1)
            before = parts[0]
            after = parts[1]
            next_idx = after.find("\n## ")
            section_body = after[:next_idx] if next_idx >= 0 else after
            rest = after[next_idx:] if next_idx >= 0 else ""
            keyword = content.lower()
            lines = section_body.split("\n")
            new_lines = [l for l in lines if keyword not in l.lower()]
            if len(new_lines) != len(lines):
                memory_text = before + section_header + "\n".join(new_lines) + rest
                changed = True
                _log(f"[记忆] 删除: section={section}, keyword={content}")
            continue

        if section_header in memory_text:
            if action == "add":
                dedup_key = content.split(":")[0].strip().lower() if ":" in content else content[:10].lower()
                parts = memory_text.split(section_header, 1)
                before = parts[0]
                after = parts[1]
                next_idx = after.find("\n## ")
                section_body = after[:next_idx] if next_idx >= 0 else after
                rest = after[next_idx:] if next_idx >= 0 else ""

                existing_lines = section_body.lower()
                if dedup_key in existing_lines:
                    _log(f"[记忆] 去重跳过: section={section}, key={dedup_key}")
                    continue

                memory_text = before + section_header + section_body.rstrip() + f"\n- {content}\n" + rest
                changed = True
            elif action == "update":
                parts = memory_text.split(section_header, 1)
                before = parts[0]
                after = parts[1]
                next_idx = after.find("\n## ")
                if next_idx >= 0:
                    rest = after[next_idx:]
                    memory_text = before + section_header + f"\n- {content}\n" + rest
                else:
                    memory_text = before + section_header + f"\n- {content}\n"
                changed = True
        else:
            memory_text = memory_text.rstrip() + f"\n\n{section_header}\n- {content}\n"
            changed = True

    if changed:
        ok = ctx.IO.write_text(memory_file, memory_text)
        if ok:
            _log(f"[记忆] memory.md 已更新 ({ctx.user_id}): {len(updates)} 条")
            _prompt_cache.invalidate(memory_file)
        else:
            _log(f"[记忆] memory.md 写入失败 ({ctx.user_id})")


# ============ State 缓存（按 user_id 分区，SWR 策略）============
# O-003: State 变化更频繁，用更短的 TTL + SWR 后台刷新

# {user_id: {"data": dict, "expire_time": float, "swr_expire_time": float}}
_state_cache = {}
_state_lock = threading.Lock()
_state_refreshing = set()


def read_state_cached(ctx, swr=True):
    """读取某个用户的 state（SWR 缓存）。
    swr=True: 启用 Stale-While-Revalidate，缓存过期后先返回旧值，后台刷新
    """
    uid = ctx.user_id
    now = time.time()

    # 1. 内存缓存（热数据）
    with _state_lock:
        cached = _state_cache.get(uid)
    if cached and cached["data"] is not None:
        # 缓存仍热：直接返回
        if cached["expire_time"] > now:
            _log(f"[State] 命中内存缓存 ({uid})")
            return copy.deepcopy(cached["data"])
        # 缓存过期但 SWR 未过期：返回旧值 + 后台刷新
        if swr and cached.get("swr_expire_time", 0) > now:
            if uid not in _state_refreshing:
                _state_refreshing.add(uid)
                threading.Thread(
                    target=_background_refresh_state,
                    args=(uid, ctx),
                    daemon=True
                ).start()
            _log(f"[State] SWR 命中（后台刷新）({uid})")
            return copy.deepcopy(cached["data"])

    # 2. /tmp 磁盘缓存（温数据）
    tmp_file = os.path.join(_TMP_CACHE_DIR, f"_state_{uid}.json")
    try:
        if os.path.exists(tmp_file):
            mtime = os.path.getmtime(tmp_file)
            age = now - mtime
            if age < STATE_CACHE_TTL:
                with open(tmp_file, "r", encoding="utf-8") as f:
                    data = _json.load(f)
                with _state_lock:
                    _state_cache[uid] = {
                        "data": data,
                        "expire_time": now + STATE_CACHE_TTL,
                        "swr_expire_time": now + STATE_CACHE_TTL * 2
                    }
                _log(f"[State] 命中 /tmp 缓存 ({uid})")
                return copy.deepcopy(data)
            elif swr and age < STATE_CACHE_TTL * 2:
                # SWR 窗口内：返回磁盘缓存 + 后台刷新
                with open(tmp_file, "r", encoding="utf-8") as f:
                    data = _json.load(f)
                with _state_lock:
                    _state_cache[uid] = {
                        "data": data,
                        "expire_time": now,  # 已过期，触发后台刷新
                        "swr_expire_time": now + STATE_CACHE_TTL * 2
                    }
                if uid not in _state_refreshing:
                    _state_refreshing.add(uid)
                    threading.Thread(
                        target=_background_refresh_state,
                        args=(uid, ctx),
                        daemon=True
                    ).start()
                _log(f"[State] 磁盘 SWR 命中（后台刷新）({uid})")
                return copy.deepcopy(data)
    except Exception:
        pass

    # 3. 回源读取（冷数据）
    _log(f"[State] 缓存未命中，回源读取 ({uid})")
    data = ctx.IO.read_json(ctx.state_file) or {}
    _update_state_cache(uid, data)
    return copy.deepcopy(data)


def _background_refresh_state(uid, ctx):
    """后台刷新 state 缓存"""
    try:
        _log(f"[State] 后台刷新开始 ({uid})")
        data = ctx.IO.read_json(ctx.state_file) or {}
        _update_state_cache(uid, data)
        _log(f"[State] 后台刷新完成 ({uid})")
    except Exception as e:
        _log(f"[State] 后台刷新失败 ({uid}): {e}")
    finally:
        _state_refreshing.discard(uid)


def _update_state_cache(uid, state):
    """更新某用户 state 的内存和 /tmp 缓存（SWR 策略）"""
    now = time.time()
    with _state_lock:
        _state_cache[uid] = {
            "data": state,
            "expire_time": now + STATE_CACHE_TTL,
            "swr_expire_time": now + STATE_CACHE_TTL * 2  # SWR 窗口 = 2x TTL
        }
    try:
        tmp_file = os.path.join(_TMP_CACHE_DIR, f"_state_{uid}.json")
        os.makedirs(_TMP_CACHE_DIR, exist_ok=True)
        with open(tmp_file, "w", encoding="utf-8") as f:
            _json.dump(state, f, ensure_ascii=False)
    except Exception:
        pass


def write_state_and_update_cache(state, ctx):
    """写入某用户的 state 并更新缓存"""
    ctx.IO.write_json(ctx.state_file, state)
    _update_state_cache(ctx.user_id, state)


def invalidate_all_caches():
    """清除所有缓存（定时任务用）"""
    _prompt_cache.invalidate()
    with _state_lock:
        _state_cache.clear()
    _log("[Memory] 全部缓存已清除")
