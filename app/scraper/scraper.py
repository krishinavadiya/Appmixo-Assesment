import hashlib, json, logging, re, time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
from app.config import REQUEST_DELAY_SECONDS, USER_AGENT

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger(__name__)
CACHE, OUTPUT = Path("data/cache"), Path("data/scraped")
CACHE.mkdir(parents=True, exist_ok=True)
OUTPUT.mkdir(parents=True, exist_ok=True)

def canonicalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    path = re.sub(r"/+$", "", parts.path) or "/"
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, parts.query, ""))

def _path_for(url):
    return CACHE / (hashlib.sha256(url.encode()).hexdigest() + ".html")

def _allowed(url, session):
    p = urlsplit(url)
    parser = RobotFileParser()
    try:
        response = session.get(f"{p.scheme}://{p.netloc}/robots.txt", timeout=15)
        if response.ok:
            parser.parse(response.text.splitlines())
            return parser.can_fetch(USER_AGENT, url)
        return True
    except requests.RequestException as exc:
        log.warning("robots.txt unavailable: %s", exc)
        return True

def _extract_alert(alert_el) -> tuple[str, list[str]]:
    codes = []
    for pre in alert_el.find_all("pre"):
        code = pre.get_text("", strip=False)
        if code.strip():
            codes.append(code)
        pre.decompose()
    lines = []
    for child in alert_el.find_all(["h1", "h2", "h3", "h4", "p", "ul", "ol"], recursive=False):
        if child.name in {"ul", "ol"}:
            lines.extend("- " + li.get_text(" ", strip=True) for li in child.find_all("li", recursive=False))
        else:
            txt = child.get_text(" ", strip=True)
            if txt:
                lines.append(txt)
    if not lines:
        txt = alert_el.get_text(" ", strip=True)
        if txt:
            lines.append(txt)
    else:
        # Include any direct inline text nodes inside <div class="alert"> outside child blocks.
        inline_parts = [
            s.strip()
            for s in alert_el.find_all(string=True, recursive=False)
            if s.strip()
        ]
        if inline_parts:
            full = alert_el.get_text(" ", strip=True)
            if full:
                lines = [full]
    return "\n".join(lines).strip(), codes


def extract_document(html: str, url: str) -> dict:
    soup = BeautifulSoup(html, "lxml")
    for node in soup.select(
        "nav, header, footer, aside, script, style, noscript, form, "
        ".td-sidebar, .td-toc, .breadcrumbs, .td-page-meta, "
        ".k8s-deprecation-warning, #pre-footer"
    ):
        node.decompose()
    main = soup.select_one("main") or soup.select_one("article") or soup.body or soup
    h1 = main.find("h1")
    title = h1.get_text(" ", strip=True) if h1 else (soup.title.get_text(" ", strip=True) if soup.title else url)
    sections, current = [], {"heading": title, "level": 1, "blocks": []}

    def is_target(tag):
        if tag.name in {"h1", "h2", "h3", "h4", "p", "ul", "ol", "pre", "table", "blockquote"}:
            return True
        return tag.name == "div" and "alert" in (tag.get("class") or [])

    for el in main.find_all(is_target):
        if el.find_parent(class_="alert") is not None:
            continue
        if el.name == "div" and "alert" in (el.get("class") or []):
            note_text, alert_codes = _extract_alert(el)
            if note_text:
                current["blocks"].append({"type": "note", "text": note_text})
            for code in alert_codes:
                current["blocks"].append({"type": "code", "text": code})
        elif el.name in {"h1","h2","h3","h4"}:
            heading = el.get_text(" ", strip=True)
            if current["blocks"] or current["heading"] != title:
                sections.append(current)
            current = {"heading": heading, "level": int(el.name[1]), "blocks": []}
        elif el.name == "pre":
            code = el.get_text("", strip=False)
            if code.strip():
                current["blocks"].append({"type":"code","text":code})
        elif el.name in {"ul","ol"} and el.find_parent(["ul","ol"]) is None:
            items = ["- " + li.get_text(" ", strip=True) for li in el.find_all("li", recursive=False)]
            if items:
                current["blocks"].append({"type":"list","text":"\n".join(items)})
        elif el.name == "table":
            rows = []
            for tr in el.find_all("tr"):
                cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th","td"], recursive=False)]
                if cells: rows.append(" | ".join(cells))
            if rows: current["blocks"].append({"type":"table","text":"\n".join(rows)})
        else:
            value = el.get_text("\n" if el.name == "blockquote" else " ", strip=True)
            if value: current["blocks"].append({"type":"note" if el.name == "blockquote" else "text","text":value})
    if current["blocks"] or not sections: sections.append(current)
    return {"url":url,"title":title,"sections":sections}

def scrape_urls(url_file="urls.txt"):
    raw = [x.strip() for x in Path(url_file).read_text().splitlines() if x.strip() and not x.startswith("#")]
    urls = list(dict.fromkeys(canonicalize_url(x) for x in raw))
    log.info("%d input URLs -> %d canonical URLs", len(raw), len(urls))
    session, docs, last = requests.Session(), [], 0.0
    session.headers.update({"User-Agent":USER_AGENT})
    for url in urls:
        cache = _path_for(url)
        try:
            if cache.exists():
                html = cache.read_text(encoding="utf-8")
                log.info("CACHE %s", url)
            else:
                if not _allowed(url, session):
                    log.warning("ROBOTS_DISALLOW %s", url); continue
                delay = REQUEST_DELAY_SECONDS - (time.monotonic()-last)
                if delay > 0: time.sleep(delay)
                response = session.get(url, timeout=25); last = time.monotonic()
                if response.status_code == 404:
                    log.warning("NOT_FOUND %s; skipping", url); continue
                response.raise_for_status()
                if not response.encoding or response.encoding.lower() == "iso-8859-1":
                    response.encoding = response.apparent_encoding or "utf-8"
                html = response.text
                cache.write_text(html, encoding="utf-8")
                log.info("FETCHED %s", url)
            doc = extract_document(html, url)
            doc["content_hash"] = hashlib.sha256(json.dumps(doc["sections"], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            out = OUTPUT / (hashlib.sha256(url.encode()).hexdigest()+".json")
            out.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
            docs.append(doc)
        except requests.RequestException as exc:
            log.error("REQUEST_FAILED %s: %s", url, exc)
        except Exception:
            log.exception("EXTRACTION_FAILED %s", url)
    log.info("Extracted %d documents", len(docs))
    return docs

if __name__ == "__main__":
    scrape_urls()
