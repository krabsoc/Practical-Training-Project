import asyncio

import requests


def _sync_fetch(url, timeout=20):
    resp = requests.get(url, timeout=timeout)
    if not resp.ok:
        raise RuntimeError(resp.text)
    return resp.text


async def _crawl4ai_fetch(url):
    from crawl4ai import AsyncWebCrawler  # type: ignore

    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(url=url)
    for key in ("html", "cleaned_html", "markdown", "content"):
        value = getattr(result, key, None)
        if value:
            return value
    return ""


def fetch_content(url, timeout=20):
    try:
        return asyncio.run(_crawl4ai_fetch(url))
    except Exception:
        return _sync_fetch(url, timeout=timeout)
