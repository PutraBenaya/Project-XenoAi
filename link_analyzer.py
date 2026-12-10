from html.parser import HTMLParser
from urllib.parse import quote, urljoin, urlparse
import html as html_lib
import ipaddress
import json
import re
import socket
import xml.etree.ElementTree as ET

import requests


USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
REQUEST_TIMEOUT = 10
MAX_DOWNLOAD_BYTES = 512 * 1024
MAX_REDIRECTS = 5
MAX_URLS_PER_MESSAGE = 2
MAX_BODY_CHARS = 3000

URL_PATTERN = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)


class _PageTextParser(HTMLParser):
    """Extract title, meta tags, and visible text from HTML without external parsers."""

    SKIP_TAGS = {"script", "style", "noscript", "svg", "template"}

    def __init__(self):
        super().__init__()
        self._skip_depth = 0
        self._in_title = False
        self.title_parts = []
        self.meta = {}
        self.text_parts = []

    def handle_starttag(self, tag, attrs):
        tag_l = tag.lower()
        if tag_l in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if tag_l == "title":
            self._in_title = True
            return
        if tag_l == "meta":
            attr_map = {k.lower(): (v or "") for k, v in attrs if k}
            key = (attr_map.get("property") or attr_map.get("name") or "").lower().strip()
            val = attr_map.get("content", "").strip()
            if key and val and key not in self.meta:
                self.meta[key] = html_lib.unescape(val)

    def handle_endtag(self, tag):
        tag_l = tag.lower()
        if tag_l in self.SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif tag_l == "title":
            self._in_title = False

    def handle_data(self, data):
        if not data:
            return
        if self._in_title:
            self.title_parts.append(data)
        if self._skip_depth == 0:
            cleaned = data.strip()
            if cleaned:
                self.text_parts.append(cleaned)

    def summary(self):
        title = re.sub(r"\s+", " ", "".join(self.title_parts)).strip()
        body = re.sub(r"\s+", " ", " ".join(self.text_parts)).strip()
        return {
            "title": html_lib.unescape(title),
            "meta": self.meta,
            "body": html_lib.unescape(body)[:MAX_BODY_CHARS],
        }


def extract_urls(text, limit=MAX_URLS_PER_MESSAGE):
    """Extract unique http(s) URLs from text, stripping trailing punctuation."""
    if not text:
        return []
    seen = set()
    urls = []
    for raw in URL_PATTERN.findall(text):
        cleaned = raw.rstrip(".,!?;:)]}'\"")
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            urls.append(cleaned)
            if len(urls) >= limit:
                break
    return urls


def _is_public_ip(ip_str):
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    return not (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def is_safe_public_url(url):
    """Reject non-http(s) URLs and private/loopback/link-local hosts (SSRF guard)."""
    try:
        parsed = urlparse(url)
    except ValueError:
        return False

    if parsed.scheme.lower() not in ("http", "https"):
        return False
    hostname = parsed.hostname
    if not hostname:
        return False
    if hostname.lower() in ("localhost", "localhost.localdomain"):
        return False

    try:
        addr_infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        return False

    if not addr_infos:
        return False

    for info in addr_infos:
        ip_addr = info[4][0].split("%", 1)[0]
        if not _is_public_ip(ip_addr):
            return False
    return True


def _safe_get(url, headers=None, max_bytes=MAX_DOWNLOAD_BYTES):
    """Fetch a public URL safely, validating each redirect hop."""
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)

    current_url = url
    for _ in range(MAX_REDIRECTS + 1):
        if not is_safe_public_url(current_url):
            raise ValueError("URL mengarah ke alamat lokal/privat yang tidak diizinkan.")

        resp = requests.get(
            current_url,
            headers=req_headers,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
            stream=True,
        )
        if resp.is_redirect or resp.is_permanent_redirect:
            location = resp.headers.get("Location")
            resp.close()
            if not location:
                break
            current_url = urljoin(current_url, location)
            continue

        resp.raise_for_status()
        chunks = []
        total = 0
        try:
            for chunk in resp.iter_content(chunk_size=16384):
                if not chunk:
                    continue
                chunks.append(chunk)
                total += len(chunk)
                if total >= max_bytes:
                    break
        finally:
            resp.close()

        content_type = (resp.headers.get("Content-Type") or "").lower()
        encoding = resp.encoding or "utf-8"
        text = b"".join(chunks).decode(encoding, errors="replace")
        return {
            "url": current_url,
            "content_type": content_type,
            "text": text,
        }

    raise ValueError("Terlalu banyak redirect pada URL.")


def _parse_html_summary(raw_html):
    parser = _PageTextParser()
    parser.feed(raw_html)
    parser.close()
    return parser.summary()


def _detect_platform(url):
    host = (urlparse(url).hostname or "").lower()
    if any(d in host for d in ("youtube.com", "youtu.be")):
        return "YouTube"
    if "tiktok.com" in host:
        return "TikTok"
    if "instagram.com" in host or "instagr.am" in host:
        return "Instagram"
    return "Web"


def _extract_youtube_transcript(raw_html):
    match = re.search(r'"captionTracks":(\[.*?\])', raw_html)
    if not match:
        return ""
    try:
        tracks = json.loads(match.group(1))
    except json.JSONDecodeError:
        return ""

    chosen = None
    for lang in ("id", "en"):
        chosen = next((t for t in tracks if (t.get("languageCode") or "").startswith(lang)), None)
        if chosen:
            break
    if not chosen and tracks:
        chosen = tracks[0]

    base_url = (chosen or {}).get("baseUrl")
    if not base_url or not is_safe_public_url(base_url):
        return ""

    try:
        xml_data = _safe_get(base_url, max_bytes=256 * 1024)["text"]
        root = ET.fromstring(xml_data)
        lines = [html_lib.unescape("".join(el.itertext())).strip() for el in root.iter("text")]
        transcript = re.sub(r"\s+", " ", " ".join(l for l in lines if l)).strip()
        return transcript[:2200]
    except Exception:
        return ""


def _analyze_youtube(url):
    parts = [f"Platform: YouTube", f"URL: {url}"]
    try:
        oembed_url = f"https://www.youtube.com/oembed?url={quote(url, safe='')}&format=json"
        oembed = json.loads(_safe_get(oembed_url, max_bytes=64 * 1024)["text"])
        if oembed.get("title"):
            parts.append(f"Judul: {oembed['title']}")
        if oembed.get("author_name"):
            parts.append(f"Channel: {oembed['author_name']}")
    except Exception:
        pass

    try:
        page = _safe_get(url)
        info = _parse_html_summary(page["text"])
        meta = info["meta"]
        desc = meta.get("og:description") or meta.get("description") or ""
        if len(parts) == 2 and info["title"]:
            parts.append(f"Judul: {info['title']}")
        if desc:
            parts.append(f"Deskripsi: {desc[:600]}")
        transcript = _extract_youtube_transcript(page["text"])
        if transcript:
            parts.append(f"Cuplikan Transkrip: {transcript}")
    except Exception as error:
        if len(parts) <= 2:
            parts.append(f"Catatan: Gagal mengambil detail YouTube ({error}).")

    return "\n".join(parts)


def _analyze_tiktok(url):
    parts = ["Platform: TikTok"]
    final_url = url
    html_info = None
    try:
        page = _safe_get(url)
        final_url = page["url"]
        html_info = _parse_html_summary(page["text"])
    except Exception:
        pass

    parts.append(f"URL: {final_url}")
    got_oembed = False
    try:
        oembed_url = f"https://www.tiktok.com/oembed?url={quote(final_url, safe='')}"
        oembed = json.loads(_safe_get(oembed_url, max_bytes=64 * 1024)["text"])
        if oembed.get("author_name"):
            handle = oembed.get("author_unique_id")
            author_line = f"{oembed['author_name']} (@{handle})" if handle else oembed["author_name"]
            parts.append(f"Kreator: {author_line}")
        if oembed.get("title"):
            parts.append(f"Caption/Judul: {oembed['title']}")
            got_oembed = True
    except Exception:
        pass

    if html_info and not got_oembed:
        meta = html_info["meta"]
        title = meta.get("og:title") or html_info["title"]
        desc = meta.get("og:description") or meta.get("description")
        if title:
            parts.append(f"Judul: {title}")
        if desc:
            parts.append(f"Deskripsi: {desc[:800]}")

    if len(parts) <= 2:
        parts.append("Catatan: Detail konten TikTok tidak tersedia (mungkin privat, terhapus, atau dibatasi).")

    return "\n".join(parts)


def _analyze_instagram(url, tavily_search_fn=None):
    parts = ["Platform: Instagram", f"URL: {url}"]
    blocked = False

    try:
        page = _safe_get(url, headers={"Accept-Language": "id-ID,id;q=0.9,en;q=0.8"})
        info = _parse_html_summary(page["text"])
        meta = info["meta"]
        title = meta.get("og:title") or info["title"]
        desc = meta.get("og:description") or meta.get("description") or ""

        login_wall = (
            "login" in (page["url"] or "").lower()
            or title.lower().startswith("login")
            or (not desc and "instagram" in title.lower() and len(title) < 25)
        )
        if login_wall:
            blocked = True
        else:
            if title:
                parts.append(f"Judul/Akun: {title}")
            if desc:
                parts.append(f"Caption/Ringkasan: {desc[:1000]}")
    except Exception as error:
        blocked = True
        parts.append(f"Catatan akses langsung: {error}")

    if blocked and tavily_search_fn is not None:
        try:
            fallback = tavily_search_fn(url)
            if fallback and "Tidak ada hasil" not in fallback and "belum tersedia" not in fallback:
                parts.append(f"Info pencarian web terkait:\n{fallback[:1200]}")
                blocked = False
        except Exception:
            pass

    if blocked or len(parts) <= 2:
        parts.append(
            "Status: Konten Instagram ini dibatasi login/privasi sehingga isi post/reel lengkap tidak bisa diambil otomatis. "
            "Jelaskan keterbatasan ini dengan jujur dan minta user salin caption atau kirim screenshot jika ingin dianalisa."
        )

    return "\n".join(parts)


def _analyze_generic_web(url):
    parts = ["Platform: Web", f"URL: {url}"]
    try:
        page = _safe_get(url)
        parts[1] = f"URL: {page['url']}"
        ctype = page["content_type"]
        if "json" in ctype:
            parts.append(f"Konten JSON: {page['text'][:MAX_BODY_CHARS]}")
            return "\n".join(parts)
        if "html" not in ctype and "text" not in ctype and ctype:
            parts.append(f"Tipe konten non-teks: {ctype}")
            return "\n".join(parts)

        info = _parse_html_summary(page["text"])
        meta = info["meta"]
        title = meta.get("og:title") or info["title"]
        desc = meta.get("og:description") or meta.get("description")
        if title:
            parts.append(f"Judul: {title}")
        if desc:
            parts.append(f"Deskripsi: {desc[:600]}")
        if info["body"]:
            parts.append(f"Cuplikan Isi Halaman: {info['body']}")
    except Exception as error:
        parts.append(f"Status: Gagal mengambil isi halaman ({error}).")

    return "\n".join(parts)


def analyze_url(url, tavily_search_fn=None):
    """Analyze a public URL (YouTube, TikTok, Instagram, or general web page)."""
    if not is_safe_public_url(url):
        return f"URL: {url}\nStatus: Ditolak karena mengarah ke alamat lokal/privat atau skema tidak valid."

    platform = _detect_platform(url)
    if platform == "YouTube":
        return _analyze_youtube(url)
    if platform == "TikTok":
        return _analyze_tiktok(url)
    if platform == "Instagram":
        return _analyze_instagram(url, tavily_search_fn=tavily_search_fn)
    return _analyze_generic_web(url)


def analyze_links_in_text(text, tavily_search_fn=None):
    """Extract and analyze up to MAX_URLS_PER_MESSAGE URLs from user text."""
    urls = extract_urls(text)
    if not urls:
        return ""
    blocks = [analyze_url(url, tavily_search_fn=tavily_search_fn) for url in urls]
    return "\n\n---\n\n".join(blocks)
