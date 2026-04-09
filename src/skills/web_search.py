# -*- coding: utf-8 -*-
"""
Skill: web.search
联网搜索 — 让白鹿能搜索互联网获取实时信息。

实现方式：
  阿里云信息查询服务（IQS）联网搜索 API
  - 专用搜索 API，简单可靠
  - 调用阿里云 cloud-iqs.aliyuncs.com

工作流程：
  用户问实时问题 → LLM 决策 web.search → 调用 IQS 搜索 → 返回搜索结果摘要

支持场景：
  - "今天深圳天气怎么样"（实时天气）
  - "最近有什么好看的电影"（实时推荐）
  - "XXX 是什么"（知识查询）
  - "帮我查一下 Python 3.12 有什么新特性"（技术查询）
  - "最近的科技新闻"（新闻资讯）
"""
import sys
import requests
from datetime import datetime, timezone, timedelta

BEIJING_TZ = timezone(timedelta(hours=8))


def _log(msg):
    ts = datetime.now(BEIJING_TZ).strftime("%H:%M:%S")
    print(f"{ts} {msg}", file=sys.stderr, flush=True)


def execute(params, state, ctx):
    """
    web.search — 联网搜索（阿里云 IQS API）

    params:
        query: str — 搜索关键词/问题
        detailed: bool — 是否需要详细结果（默认 false）

    returns:
        {"success": bool, "reply": str}
    """
    from config import IQS_API_KEY, IQS_BASE_URL, QWEN_API_KEY

    query = (params.get("query") or "").strip()
    detailed = params.get("detailed", False)

    if not query:
        return {"success": False, "reply": "想搜什么呢？告诉我你想查的内容~"}

    if not IQS_API_KEY:
        _log("[web.search] IQS_API_KEY 未配置，联网搜索不可用")
        return {"success": False, "reply": "联网搜索暂不可用（未配置 API Key），请配置 IQS_API_KEY 后重试~"}

    _log(f"[web.search] 开始搜索: query={query}")

    # ============ 第一步：调用 IQS 搜索 ============
    search_url = f"{IQS_BASE_URL}/search/unified"
    headers = {
        "Authorization": f"Bearer {IQS_API_KEY}",
        "Content-Type": "application/json",
    }
    search_data = {
        "query": query,
        "engineType": "Generic",
        "top_n": 5 if not detailed else 10,
        "contents": {
            "mainText": True,
            "summary": True,
            "rerankScore": True,
        },
    }

    try:
        t0 = _now_ts()
        resp = requests.post(search_url, headers=headers, json=search_data, timeout=30)
        elapsed = _now_ts() - t0

        if resp.status_code != 200:
            _log(f"[web.search] IQS API 错误: {resp.status_code} - {resp.text[:200]}")
            return {"success": False, "reply": "搜索服务暂时不可用，稍后再试~"}

        result = resp.json()
        _log(f"[web.search] IQS 响应: {elapsed:.1f}s, {str(result)[:200]}")

        # 解析 IQS 返回结果
        # IQS 返回格式: {"requestId": "...", "pageItems": [{"title": "", "link": "", "snippets": [{"snippet": ""}]}]}
        items = []
        if "pageItems" in result:
            items = result["pageItems"]
        elif "result" in result and "items" in result["result"]:
            items = result["result"]["items"]
        elif "data" in result:
            items = result.get("data", [])
        elif isinstance(result, list):
            items = result

        if not items:
            _log(f"[web.search] 未找到搜索结果: {str(result)[:200]}")
            return {"success": False, "reply": "没找到相关内容，试试换个关键词？"}

        # 格式化搜索结果
        sources = []
        answer_parts = []

        for i, item in enumerate(items[:5], 1):
            title = item.get("title", item.get("name", ""))
            url = item.get("url", item.get("link", ""))
            # 提取摘要：优先从 snippets 取 snippet，否则尝试直接 content
            snippets = item.get("snippets", [])
            if snippets:
                first = snippets[0]
                content = first.get("snippet") if isinstance(first, dict) else str(first)
            else:
                content = item.get("content", item.get("summary", ""))
            score = item.get("rerankScore") or item.get("score", "")

            if not content and not title:
                continue

            # 截取摘要（保留核心内容）
            if content and len(content) > 300:
                content = content[:300] + "..."

            if detailed:
                score_str = f"（相关度 {score:.2f}）" if isinstance(score, float) else ""
                answer_parts.append(f"{i}. **{title}** {score_str}\n   {content}\n   🔗 {url}")
            else:
                answer_parts.append(f"• {title}：{content[:150]}..." if len(content) > 150 else f"• {title}：{content}")
                if url:
                    sources.append(url)

        if not answer_parts:
            return {"success": False, "reply": "搜索结果解析失败，试试换个关键词？"}

        if detailed:
            reply = f"🔍 为你找到了以下相关信息：\n\n" + "\n\n".join(answer_parts)
            reply += f"\n\n💡 共找到 {len(items)} 条结果"
        else:
            reply = "🔍 " + "\n".join(answer_parts[:3])
            if sources:
                reply += f"\n\n📎 参考来源：{sources[0]}"

        _log(f"[web.search] 搜索完成: {elapsed:.1f}s, {len(items)} 条结果")

        return {"success": True, "reply": reply}

    except requests.exceptions.Timeout:
        _log("[web.search] IQS 请求超时")
        return {"success": False, "reply": "搜索超时了，网络可能不太好，再试一次？"}
    except Exception as e:
        _log(f"[web.search] 异常: {e}")
        return {"success": False, "reply": "搜索遇到问题了，稍后再试~"}


def _now_ts():
    import time
    return time.time()


# ============ Skill 热加载注册表 ============
SKILL_REGISTRY = {
    "web.search": execute,
}
