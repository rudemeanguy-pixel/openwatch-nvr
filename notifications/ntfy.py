from __future__ import annotations

from typing import Any

import httpx


async def send_ntfy_alert(
    *,
    server: str,
    topic: str,
    title: str,
    message: str,
    click_url: str = "",
    thumbnail: bytes | None = None,
    tags: str = "camera",
    priority: str = "default",
) -> dict[str, Any]:
    if not topic:
        return {"ok": False, "error": "ntfy topic is not configured"}
    base = (server or "https://ntfy.sh").rstrip("/")
    url = f"{base}/{topic}"
    headers = {
        "Title": title,
        "Priority": priority,
        "Tags": tags,
    }
    if click_url:
        headers["Click"] = click_url
        headers["Actions"] = f"view, Open clip, {click_url}"
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            if thumbnail:
                headers["Filename"] = "alert.jpg"
                headers["Message"] = message
                resp = await client.put(url, content=thumbnail, headers=headers)
            else:
                resp = await client.post(url, content=message.encode("utf-8"), headers=headers)
        if resp.status_code >= 300:
            return {"ok": False, "error": f"ntfy returned {resp.status_code}", "body": resp.text[:200]}
        return {"ok": True, "status": resp.status_code}
    except httpx.HTTPError as exc:
        return {"ok": False, "error": str(exc)}
