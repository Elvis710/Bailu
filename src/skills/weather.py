# -*- coding: utf-8 -*-
"""
Skill: weather
天气查询 — 获取指定城市的实时天气信息。

实现方式：
  心知天气 API（Seniverse）
  - 免费版支持 400次/小时，足够个人使用
  - 国内网络稳定，响应快
  - 支持实时天气、空气质量、生活指数

工作流程：
  用户问天气 → 提取城市名 → 调用心知天气 API → 返回格式化天气信息

支持场景：
  - "今天北京天气怎么样"
  - "深圳明天会下雨吗"
  - "查询上海的空气质量"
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
    weather — 天气查询

    params:
        city: str — 城市名称（如"北京"、"上海"）
        days: int — 预报天数（1-3，默认1）

    returns:
        {"success": bool, "reply": str}
    """
    from config import WEATHER_API_KEY, WEATHER_CITY

    # 获取城市参数
    city = (params.get("city") or "").strip()
    if not city:
        # 尝试从 state 获取用户设置的城市
        city = state.get("weather_city", "") if state else ""
    if not city:
        city = WEATHER_CITY  # 使用默认城市

    days = min(max(params.get("days", 1), 1), 3)  # 限制 1-3 天

    if not WEATHER_API_KEY:
        _log(f"[weather] 未配置心知天气 API Key, WEATHER_API_KEY={WEATHER_API_KEY!r}")
        return {
            "success": False,
            "reply": "天气功能暂未配置，请联系管理员开启~"
        }

    _log(f"[weather] 查询天气: city={city}, days={days}")

    try:
        # 心知天气 API v3
        url = "https://api.seniverse.com/v3/weather/daily.json"
        params_api = {
            "key": WEATHER_API_KEY,
            "location": city,
            "language": "zh-Hans",
            "unit": "c",
            "start": 0,
            "days": days,
        }

        resp = requests.get(url, params=params_api, timeout=10)

        if resp.status_code != 200:
            _log(f"[weather] API 错误: {resp.status_code} - {resp.text[:200]}")
            return {
                "success": False,
                "reply": f"查询天气出错了，可能是城市名称不对（{city}）~"
            }

        data = resp.json()

        if "results" not in data or not data["results"]:
            return {
                "success": False,
                "reply": f"没有找到 {city} 的天气信息，检查一下城市名称？"
            }

        # 解析天气数据
        result = data["results"][0]
        location = result["location"]["name"]
        daily = result["daily"]

        # 构建回复
        lines = [f"🌤️ {location}天气预报"]

        for day in daily:
            date = day["date"][5:]  # 去掉年份，显示 MM-DD
            text_day = day["text_day"]
            text_night = day["text_night"]
            high = day["high"]
            low = day["low"]
            wind = day["wind_direction"]
            wind_scale = day["wind_scale"]

            # 天气图标
            icon = _get_weather_icon(text_day)

            if text_day == text_night:
                weather_text = text_day
            else:
                weather_text = f"{text_day}转{text_night}"

            lines.append(
                f"\n{icon} {date} {weather_text}"
                f"\n   气温 {low}°C ~ {high}°C"
                f"\n   风力 {wind}{wind_scale}级"
            )

        reply = "\n".join(lines)

        _log(f"[weather] 查询成功: {location}, {len(daily)}天")
        return {"success": True, "reply": reply}

    except requests.exceptions.Timeout:
        _log("[weather] 请求超时")
        return {"success": False, "reply": "天气查询超时了，网络可能不太好~"}
    except Exception as e:
        _log(f"[weather] 异常: {e}")
        return {"success": False, "reply": "查询天气遇到问题了，稍后再试~"}


def _get_weather_icon(text):
    """根据天气文本返回对应的 emoji"""
    icon_map = {
        "晴": "☀️",
        "多云": "⛅",
        "阴": "☁️",
        "小雨": "🌦️",
        "中雨": "🌧️",
        "大雨": "⛈️",
        "暴雨": "⛈️",
        "雷阵雨": "⛈️",
        "雪": "🌨️",
        "小雪": "🌨️",
        "中雪": "🌨️",
        "大雪": "❄️",
        "雾": "🌫️",
        "霾": "😷",
        "沙尘": "🌪️",
        "扬沙": "🌪️",
        "浮尘": "🌪️",
    }

    for key, icon in icon_map.items():
        if key in text:
            return icon

    return "🌡️"  # 默认图标


# ============ Skill 热加载注册表 ============
SKILL_REGISTRY = {
    "weather": execute,
}
