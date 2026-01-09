import requests
from bs4 import BeautifulSoup


class CrawlerBase:
    code = ""
    name = ""
    base_url = ""

    def search(self, query, limit=10):
        raise NotImplementedError


class BaiduCrawler(CrawlerBase):
    code = "baidu"
    name = "百度搜索"
    base_url = "https://www.baidu.com/s"

    def search(self, query, limit=10):
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        params = {"wd": query, "rn": min(limit, 50)}
        resp = requests.get(self.base_url, params=params, headers=headers, timeout=10)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding
        results = self._parse_desktop(resp.text, limit)
        if results:
            return self._resolve_urls(results, headers)

        mobile_results = self._search_mobile(query, limit, headers)
        if mobile_results:
            return self._resolve_urls(mobile_results, headers)
        raise RuntimeError("未解析到结果，可能被反爬策略拦截")

    def _parse_desktop(self, html, limit):
        soup = BeautifulSoup(html, "html.parser")
        if "百度安全验证" in soup.get_text():
            return []
        results = []
        seen = set()
        selectors = [
            "#content_left .result",
            "#content_left .c-container",
            "#content_left .result-op",
            "#content_left .c-container-new",
        ]
        for item in soup.select(", ".join(selectors)):
            link = item.select_one("h3 a") or item.select_one(".c-title a")
            if not link:
                continue
            title = link.get_text(strip=True)
            url = link.get("href", "").strip()
            if not title or not url:
                continue
            key = (title, url)
            if key in seen:
                continue
            seen.add(key)
            summary_node = (
                item.select_one(".c-abstract")
                or item.select_one(".content-right_8Zs40")
                or item.select_one(".content-right_1THTn")
                or item.select_one(".c-span-last")
            )
            summary = summary_node.get_text(" ", strip=True) if summary_node else ""
            meta_node = item.select_one(".c-color-gray2") or item.select_one(".c-color-gray")
            meta_text = meta_node.get_text(" ", strip=True) if meta_node else ""
            if meta_text and meta_text not in summary:
                summary = f"{summary} | {meta_text}".strip(" |")
            image_url = self._extract_image(item)
            results.append(
                {"title": title, "url": url, "summary": summary, "image_url": image_url}
            )
            if len(results) >= limit:
                break
        return results

    def _search_mobile(self, query, limit, headers):
        url = "https://m.baidu.com/s"
        params = {"wd": query, "pn": 0, "rn": min(limit, 50)}
        resp = requests.get(url, params=params, headers=headers, timeout=10)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding
        soup = BeautifulSoup(resp.text, "html.parser")
        if "百度安全验证" in soup.get_text():
            return []
        results = []
        seen = set()
        for item in soup.select("div.result, div.c-result"):
            link = item.select_one("a")
            if not link:
                continue
            title = link.get_text(strip=True)
            url = link.get("href", "").strip()
            if not title or not url:
                continue
            key = (title, url)
            if key in seen:
                continue
            seen.add(key)
            summary_node = item.select_one(".c-abstract") or item.select_one(".c-line-clamp3")
            summary = summary_node.get_text(" ", strip=True) if summary_node else ""
            meta_node = item.select_one(".c-color-gray2") or item.select_one(".c-color-gray")
            meta_text = meta_node.get_text(" ", strip=True) if meta_node else ""
            if meta_text and meta_text not in summary:
                summary = f"{summary} | {meta_text}".strip(" |")
            image_url = self._extract_image(item)
            results.append(
                {"title": title, "url": url, "summary": summary, "image_url": image_url}
            )
            if len(results) >= limit:
                break
        return results

    @staticmethod
    def _extract_image(item):
        img = item.select_one("img")
        if not img:
            return ""
        return (
            img.get("data-src")
            or img.get("data-imgurl")
            or img.get("src")
            or img.get("data-original")
            or ""
        )

    def _resolve_urls(self, results, headers):
        session = requests.Session()
        for idx, item in enumerate(results):
            if idx >= 5:
                break
            url = item.get("url", "")
            if "baidu.com/link" not in url:
                continue
            try:
                resp = session.head(url, headers=headers, allow_redirects=True, timeout=5)
                if resp.status_code >= 400 or not resp.url:
                    resp = session.get(url, headers=headers, allow_redirects=True, timeout=6)
                if resp.url:
                    item["url"] = resp.url
            except Exception:
                continue
        return results


class BaiduNewsCrawler(BaiduCrawler):
    code = "baidu_news"
    name = "百度新闻"
    base_url = "https://news.baidu.com/ns"

    def search(self, query, limit=10):
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        params = {"word": query, "tn": "news", "rn": min(limit, 50)}
        resp = requests.get(self.base_url, params=params, headers=headers, timeout=10)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding
        results = self._parse_desktop(resp.text, limit)
        if results:
            return self._resolve_urls(results, headers)
        return []


class BingCrawler(CrawlerBase):
    code = "bing"
    name = "必应搜索"
    base_url = "https://www.bing.com/search"

    def search(self, query, limit=10):
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        params = {"q": query, "count": min(limit, 50)}
        resp = requests.get(self.base_url, params=params, headers=headers, timeout=10)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding
        soup = BeautifulSoup(resp.text, "html.parser")
        results = []
        seen = set()
        for item in soup.select("li.b_algo"):
            link = item.select_one("h2 a")
            if not link:
                continue
            title = link.get_text(strip=True)
            url = link.get("href", "").strip()
            if not title or not url:
                continue
            key = (title, url)
            if key in seen:
                continue
            seen.add(key)
            summary_node = item.select_one("p")
            summary = summary_node.get_text(" ", strip=True) if summary_node else ""
            results.append({"title": title, "url": url, "summary": summary, "image_url": ""})
            if len(results) >= limit:
                break
        if not results:
            raise RuntimeError("未解析到结果，可能被反爬策略拦截")
        return results


_CRAWLERS = {
    BaiduCrawler.code: BaiduCrawler(),
    BaiduNewsCrawler.code: BaiduNewsCrawler(),
    BingCrawler.code: BingCrawler(),
}


def register_crawler(crawler):
    if not crawler.code:
        raise ValueError("爬虫编码不能为空")
    _CRAWLERS[crawler.code] = crawler


def list_crawlers():
    return list(_CRAWLERS.values())


def run_crawler(code, query, limit=10):
    crawler = _CRAWLERS.get(code)
    if not crawler:
        raise ValueError("Unknown crawler source")
    return crawler.search(query, limit=limit)
