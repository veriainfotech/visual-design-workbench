#!/usr/bin/env python3
"""Statically retrieve user-provided web references (HTML, linked CSS, optional images).

No JavaScript is executed and nothing is rendered. Only public HTTP(S) hosts are
contacted, the connection is pinned to the validated IP, and no cookies,
credentials, proxy settings or environment data are sent.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import ipaddress
import re
import socket
import ssl
import time
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple
from urllib.parse import urljoin, urlsplit

import vdw_common as c

USER_AGENT = "visual-design-workbench/1.0 (static reference fetch)"
TIMEOUT = 15
MAX_REDIRECTS = 5
MAX_FILE = 5 * 1024 * 1024
MAX_TOTAL = 25 * 1024 * 1024
MAX_CSS, MAX_IMAGES = 20, 30
IMAGE_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp",
               "image/gif": ".gif", "image/svg+xml": ".svg", "image/x-icon": ".ico",
               "image/vnd.microsoft.icon": ".ico"}
BLOCKED_NETS = [ipaddress.ip_network(n) for n in ("64:ff9b::/96", "64:ff9b:1::/48", "2002::/16", "2001::/32")]


class Response:
    def __init__(self, url: str, status: int, headers: Dict[str, str], body: bytes) -> None:
        self.url, self.status, self.headers, self.body = url, status, headers, body


def is_public_ip(value: str) -> bool:
    ip = ipaddress.ip_address(value.split("%")[0])
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if any(ip.version == net.version and ip in net for net in BLOCKED_NETS):
        return False
    return ip.is_global and not (ip.is_multicast or ip.is_reserved or ip.is_unspecified)


def validate_url(url: str, resolver: Callable = socket.getaddrinfo) -> Tuple[str, str, int, str, str]:
    """Return (scheme, host, port, request_target, pinned_ip) or raise for unsafe URLs."""
    if any(ord(ch) <= 32 or ord(ch) == 127 for ch in url) or "\\" in url:
        raise c.VDWError("URL contains whitespace, control characters or backslashes", c.EXIT_UNSAFE)
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise c.VDWError(f"malformed URL: {url}", c.EXIT_UNSAFE)
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        raise c.VDWError(f"only http and https are allowed, not '{scheme or 'none'}'", c.EXIT_UNSAFE)
    if parts.username is not None or parts.password is not None:
        raise c.VDWError("URLs with embedded credentials are not allowed", c.EXIT_UNSAFE)
    host = (parts.hostname or "").rstrip(".")
    if not host or host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".home.arpa")):
        raise c.VDWError(f"local or internal host rejected: {host or '(none)'}", c.EXIT_UNSAFE)
    port = port or (443 if scheme == "https" else 80)
    try:
        ascii_host = host if ":" in host else host.encode("idna").decode("ascii")
        addresses = [info[4][0] for info in resolver(ascii_host, port, type=socket.SOCK_STREAM)]
    except (OSError, UnicodeError) as exc:
        raise c.VDWError(f"cannot resolve {host}: {exc}")
    if not addresses or not all(is_public_ip(a) for a in addresses):
        raise c.VDWError(f"{host} resolves to a non-public address; rejected", c.EXIT_UNSAFE)
    target = (parts.path or "/") + (("?" + parts.query) if parts.query else "")
    target = re.sub(r"[^\x21-\x7e]", lambda m: "".join(f"%{b:02X}" for b in m.group(0).encode()), target)
    return scheme, ascii_host, port, target, addresses[0]


class _PinnedHTTP(http.client.HTTPConnection):
    def __init__(self, host: str, port: int, ip: str) -> None:
        super().__init__(host, port, timeout=TIMEOUT)
        self.ip = ip

    def connect(self) -> None:
        self.sock = socket.create_connection((self.ip, self.port), self.timeout)


class _PinnedHTTPS(_PinnedHTTP):
    default_port = 443

    def connect(self) -> None:
        super().connect()
        self.sock = ssl.create_default_context().wrap_socket(self.sock, server_hostname=self.host)


def fetch(url: str, limit: int = MAX_FILE) -> Response:
    """GET one URL, validating every redirect hop."""
    deadline = time.monotonic() + TIMEOUT * 3
    for _ in range(MAX_REDIRECTS + 1):
        scheme, host, port, target, ip = validate_url(url)
        conn = (_PinnedHTTPS if scheme == "https" else _PinnedHTTP)(host, port, ip)
        try:
            conn.request("GET", target, headers={"User-Agent": USER_AGENT, "Accept": "*/*",
                                                 "Accept-Encoding": "identity", "Connection": "close"})
            res = conn.getresponse()
            headers = {k.lower(): v for k, v in res.getheaders()}
            if res.status in (301, 302, 303, 307, 308) and "location" in headers:
                url = urljoin(url, headers["location"])
                continue
            if headers.get("content-encoding", "identity").lower() != "identity":
                raise c.VDWError("server sent compressed content despite identity request")
            body = bytearray()
            while True:
                chunk = res.read1(65536)
                if not chunk:
                    break
                body += chunk
                if len(body) > limit:
                    raise c.VDWError(f"download exceeds {limit} bytes: {url}")
                if time.monotonic() > deadline:
                    raise c.VDWError(f"download took too long: {url}")
            return Response(url, res.status, headers, bytes(body))
        except (OSError, http.client.HTTPException, ValueError) as exc:
            raise c.VDWError(f"retrieval failed for {url}: {exc}")
        finally:
            conn.close()
    raise c.VDWError("too many redirects")


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.css: List[str] = []
        self.images: List[str] = []
        self.scripts = 0
        self.text = 0
        self._skip = 0

    def handle_starttag(self, tag, attrs) -> None:
        a = {k: v or "" for k, v in attrs}
        rel = a.get("rel", "").lower().split()
        if tag == "link" and "stylesheet" in rel and a.get("href"):
            self.css.append(a["href"])
        elif tag == "link" and any("icon" in r for r in rel) and a.get("href"):
            self.images.append(a["href"])
        elif tag == "img" and a.get("src"):
            self.images.append(a["src"])
        if tag == "script":
            self.scripts += 1
        if tag in ("script", "style", "noscript", "template"):
            self._skip += 1

    def handle_endtag(self, tag) -> None:
        if tag in ("script", "style", "noscript", "template"):
            self._skip = max(0, self._skip - 1)

    def handle_data(self, data) -> None:
        if not self._skip:
            self.text += len(data.strip())


def _origin(url: str) -> Tuple[str, str]:
    p = urlsplit(url)
    return p.scheme.lower(), p.netloc.lower()


def _new_dir(parent: Path, url: str) -> Path:
    host = re.sub(r"[^a-z0-9.-]+", "-", (urlsplit(url).hostname or "site").lower())[:50]
    stem = f"{host}-{hashlib.sha256(url.encode()).hexdigest()[:8]}"
    for n in range(1, 1000):
        path = parent / (stem if n == 1 else f"{stem}-{n}")
        if not path.exists():
            path.mkdir(parents=True)
            return path
    raise c.VDWError("too many retrievals of the same URL", c.EXIT_CONFLICT)


def retrieve(url: str, out_parent: Path, include_images: bool = False,
             fetcher: Callable[..., Response] = fetch) -> Dict[str, Any]:
    """Retrieve one reference into a new directory and write retrieval.json."""
    c.assert_writable_location(out_parent)
    record: Dict[str, Any] = {"url": url, "retrieved_at": c.now_iso(), "status": "failed", "files": [],
                              "problems": [], "rendered_screenshot_obtained": False,
                              "screenshots_required": True}
    try:
        page = fetcher(url, limit=MAX_FILE)
    except c.VDWError as exc:
        record["problems"].append(str(exc))
        if exc.code == c.EXIT_UNSAFE:
            record["status"] = "rejected"
            return record
        page = None
    folder = _new_dir(out_parent, url)
    record["directory"] = folder.name
    total = 0

    def save(name: str, body: bytes, source: str) -> None:
        nonlocal total
        total += len(body)
        (folder / name).write_bytes(body)
        record["files"].append({"file": name, "source": source, "bytes": len(body),
                                "sha256": hashlib.sha256(body).hexdigest()})

    if page is not None:
        record["http_status"], record["final_url"] = page.status, page.url
        content_type = page.headers.get("content-type", "").split(";")[0].strip().lower()
        if page.status != 200:
            record["problems"].append(f"HTTP status {page.status}")
        elif content_type not in ("text/html", "application/xhtml+xml"):
            record["problems"].append(f"not an HTML page: {content_type or 'unknown type'}")
        else:
            record["status"] = "retrieved"
            save("page.html.txt", page.body, page.url)
            links = _Links()
            links.feed(page.body.decode("utf-8", "replace"))
            record["javascript_dependent_suspected"] = links.scripts > 0 and links.text < 400
            if record["javascript_dependent_suspected"]:
                record["problems"].append("little static text and scripts present: the page may depend on JavaScript")
            wanted = [("css", h) for h in list(dict.fromkeys(links.css))[:MAX_CSS]]
            if include_images:
                wanted += [("image", h) for h in list(dict.fromkeys(links.images))[:MAX_IMAGES]]
            for index, (kind, href) in enumerate(wanted, 1):
                try:
                    link = urljoin(page.url, href.strip()).split("#")[0]
                    if kind == "image" and _origin(link) != _origin(page.url):
                        continue
                    remaining = MAX_TOTAL - total
                    if remaining <= 0:
                        record["problems"].append("total size limit reached")
                        break
                    res = fetcher(link, limit=min(MAX_FILE, remaining))
                    mime = res.headers.get("content-type", "").split(";")[0].strip().lower()
                    if res.status != 200:
                        raise c.VDWError(f"HTTP {res.status}: {link}")
                    if kind == "css":
                        if mime != "text/css":
                            raise c.VDWError(f"not CSS ({mime}): {link}")
                        save(f"style-{index:02d}.css", res.body, link)
                    else:
                        if mime not in IMAGE_TYPES:
                            raise c.VDWError(f"not a supported image ({mime}): {link}")
                        ext = IMAGE_TYPES[mime]
                        # SVG can carry script; keep it inert.
                        if ext == ".svg":
                            ext = ".svg.txt"
                        save(f"image-{index:02d}{ext}", res.body, link)
                except (c.VDWError, ValueError) as exc:
                    record["problems"].append(str(exc))
    c.write_json(folder / "retrieval.json", record)
    return record


def urls_from_sources(text: str) -> List[str]:
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    urls = re.findall(r"^\s*[-*+]\s+<?([A-Za-z][A-Za-z0-9+.-]*:[^\s>]+)", text, flags=re.M)
    urls += re.findall(r"\]\((https?://[^\s)]+)\)", text)
    return list(dict.fromkeys(urls))


def source_register(workspace: Path, extra: List[Dict[str, Any]]) -> str:
    records = [c.read_json(p) for p in sorted((workspace / "input/retrieved").glob("*/retrieval.json"))]
    records += [r for r in extra if r["status"] == "rejected"]
    lines = ["# Source register", "", f"Updated: {c.now_iso()}", "",
             "Retrieval is static: no JavaScript ran and **no rendered screenshot was obtained**.", "",
             "| URL | Retrieved | Status | Files | Problems |", "|---|---|---|---|---|"]
    for r in records:
        lines.append(f"| {c.md_cell(r['url'])} | {r['retrieved_at']} | {r['status']} | {len(r['files'])} "
                     f"| {c.md_cell('; '.join(r['problems']) or '—')} |")
    if not records:
        lines.append("| — | — | no URL references | 0 | — |")
    lines += ["", "Provide screenshots of every page whose appearance matters.", ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("workspace", help="workspace path or project slug")
    parser.add_argument("--url", action="append", default=[], help="URL to retrieve (repeatable)")
    parser.add_argument("--from-sources", action="store_true", help="also read URLs from input/sources.md")
    parser.add_argument("--include-images", action="store_true", help="also fetch same-origin images")
    args = parser.parse_args()
    workspace = c.resolve_workspace(args.workspace)
    urls = list(args.url)
    if args.from_sources:
        sources = workspace / "input/sources.md"
        if sources.is_file():
            urls += urls_from_sources(sources.read_text(encoding="utf-8", errors="replace"))
    urls = list(dict.fromkeys(urls))
    out = c.safe_join(workspace, "input/retrieved")
    records = [retrieve(u, out, args.include_images) for u in urls]
    c.atomic_write_text(workspace / "analysis/source-register.md", source_register(workspace, records))
    data = c.load_workspace(workspace)
    data["reference_sources"] = list(dict.fromkeys(
        data["reference_sources"] + [r["url"] for r in records if r["status"] != "rejected"]))
    c.save_workspace(workspace, data)
    for r in records:
        print(f"{r['status']:9} {r['url']}")
        for problem in r["problems"]:
            print(f"          - {problem}")
    print(f"{len(urls)} URL(s). Register: {workspace}/analysis/source-register.md")
    if records:
        print("Rendered screenshots are still required to assess visual appearance.")
    return c.EXIT_INVALID if records and not any(r["status"] == "retrieved" for r in records) else c.EXIT_OK


if __name__ == "__main__":
    c.run_cli(main)
