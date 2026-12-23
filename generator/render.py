#!/usr/bin/env python3
"""Render the Kindle dashboard (design B, "Minimal") to a 1072x1448 grayscale PNG.

Usage:
    python render.py               # live data (Open-Meteo + BBC RSS)
    python render.py --sample      # offline sample data, for testing the layout

Settings can be changed with environment variables (see CONFIG below).
"""
import json
import math
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Template
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ.get("OUT_DIR", HERE.parent / "out"))

CONFIG = {
    "city": os.environ.get("DASH_CITY", "Bayreuth"),
    "lat": float(os.environ.get("DASH_LAT", "49.948")),
    "lon": float(os.environ.get("DASH_LON", "11.578")),
    "tz": os.environ.get("DASH_TZ", "Europe/Berlin"),
    "news_rss": os.environ.get("DASH_NEWS_RSS", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    "fallback_headline": os.environ.get("DASH_FALLBACK", "Have a lovely day."),
}

# ---------------------------------------------------------------- weather
WMO = {
    0: ("Clear sky", "sun"), 1: ("Mainly clear", "partly"), 2: ("Partly cloudy", "partly"),
    3: ("Overcast", "cloud"), 45: ("Fog", "fog"), 48: ("Freezing fog", "fog"),
    51: ("Light drizzle", "rain"), 53: ("Drizzle", "rain"), 55: ("Heavy drizzle", "rain"),
    56: ("Freezing drizzle", "rain"), 57: ("Freezing drizzle", "rain"),
    61: ("Light rain", "rain"), 63: ("Rain", "rain"), 65: ("Heavy rain", "rain"),
    66: ("Freezing rain", "rain"), 67: ("Freezing rain", "rain"),
    71: ("Light snow", "snow"), 73: ("Snow", "snow"), 75: ("Heavy snow", "snow"), 77: ("Snow grains", "snow"),
    80: ("Rain showers", "rain"), 81: ("Rain showers", "rain"), 82: ("Heavy showers", "rain"),
    85: ("Snow showers", "snow"), 86: ("Snow showers", "snow"),
    95: ("Thunderstorm", "storm"), 96: ("Thunderstorm", "storm"), 99: ("Thunderstorm", "storm"),
}

_CLOUD = '<path d="M18 40h28a10 10 0 0 0 0-20 14 14 0 0 0-27-2A9 9 0 0 0 18 40z"/>'
ICONS = {
    "sun": '<circle cx="32" cy="32" r="12"/><path d="M32 6v8M32 50v8M6 32h8M50 32h8M13.6 13.6l5.7 5.7M44.7 44.7l5.7 5.7M13.6 50.4l5.7-5.7M44.7 19.3l5.7-5.7"/>',
    "partly": '<circle cx="24" cy="22" r="9"/><path d="M24 5v4M7 22h4M12 10l3 3M36 10l-3 3"/><path d="M22 48h26a9 9 0 0 0 0-18 12 12 0 0 0-23-1A8 8 0 0 0 22 48z" fill="#fff"/>',
    "cloud": _CLOUD,
    "fog": '<path d="M18 34h28a10 10 0 0 0 0-20 14 14 0 0 0-27-2A9 9 0 0 0 18 34z"/><path d="M12 44h40M16 52h32"/>',
    "rain": _CLOUD + '<path d="M24 47l-3 7M34 47l-3 7M44 47l-3 7"/>',
    "snow": _CLOUD + '<path d="M24 47v6M21 50h6M38 47v6M35 50h6"/>',
    "storm": _CLOUD + '<path d="M33 44l-6 9h8l-5 8"/>',
}


def weather_svg(kind: str, size: int = 120) -> str:
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 64 64" fill="none" stroke="#111" '
            f'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">{ICONS[kind]}</svg>')


def fetch(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "kindle-dashboard/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def get_weather():
    url = ("https://api.open-meteo.com/v1/forecast"
           f"?latitude={CONFIG['lat']}&longitude={CONFIG['lon']}"
           "&current=temperature_2m,weather_code"
           "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset"
           f"&timezone={CONFIG['tz']}&forecast_days=1")
    d = json.loads(fetch(url))
    cur, day = d["current"], d["daily"]
    return {
        "temp": cur["temperature_2m"], "code": cur["weather_code"],
        "tmax": day["temperature_2m_max"][0], "tmin": day["temperature_2m_min"][0],
        "rain": day["precipitation_probability_max"][0] or 0,
        "sunrise": day["sunrise"][0][-5:], "sunset": day["sunset"][0][-5:],
    }


def get_headline() -> str:
    root = ET.fromstring(fetch(CONFIG["news_rss"]))
    item = root.find("./channel/item/title")
    return item.text.strip() if item is not None and item.text else ""


# ---------------------------------------------------------------- moon
SYNODIC = 29.530588853
REF_NEW_MOON = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)


def moon_phase(now: datetime):
    age = ((now - REF_NEW_MOON).total_seconds() / 86400) % SYNODIC
    f = age / SYNODIC
    lit = (1 - math.cos(2 * math.pi * f)) / 2
    bounds = [(0.0339, "New moon"), (0.216, "Waxing crescent"), (0.284, "First quarter"),
              (0.466, "Waxing gibbous"), (0.534, "Full moon"), (0.716, "Waning gibbous"),
              (0.784, "Last quarter"), (0.966, "Waning crescent"), (1.01, "New moon")]
    name = next(n for b, n in bounds if f < b)
    return f, lit, name


def moon_svg(f: float, lit: float, size: int = 52) -> str:
    r, c = 28, 32
    rx = abs(1 - 2 * lit) * r
    waxing = f < 0.5
    crescent = lit < 0.5
    outer_sweep = 1 if waxing else 0
    inner_sweep = (0 if crescent else 1) if waxing else (1 if crescent else 0)
    path = (f"M{c} {c - r} A{r} {r} 0 0 {outer_sweep} {c} {c + r} "
            f"A{rx:.2f} {r} 0 0 {inner_sweep} {c} {c - r}Z")
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 64 64">'
            f'<circle cx="{c}" cy="{c}" r="{r}" fill="#111"/>'
            f'<path d="{path}" fill="#fff"/>'
            f'<circle cx="{c}" cy="{c}" r="{r}" fill="none" stroke="#111" stroke-width="2"/></svg>')


# ---------------------------------------------------------------- daily picks
def load(name):
    return json.loads((HERE / "data" / name).read_text(encoding="utf-8"))


def sky_text(today: date, sky: dict) -> str:
    for s in sky["showers"]:
        peak = date(today.year, s["month"], s["day"])
        delta = (peak - today).days
        if -1 <= delta <= 4:
            nxt = peak + timedelta(days=1)
            when = "tonight" if delta == 0 else f"on the night of {peak.day}–{nxt.day} {peak:%b}"
            return f"{s['name']} meteor shower peaks {when}. {s['dir']}"
    facts = sky["facts"]
    return facts[today.toordinal() % len(facts)]


def fmt_temp(t: float) -> str:
    v = round(t)
    return f"−{abs(v)}" if v < 0 else str(v)


def get_almanac(now):
    """Chinese lunar date + yi/ji almanac via cnlunar. Defensive: never raises."""
    try:
        import cnlunar
        import datetime as _dt
        lun = cnlunar.Lunar(_dt.datetime(now.year, now.month, now.day), godType="8char")
        month_cn = lun.lunarMonthCn.rstrip("大小")
        term = lun.todaySolarTerms
        term = term if term and term != "无" else ""
        yi = lun.goodThing[:5] or ["诸事不宜"]
        ji = lun.badThing[:5] or ["诸事皆宜"]
        return {
            "lunar_date": f"{month_cn}{lun.lunarDayCn}",
            "lunar_year": f"{lun.year8Char}年",
            "zodiac": lun.chineseYearZodiac,
            "ganzhi_day": f"{lun.day8Char}日",
            "term": term,
            "yi": "  ".join(yi),
            "ji": "  ".join(ji),
        }
    except Exception as e:
        print("almanac failed:", e, file=sys.stderr)
        return {"lunar_date": "", "lunar_year": "", "zodiac": "",
                "ganzhi_day": "", "term": "", "yi": "", "ji": ""}


def build_context(sample: bool):
    tz = ZoneInfo(CONFIG["tz"])
    now = datetime.now(tz)
    today = now.date()

    if sample:
        w = {"temp": 1.6, "code": 71, "tmax": 3.2, "tmin": -2.4, "rain": 60,
             "sunrise": "08:02", "sunset": "16:16"}
        headline = "[Sample headline: the top story from the news feed appears here]"
    else:
        try:
            w = get_weather()
        except Exception as e:  # keep rendering even if one source fails
            print("weather failed:", e, file=sys.stderr)
            w = {"temp": float("nan"), "code": 3, "tmax": float("nan"), "tmin": float("nan"),
                 "rain": 0, "sunrise": "--:--", "sunset": "--:--"}
        try:
            headline = get_headline()
        except Exception as e:
            print("news failed:", e, file=sys.stderr)
            headline = ""

    text, icon = WMO.get(w["code"], ("—", "cloud"))
    quotes, words, sky = load("quotes.json"), load("words.json"), load("sky.json")
    n = today.toordinal()
    quote = quotes[(n * 7) % len(quotes)]
    word = words[n % len(words)]
    qlen = len(quote["text"])
    f, lit, mname = moon_phase(now)
    almanac = get_almanac(now)

    def t(x):
        return "–" if x != x else fmt_temp(x)  # NaN check

    return {
        **almanac,
        "s": float(os.environ.get("SCALE", "1.15")),
        "weekday": now.strftime("%A"), "day": now.day,
        "month_year": now.strftime("%B %Y"), "week": now.isocalendar().week,
        "weather_icon": weather_svg(icon), "weather_text": text, "city": CONFIG["city"],
        "temp": t(w["temp"]), "tmax": t(w["tmax"]), "tmin": t(w["tmin"]),
        "rain": w["rain"], "sunrise": w["sunrise"], "sunset": w["sunset"],
        "quote": quote,
        "quote_size": 68 if qlen <= 60 else 58 if qlen <= 100 else 50 if qlen <= 140 else 44,
        "word": word,
        "word_size": 46 if len(word["word"]) <= 16 else 40 if len(word["word"]) <= 22 else 34,
        "moon_icon": moon_svg(f, lit), "moon_name": f"{mname} · {round(lit * 100)} %",
        "sky_text": sky_text(today, sky),
        "headline": headline or CONFIG["fallback_headline"],
        "updated": now.strftime("%H:%M"),
    }


def render(ctx: dict, out_png: Path):
    from playwright.sync_api import sync_playwright

    html = Template((HERE / "template.html").read_text(encoding="utf-8")).render(**ctx)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "dashboard.html").write_text(html, encoding="utf-8")
    chrome = os.environ.get("CHROME_PATH")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
        page = browser.new_page(viewport={"width": 1072, "height": 1448}, device_scale_factor=1)
        try:
            page.set_content(html, wait_until="networkidle", timeout=30000)
        except Exception as e:
            print("fonts may be missing:", e, file=sys.stderr)
        page.evaluate("document.fonts.ready")
        tmp = OUT / "_raw.png"
        page.locator("#dash").screenshot(path=str(tmp))
        browser.close()
    Image.open(tmp).convert("L").save(out_png)  # 8-bit grayscale, what eips likes
    tmp.unlink()


if __name__ == "__main__":
    sample = "--sample" in sys.argv
    ctx = build_context(sample)
    out_png = OUT / "dashboard.png"
    render(ctx, out_png)
    print("wrote", out_png)
