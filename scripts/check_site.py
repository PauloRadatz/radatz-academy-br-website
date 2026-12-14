#!/usr/bin/env python3
"""Static site integrity validator for Cloudflare Workers Static Assets deployment.

Checks:
  1. Required Cloudflare root files exist in public/ and wrangler.jsonc is valid.
  2. Every HTML file has required head metadata, CSS, JS, and favicon.
  3. All internal href/src references resolve to files, directory indexes, or _redirects.
  4. No internal /index.html links or external staging leftovers (e.g., lovable.app) remain.
  5. All CSS url(...) references resolve to existing files in public/.
  6. No unused/orphaned assets in public/assets/ and no duplicate binary images.
  7. _redirects syntax, status codes, duplicates, and static-file conflict checks.
  8. _headers syntax and rule count checks.

Exit code: 0 on pass, 1 on any error.
"""

from __future__ import annotations

import hashlib
import html.parser
import json
import pathlib
import re
import sys
import urllib.parse

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"

VALID_REDIRECT_CODES = {200, 301, 302, 303, 307, 308}
REQUIRED_ROOT_FILES = [
    "index.html",
    "404.html",
    "_redirects",
    "_headers",
    "robots.txt",
    "favicon.svg",
]


class LinkExtractor(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[tuple[str, str]] = []
        self.has_title = False
        self.has_viewport = False
        self.has_favicon = False
        self.has_css = False
        self.has_js = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title":
            self.has_title = True
        elif tag == "meta" and attr_map.get("name", "").lower() == "viewport":
            self.has_viewport = True
        elif tag == "link":
            rel = attr_map.get("rel", "").lower()
            href = attr_map.get("href", "")
            if "icon" in rel and href:
                self.has_favicon = True
            if "stylesheet" in rel and href:
                self.has_css = True
            if href:
                self.refs.append(("href", href))
        elif tag == "script":
            src = attr_map.get("src", "")
            if src:
                self.has_js = True
                self.refs.append(("src", src))
        else:
            for attr in ("href", "src"):
                val = attr_map.get(attr)
                if val:
                    self.refs.append((attr, val))


def parse_redirects(errors: list[str]) -> set[str]:
    redirects_file = PUBLIC_DIR / "_redirects"
    sources: set[str] = set()
    if not redirects_file.is_file():
        return sources

    rule_count = 0
    for idx, raw in enumerate(
        redirects_file.read_text(encoding="utf-8").splitlines(), start=1
    ):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) not in (2, 3):
            errors.append(f"_redirects:{idx}: expected 2 or 3 tokens, got: {line!r}")
            continue
        source, destination = parts[0], parts[1]
        if not source.startswith("/"):
            errors.append(f"_redirects:{idx}: source must start with '/': {source!r}")
        if not (
            destination.startswith("/")
            or destination.startswith("https://")
            or destination.startswith("http://")
        ):
            errors.append(
                f"_redirects:{idx}: destination must be root-relative or http(s): {destination!r}"
            )
        if len(parts) == 3:
            if not parts[2].isdigit() or int(parts[2]) not in VALID_REDIRECT_CODES:
                errors.append(f"_redirects:{idx}: invalid status code {parts[2]!r}")

        norm = source.rstrip("/") or "/"
        if norm in sources:
            errors.append(f"_redirects:{idx}: duplicate redirect source {source!r}")
        sources.add(norm)
        rule_count += 1

        rel = source.lstrip("/")
        if rel:
            direct = PUBLIC_DIR / rel
            dir_index = PUBLIC_DIR / rel / "index.html"
            if direct.is_file() or dir_index.is_file():
                errors.append(
                    f"_redirects:{idx}: static file exists at {source!r}, which conflicts with Cloudflare redirect"
                )

    if rule_count > 2000:
        errors.append(f"_redirects: exceeds Cloudflare limit ({rule_count} > 2000)")
    return sources


def validate_headers(errors: list[str]) -> int:
    headers_file = PUBLIC_DIR / "_headers"
    if not headers_file.is_file():
        return 0

    rule_count = 0
    in_block = False
    for idx, raw in enumerate(
        headers_file.read_text(encoding="utf-8").splitlines(), start=1
    ):
        stripped = raw.strip()
        if not stripped:
            continue
        if raw.startswith("#"):
            continue
        if stripped.startswith("#"):
            errors.append(
                f"_headers:{idx}: indented comments inside header blocks are unsafe; move to column 0"
            )
            continue
        if not raw[0].isspace():
            if not stripped.startswith("/") and not stripped.startswith("https://"):
                errors.append(f"_headers:{idx}: invalid path pattern {stripped!r}")
            in_block = True
        else:
            if not in_block:
                errors.append(f"_headers:{idx}: header line without preceding path pattern")
                continue
            if ":" not in stripped:
                errors.append(f"_headers:{idx}: malformed header line {stripped!r}")
                continue
            rule_count += 1

    if rule_count > 100:
        errors.append(f"_headers: exceeds Cloudflare 100-rule limit ({rule_count})")
    return rule_count


def validate_wrangler_config(errors: list[str]) -> None:
    wrangler_file = REPO_ROOT / "wrangler.jsonc"
    if not wrangler_file.is_file():
        errors.append("Missing required Cloudflare config: wrangler.jsonc")
        return

    raw = wrangler_file.read_text(encoding="utf-8")
    stripped = re.sub(r"^\s*//.*$", "", raw, flags=re.MULTILINE)
    try:
        cfg = json.loads(stripped)
    except json.JSONDecodeError as exc:
        errors.append(f"wrangler.jsonc: invalid JSON ({exc})")
        return

    if not cfg.get("name"):
        errors.append("wrangler.jsonc: missing 'name'")
    if not cfg.get("compatibility_date"):
        errors.append("wrangler.jsonc: missing 'compatibility_date'")
    assets = cfg.get("assets")
    if not isinstance(assets, dict):
        errors.append("wrangler.jsonc: missing 'assets' object")
        return

    assets_dir = (REPO_ROOT / str(assets.get("directory", ""))).resolve()
    if assets_dir != PUBLIC_DIR.resolve():
        errors.append(
            f"wrangler.jsonc: assets.directory ({assets.get('directory')!r}) must resolve to public/"
        )
    if assets.get("not_found_handling") != "404-page":
        errors.append(
            f"wrangler.jsonc: expected assets.not_found_handling='404-page', got {assets.get('not_found_handling')!r}"
        )


def resolve_internal_path(path: str, redirect_sources: set[str]) -> pathlib.Path | None:
    if not path.startswith("/"):
        return None
    clean = urllib.parse.unquote(path)
    norm = clean.rstrip("/") or "/"
    if norm in redirect_sources:
        return PUBLIC_DIR / "_redirects"
    rel = clean.lstrip("/")
    if not rel:
        candidate = PUBLIC_DIR / "index.html"
        return candidate if candidate.is_file() else None
    candidate = PUBLIC_DIR / rel
    if candidate.is_file():
        return candidate
    if candidate.is_dir() and (candidate / "index.html").is_file():
        return candidate / "index.html"
    return None


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    if not PUBLIC_DIR.is_dir():
        print(f"ERROR: {PUBLIC_DIR} does not exist.", file=sys.stderr)
        return 1

    # 1. Required root files & Wrangler config
    for name in REQUIRED_ROOT_FILES:
        if not (PUBLIC_DIR / name).is_file():
            errors.append(f"Missing required Cloudflare file: public/{name}")
    validate_wrangler_config(errors)

    # 2. _redirects & _headers
    redirect_sources = parse_redirects(errors)
    header_rules = validate_headers(errors)

    # 3. Validate all HTML files & collect referenced assets
    referenced_assets: set[pathlib.Path] = set()
    html_files = sorted(PUBLIC_DIR.rglob("*.html"))
    for html_file in html_files:
        rel = html_file.relative_to(PUBLIC_DIR).as_posix()
        text = html_file.read_text(encoding="utf-8")

        if "lovable.app" in text:
            errors.append(f"{rel}: contains external lovable.app staging asset URL")
        if "fonts.googleapis.com" in text or "cdn.tailwindcss.com" in text:
            errors.append(f"{rel}: production HTML must be zero-CDN (no external fonts/Tailwind CDN)")

        parser = LinkExtractor()
        parser.feed(text)

        if not parser.has_title:
            errors.append(f"{rel}: missing <title>")
        if not parser.has_viewport:
            errors.append(f"{rel}: missing <meta name=\"viewport\">")
        if not parser.has_favicon:
            errors.append(f"{rel}: missing favicon <link>")
        if not parser.has_css:
            errors.append(f"{rel}: missing stylesheet <link>")
        if not parser.has_js:
            errors.append(f"{rel}: missing script tag")

        for attr, ref in parser.refs:
            if ref.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
                continue
            parsed = urllib.parse.urlsplit(ref)
            if parsed.scheme in ("http", "https"):
                continue
            if not parsed.path.startswith("/"):
                errors.append(f"{rel}: non-root-relative {attr}={ref!r}")
                continue
            if parsed.path.endswith("/index.html") or parsed.path == "/index.html":
                errors.append(
                    f"{rel}: internal link should use clean URL instead of index.html ({ref!r})"
                )
            resolved = resolve_internal_path(parsed.path, redirect_sources)
            if resolved is None:
                errors.append(f"{rel}: broken internal {attr}={ref!r}")
            else:
                referenced_assets.add(resolved.resolve())

    # 4. Validate CSS url(...) references
    css_files = sorted(PUBLIC_DIR.rglob("*.css"))
    for css_file in css_files:
        rel = css_file.relative_to(PUBLIC_DIR).as_posix()
        css_text = css_file.read_text(encoding="utf-8")
        for match in re.finditer(r'url\(["\']?([^"\')]+)["\']?\)', css_text):
            target = match.group(1).strip()
            if target.startswith(("data:", "http://", "https://", "#", "%23")):
                continue
            resolved = resolve_internal_path(target, redirect_sources)
            if resolved is None:
                errors.append(f"{rel}: broken CSS url({target!r})")
            else:
                referenced_assets.add(resolved.resolve())

    # 5. Check for orphaned assets in public/assets/
    assets_dir = PUBLIC_DIR / "assets"
    all_assets = [
        p.resolve()
        for p in sorted(assets_dir.rglob("*"))
        if p.is_file() and p.suffix.lower() != ".txt"
    ]
    for asset in all_assets:
        if asset not in referenced_assets:
            rel = asset.relative_to(PUBLIC_DIR.resolve()).as_posix()
            errors.append(f"Orphaned/unreferenced asset: public/{rel}")

    # 6. Check for duplicate binary images
    images_dir = PUBLIC_DIR / "assets" / "images"
    seen_hashes: dict[str, str] = {}
    if images_dir.is_dir():
        for img in sorted(images_dir.iterdir()):
            if not img.is_file():
                continue
            digest = hashlib.sha256(img.read_bytes()).hexdigest()
            if digest in seen_hashes:
                errors.append(
                    f"Duplicate image binary: {img.name} matches {seen_hashes[digest]}"
                )
            else:
                seen_hashes[digest] = img.name

    print(
        f"Checked {len(html_files)} HTML pages, {len(css_files)} stylesheet(s), "
        f"{len(all_assets)} static asset(s), {len(redirect_sources)} redirect(s), "
        f"and {header_rules} header rule(s)."
    )

    if warnings:
        print(f"\nWarnings ({len(warnings)}):")
        for w in warnings:
            print(f"  WARN: {w}")

    if errors:
        print(f"\nErrors ({len(errors)}):", file=sys.stderr)
        for e in errors:
            print(f"  ERROR: {e}", file=sys.stderr)
        return 1

    print("All site integrity checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
