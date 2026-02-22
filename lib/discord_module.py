import datetime as dt
import json
import mimetypes
from typing import Any, Dict, Optional

import requests
from zoneinfo import ZoneInfo


def _to_discord_iso8601(start_time: Any, tz_name: str = "America/New_York") -> str:
    """
    Convert epoch/int/float/string timestamp into ISO8601 for Discord embed timestamp.
    Discord renders this in each viewer's local timezone automatically.
    """
    if start_time is None:
        utc_now = dt.datetime.now(dt.timezone.utc)
        return utc_now.isoformat().replace("+00:00", "Z")

    # Accept epoch seconds
    if isinstance(start_time, (int, float)):
        d_utc = dt.datetime.fromtimestamp(float(start_time), tz=dt.timezone.utc)
        return d_utc.isoformat().replace("+00:00", "Z")

    # Accept numeric string epoch
    if isinstance(start_time, str) and start_time.strip().isdigit():
        d_utc = dt.datetime.fromtimestamp(float(start_time.strip()), tz=dt.timezone.utc)
        return d_utc.isoformat().replace("+00:00", "Z")

    # Attempt ISO parse, normalize to UTC if tz is missing
    if isinstance(start_time, str):
        try:
            parsed = dt.datetime.fromisoformat(start_time.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=ZoneInfo(tz_name))
            parsed_utc = parsed.astimezone(dt.timezone.utc)
            return parsed_utc.isoformat().replace("+00:00", "Z")
        except Exception:
            pass

    # Fallback
    utc_now = dt.datetime.now(dt.timezone.utc)
    return utc_now.isoformat().replace("+00:00", "Z")


def post_call_to_discord(
        *,
        webhook_url: str,
        call_data: Dict[str, Any],
        audio_bytes: bytes,
        talkgroup_config: Optional[Dict[str, Any]] = None,
        timezone_name: str = "America/New_York",
        filename: str = "call.wav",
        timeout: float = 20.0,
) -> None:
    """
    Send call metadata + transcript as embed fields and attach audio bytes.

    talkgroup_config optional keys:
      - discord_title: str
      - discord_color: int (decimal), default 16711680 (red)
      - discord_footer: str
      - discord_content: str (plain content above embed)
    """
    if not webhook_url:
        raise ValueError("Discord webhook_url is required.")
    if not audio_bytes:
        raise ValueError("audio_bytes is empty.")

    tg_cfg = talkgroup_config or {}
    embed_title = tg_cfg.get("discord_title") or call_data.get("talkgroup_description") or "Radio Call"
    embed_color = int(tg_cfg.get("discord_color", 16711680))  # red default
    footer_text = tg_cfg.get("discord_footer", "Scanner Feed")

    transcript = (call_data.get("transcript") or "").strip()
    if not transcript:
        transcript = "(no transcript)"

    talkgroup_desc = str(call_data.get("talkgroup_description") or "Unknown")
    start_time = call_data.get("start_time")

    timestamp_iso = _to_discord_iso8601(start_time, tz_name=timezone_name)

    # Discord embed field values max 1024 chars
    def _clip(v: str, n: int = 1024) -> str:
        v = v if isinstance(v, str) else str(v)
        return v if len(v) <= n else v[: n - 1] + "…"

    embed = {
        "title": _clip(embed_title, 256),
        "color": embed_color,
        "timestamp": timestamp_iso,
        "fields": [
            {"name": "Talkgroup", "value": _clip(talkgroup_desc), "inline": True},
            {"name": "Start Time (epoch)", "value": _clip(str(start_time)), "inline": True},
            {"name": "Transcript", "value": _clip(transcript), "inline": False},
        ],
        "footer": {"text": _clip(footer_text, 2048)},
    }

    payload = {
        "embeds": [embed],
    }

    # remove None keys (discord can be picky)
    payload = {k: v for k, v in payload.items() if v not in (None, "")}

    guessed_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    files = {
        "file": (filename, audio_bytes, guessed_type),
    }

    # Must send payload_json with multipart
    data = {
        "payload_json": json.dumps(payload, ensure_ascii=False),
    }

    resp = requests.post(webhook_url, data=data, files=files, timeout=timeout)
    if resp.status_code >= 400:
        raise RuntimeError(f"Discord webhook error {resp.status_code}: {resp.text[:500]}")
