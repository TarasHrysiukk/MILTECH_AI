import json
import os
import re
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
CONFIG_PATH = BASE_DIR / "config" / "search.json"

HEADERS = {
    "User-Agent": "MILTECH_AI/1.0 (personal reference tool; open sources only)"
}
TIMEOUT = 20
MAX_DOWNLOAD_BYTES = 2_000_000

PROVIDERS = {
    "ddg": "DuckDuckGo (без ключа)",
    "wikipedia": "Wikipedia (без ключа)",
    "tavily": "Tavily (потрібен ключ TAVILY_API_KEY)",
}


class SearchError(Exception):
    """Помилка пошуку. Текст призначений для користувача."""


# ---------- Налаштування ----------

def get_active():
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        active = data.get("active", "ddg")
    except (OSError, json.JSONDecodeError):
        active = "ddg"
    return active if active in PROVIDERS else "ddg"


def set_active(name):
    if name not in PROVIDERS:
        raise SearchError(f"Невідомий провайдер пошуку: {name}")
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(
        json.dumps({"active": name}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def tavily_key():
    load_dotenv(ENV_PATH, override=True)
    return os.getenv("TAVILY_API_KEY", "").strip()


# ---------- Помилки мережі ----------

def _network_error(error):
    if isinstance(error, (requests.exceptions.ConnectionError,
                          requests.exceptions.Timeout)):
        return ("Немає зв'язку із сервером пошуку. Перевірте інтернет. "
                "Робота з локальною базою при цьому не заблокована.")
    if isinstance(error, requests.exceptions.HTTPError):
        code = error.response.status_code if error.response is not None else "?"
        if code in (401, 403):
            return "Доступ відхилено (перевірте ключ або права доступу)."
        if code == 429:
            return "Перевищено ліміт запитів. Зачекайте і повторіть."
        return f"Помилка сервера пошуку (код {code})."
    return f"Непередбачена помилка пошуку: {error}"


# ---------- Провайдери ----------

def _search_tavily(query, max_results, domains):
    key = tavily_key()
    if not key:
        raise SearchError("У файлі .env не знайдено ключ TAVILY_API_KEY.")
    body = {"query": query, "search_depth": "basic",
            "max_results": max_results}
    if domains:
        body["include_domains"] = domains
    response = requests.post(
        "https://api.tavily.com/search",
        json=body,
        headers={"Authorization": f"Bearer {key}", **HEADERS},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return [
        {"title": r.get("title", ""), "url": r.get("url", ""),
         "snippet": r.get("content", "")}
        for r in response.json().get("results", [])
    ]


BROWSER_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/124.0 Safari/537.36"),
    "Accept-Language": "en-US,en;q=0.8,uk;q=0.6",
}


def _search_ddg(query, max_results, domains):
    if domains:
        sites = " OR ".join(f"site:{d}" for d in domains)
        query = f"{query} ({sites})"

    response = requests.post(
        "https://html.duckduckgo.com/html/",
        data={"q": query},
        headers=BROWSER_HEADERS,
        timeout=TIMEOUT,
    )
    if response.status_code in (202, 403, 429):
        raise SearchError(
            "DuckDuckGo тимчасово обмежив запити (схоже на перевірку "
            "на бота). Спробуйте за кілька хвилин або оберіть Wikipedia."
        )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    results = []
    for block in soup.select("div.result"):
        if "result--ad" in (block.get("class") or []):
            continue
        link = block.select_one("a.result__a")
        if link is None:
            continue
        href = link.get("href", "")
        if "uddg=" in href:
            # Посилання пошуку загорнуті в перенаправлення, дістаємо справжнє
            href = parse_qs(urlparse(href).query).get("uddg", [""])[0]
        elif href.startswith("//"):
            href = "https:" + href
        if not href.startswith("http"):
            continue
        snippet_tag = block.select_one(".result__snippet")
        results.append({
            "title": link.get_text(" ", strip=True),
            "url": href,
            "snippet": snippet_tag.get_text(" ", strip=True)
            if snippet_tag else "",
        })
        if len(results) >= max_results:
            break

    if not results and "anomaly" in response.text.lower():
        raise SearchError(
            "DuckDuckGo вимагає перевірки на бота. Спробуйте за кілька "
            "хвилин або оберіть Wikipedia."
        )
    return results

def _search_wikipedia(query, max_results, domains, lang="en"):
    response = requests.get(
        f"https://{lang}.wikipedia.org/w/api.php",
        params={"action": "query", "list": "search", "srsearch": query,
                "srlimit": max_results, "format": "json"},
        headers=HEADERS,
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    results = []
    for item in response.json().get("query", {}).get("search", []):
        title = item["title"]
        snippet = re.sub(r"<[^>]+>", "", item.get("snippet", ""))
        results.append({
            "title": title,
            "url": f"https://{lang}.wikipedia.org/wiki/"
                   + title.replace(" ", "_"),
            "snippet": snippet,
        })
    return results


BLOCKED_ZONES = (".ru", ".su", ".by", ".xn--p1ai", ".рф")
BLOCKED_SITES = ("tass.com", "rt.com", "sputniknews.com", "sputnikglobe.com")


def is_blocked(url):
    """Російські та білоруські сайти, зокрема російськомовні розділи."""
    parsed = urlparse((url or "").lower())
    host = parsed.hostname or ""
    return (host.endswith(BLOCKED_ZONES)
            or host.startswith("ru.")
            or parsed.path.startswith("/ru/")
            or any(host == s or host.endswith("." + s) for s in BLOCKED_SITES))


def search(query, provider=None, max_results=5, domains=None):
    """Повертає список {title, url, snippet}."""
    query = (query or "").strip()
    if not query:
        raise SearchError("Запит не може бути порожнім.")
    provider = provider or get_active()
    functions = {
        "tavily": _search_tavily,
        "ddg": _search_ddg,
        "wikipedia": _search_wikipedia,
    }
    if provider not in functions:
        raise SearchError(f"Невідомий провайдер пошуку: {provider}")
    try:
        # Беремо із запасом, бо частину результатів буде відсіяно
        results = functions[provider](query, max_results + 5, domains)
    except SearchError:
        raise
    except requests.exceptions.RequestException as error:
        raise SearchError(_network_error(error)) from error
    results = [r for r in results if not is_blocked(r["url"])][:max_results]
    for r in results:
        r["provider"] = provider
    return results


# ---------- Завантаження тексту сторінки ----------

def _wikipedia_text(url):
    parsed = urlparse(url)
    title = unquote(parsed.path.removeprefix("/wiki/"))
    response = requests.get(
        f"https://{parsed.netloc}/w/api.php",
        params={"action": "query", "prop": "extracts", "explaintext": 1,
                "redirects": 1, "titles": title, "format": "json"},
        headers=HEADERS,
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    pages = response.json().get("query", {}).get("pages", {})
    for page in pages.values():
        if page.get("extract"):
            return page["extract"]
    return ""


def fetch_text(url, max_chars=8000):
    """Завантажує сторінку й повертає очищений текст."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise SearchError("Підтримуються лише посилання http:// і https://")

    try:
        if parsed.netloc.endswith("wikipedia.org") and \
                parsed.path.startswith("/wiki/"):
            text = _wikipedia_text(url)
        else:
            response = requests.get(url, headers=HEADERS, timeout=TIMEOUT,
                                    stream=True)
            response.raise_for_status()
            content_type = response.headers.get("Content-Type", "")
            if "html" not in content_type and "text" not in content_type:
                raise SearchError(
                    f"Це не веб-сторінка (тип: {content_type or 'невідомий'}). "
                    "PDF та інші файли поки не підтримуються."
                )
            raw = response.raw.read(MAX_DOWNLOAD_BYTES, decode_content=True)
            soup = BeautifulSoup(raw, "html.parser")
            for tag in soup(["script", "style", "nav", "footer", "header",
                             "aside", "form", "noscript"]):
                tag.decompose()
            text = soup.get_text("\n")
    except SearchError:
        raise
    except requests.exceptions.RequestException as error:
        raise SearchError(_network_error(error)) from error

    lines = [line.strip() for line in text.splitlines()]
    text = "\n".join(line for line in lines if line)
    return text[:max_chars]