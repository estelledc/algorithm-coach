#!/usr/bin/env python3
"""Validate the static GitHub Pages artifact using only the standard library."""

from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit


REPO_ROOT = Path(__file__).resolve().parents[1]
SITE_ROOT = REPO_ROOT / "site"
INDEX = SITE_ROOT / "index.html"
TEXT_SUFFIXES = {".html", ".css", ".js", ".json", ".xml", ".txt"}
PORTABILITY_DENYLIST = (
    "/" + "Users/",
    "intern" + "-journal",
    "byte" + "dance",
    "api_key",
    "access_token",
    "client_secret",
)
REQUIRED_TEXT = (
    "Site 0.0.1",
    "Product Prototype v0.1.0",
    "Learning outcome pending",
    "Public + MIT",
    "Python 3.10 / 3.13",
    "不是安全沙箱",
    "不支持并发写入",
    "不复制 LeetCode",
    "TRAE CN",
    "Jason Hub",
)


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[str] = []
        self.attrs: list[tuple[str, dict[str, str]]] = []
        self.h1_count = 0
        self.json_ld: list[str] = []
        self._json_ld_buffer: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key: value or "" for key, value in attrs}
        self.tags.append(tag)
        self.attrs.append((tag, values))
        if tag == "h1":
            self.h1_count += 1
        if tag == "script" and values.get("type") == "application/ld+json":
            self._json_ld_buffer = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._json_ld_buffer is not None:
            self.json_ld.append("".join(self._json_ld_buffer))
            self._json_ld_buffer = None

    def handle_data(self, data: str) -> None:
        if self._json_ld_buffer is not None:
            self._json_ld_buffer.append(data)


def validate_index(errors: list[str]) -> PageParser | None:
    if not INDEX.is_file():
        errors.append("缺少 site/index.html")
        return None
    text = INDEX.read_text(encoding="utf-8")
    parser = PageParser()
    parser.feed(text)
    html_attrs = next((attrs for tag, attrs in parser.attrs if tag == "html"), {})
    if html_attrs.get("lang") != "zh-CN":
        errors.append("index.html 必须声明 lang=zh-CN")
    if parser.h1_count != 1:
        errors.append(f"index.html 必须恰有一个 h1，实际 {parser.h1_count}")
    for landmark in ("header", "nav", "main", "footer"):
        if landmark not in parser.tags:
            errors.append(f"index.html 缺少语义区域 <{landmark}>")
    if not any(tag == "a" and attrs.get("href") == "#main-content" for tag, attrs in parser.attrs):
        errors.append("index.html 缺少 skip link")
    if not any(tag == "main" and attrs.get("id") == "main-content" for tag, attrs in parser.attrs):
        errors.append("index.html skip link 目标不存在")

    meta_properties = {
        attrs.get("property") or attrs.get("name")
        for tag, attrs in parser.attrs
        if tag == "meta"
    }
    for required in ("description", "og:title", "og:description", "og:url", "twitter:card", "twitter:title", "twitter:description"):
        if required not in meta_properties:
            errors.append(f"index.html 缺少元数据 {required}")
    canonical = [
        attrs.get("href")
        for tag, attrs in parser.attrs
        if tag == "link" and attrs.get("rel") == "canonical"
    ]
    if canonical != ["https://estelledc.github.io/algorithm-coach/"]:
        errors.append("canonical 必须唯一且指向正式 Pages URL")
    if not parser.json_ld:
        errors.append("index.html 缺少 JSON-LD")
    else:
        try:
            json.loads(parser.json_ld[0])
        except json.JSONDecodeError as exc:
            errors.append(f"JSON-LD 无效: {exc}")
    for required in REQUIRED_TEXT:
        if required not in text:
            errors.append(f"index.html 缺少必要声明: {required}")
    return parser


def validate_assets(parser: PageParser | None, errors: list[str]) -> None:
    if parser is None:
        return
    for tag, attrs in parser.attrs:
        attr_name = "href" if tag in {"a", "link"} else "src" if tag in {"img", "script"} else ""
        reference = attrs.get(attr_name) if attr_name else None
        if not reference or reference.startswith(("#", "mailto:")):
            continue
        parsed = urlsplit(reference)
        if parsed.scheme or parsed.netloc:
            continue
        if reference.startswith("/"):
            errors.append(f"项目页资源不得使用根路径: {reference}")
            continue
        local_path = SITE_ROOT / parsed.path
        if parsed.path.endswith("/"):
            local_path /= "index.html"
        if not local_path.exists():
            errors.append(f"本地链接或资源不存在: {reference}")
    for tag, attrs in parser.attrs:
        if tag != "img":
            continue
        if "alt" not in attrs:
            errors.append(f"图片缺少 alt: {attrs.get('src', '<unknown>')}")
        if not attrs.get("width") or not attrs.get("height"):
            errors.append(f"图片缺少 width/height: {attrs.get('src', '<unknown>')}")


def validate_portability(errors: list[str]) -> None:
    if not SITE_ROOT.is_dir():
        errors.append("缺少 site 目录")
        return
    for required in (
        "404.html",
        ".nojekyll",
        "assets/site.css",
        "assets/jx/tokens.css",
        "assets/jx/base.css",
        "assets/jx/components.css",
    ):
        if not (SITE_ROOT / required).exists():
            errors.append(f"缺少站点文件: {required}")
    for path in SITE_ROOT.rglob("*"):
        if not path.is_file() or (path.suffix not in TEXT_SUFFIXES and path.name != ".nojekyll"):
            continue
        text = path.read_text(encoding="utf-8")
        for denied in PORTABILITY_DENYLIST:
            if denied.lower() in text.lower():
                errors.append(f"站点含不可公开字符串 {denied!r}: {path.relative_to(REPO_ROOT)}")
        if re.search(r"AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9_]{20,}", text):
            errors.append(f"站点疑似含凭证: {path.relative_to(REPO_ROOT)}")


def main() -> int:
    errors: list[str] = []
    parser = validate_index(errors)
    validate_assets(parser, errors)
    validate_portability(errors)
    if errors:
        for error in sorted(set(errors)):
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("站点契约通过: metadata + accessibility structure + links + public boundary")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
