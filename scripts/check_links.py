#!/usr/bin/env python3
"""
달빛안내 — 링크·에셋·구조 검사

    python3 scripts/check_links.py

모든 HTML의 상대 링크(href/src)를 파일 기준으로 해석해 실제 파일이 있는지 확인하고,
같은 문서 안의 #앵커가 실제 id로 존재하는지, sitemap.xml의 URL이 실제 페이지를 가리키는지 검사한다.
서브경로 배포(GitHub Pages 프로젝트 페이지)를 가정해 루트 절대경로(/...)는 오류로 본다.
더불어 canonical 값, h1 개수, JSON-LD·페이지에 심은 데이터(JSON) 파싱을 함께 확인한다.
"""
import json
import os
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urlparse, unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE_URL = "https://itdy2025.github.io/moonlight"

SKIP_SCHEMES = ("http://", "https://", "mailto:", "tel:", "data:", "javascript:")


class Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []          # (attr, value)
        self.ids = set()
        self._in_script_json = 0

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if d.get("id"):
            self.ids.add(d["id"])
        for a in ("href", "src"):
            if a in d and d[a]:
                self.refs.append((a, d[a]))
        if tag == "a" and d.get("name"):
            self.ids.add(d["name"])


def collect(path):
    with open(path, encoding="utf-8") as f:
        html = f.read()
    c = Collector()
    c.feed(html)
    return c


def html_files():
    out = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "data", "scripts", "node_modules")]
        for f in files:
            if f.endswith(".html"):
                # 구글 서치콘솔 소유권 확인 파일(googleXXXXXXXX.html)은 페이지가 아니라 한 줄짜리 텍스트라 검사에서 뺀다.
                if re.fullmatch(r"google[0-9a-f]+\.html", f):
                    continue
                out.append(os.path.join(base, f))
    return sorted(out)


def main():
    pages = html_files()
    parsed = {p: collect(p) for p in pages}
    errors, warnings, checked = [], [], 0

    for page in pages:
        rel_page = os.path.relpath(page, ROOT)
        for attr, ref in parsed[page].refs:
            if ref.startswith("#"):
                target_id = unquote(ref[1:])
                if target_id and target_id not in parsed[page].ids:
                    errors.append(f"{rel_page}: 같은 문서에 #{target_id} 없음 ({attr})")
                continue
            if ref.startswith(SKIP_SCHEMES):
                if ref.startswith(SITE_URL):
                    u = urlparse(ref)
                    target = os.path.join(ROOT, u.path[len(urlparse(SITE_URL).path):].lstrip("/"))
                    checked += 1
                    if not os.path.exists(target):
                        errors.append(f"{rel_page}: 사이트 절대 URL이 없는 파일 {ref}")
                continue
            if ref.startswith("/"):
                errors.append(f"{rel_page}: 루트 절대경로(서브경로 배포에서 깨짐) {attr}={ref}")
                continue
            path_part = ref.split("?", 1)[0].split("#", 1)[0]
            if not path_part:
                continue
            target = os.path.normpath(os.path.join(os.path.dirname(page), unquote(path_part)))
            checked += 1
            if not os.path.exists(target):
                errors.append(f"{rel_page}: 파일 없음 {attr}={ref}")
                continue
            anchor = ref.split("#", 1)[1] if "#" in ref else ""
            if anchor and os.path.isfile(target) and target.endswith(".html"):
                if anchor not in parsed.get(target, Collector()).ids:
                    errors.append(f"{rel_page}: {ref} 의 #{anchor} 대상 문서에 없음")
    # sitemap
    sm = os.path.join(ROOT, "sitemap.xml")
    if os.path.exists(sm):
        with open(sm, encoding="utf-8") as f:
            locs = re.findall(r"<loc>(.*?)</loc>", f.read())
        for loc in locs:
            if not loc.startswith(SITE_URL + "/"):
                errors.append(f"sitemap.xml: SITE_URL 밖 URL {loc}")
                continue
            rel = loc[len(SITE_URL) + 1:]
            if not os.path.exists(os.path.join(ROOT, rel)):
                errors.append(f"sitemap.xml: 없는 파일 {rel}")
    # canonical·h1·JSON-LD·심어둔 데이터
    for page in pages:
        rel_page = os.path.relpath(page, ROOT).replace(os.sep, "/")
        with open(page, encoding="utf-8") as f:
            html = f.read()
        canon = re.search(r'<link rel="canonical" href="([^"]+)"', html)
        if not canon:
            errors.append(f"{rel_page}: canonical 없음")
        elif canon.group(1) != f"{SITE_URL}/{rel_page}":
            errors.append(f"{rel_page}: canonical 불일치 {canon.group(1)}")
        h1 = len(re.findall(r"<h1[ >]", html))
        if h1 != 1:
            errors.append(f"{rel_page}: h1 {h1}개")
        for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
            try:
                json.loads(m.group(1))
            except Exception as e:
                errors.append(f"{rel_page}: JSON-LD 파싱 실패 {e}")
        for m in re.finditer(r'<script id="(hospital-data|page-data)" type="application/json">(.*?)</script>', html, re.S):
            try:
                payload = json.loads(m.group(2))
                n = len(payload.get("hospitals", []))
                if n == 0:
                    errors.append(f"{rel_page}: {m.group(1)} 병원 0곳")
            except Exception as e:
                errors.append(f"{rel_page}: {m.group(1)} JSON 파싱 실패 {e}")

    # 모든 HTML이 sitemap에 있는지
    listed = set()
    if os.path.exists(sm):
        with open(sm, encoding="utf-8") as f:
            listed = {l[len(SITE_URL) + 1:] for l in re.findall(r"<loc>(.*?)</loc>", f.read())}
    for page in pages:
        rel = os.path.relpath(page, ROOT).replace(os.sep, "/")
        if rel not in listed:
            warnings.append(f"sitemap.xml에 없음: {rel}")

    print(f"HTML {len(pages)}장 · 검사한 링크/에셋 {checked}개")
    if warnings:
        print(f"경고 {len(warnings)}건")
        for w in warnings[:10]:
            print("  ⚠", w)
    if errors:
        print(f"오류 {len(errors)}건")
        for e in errors[:40]:
            print("  ✗", e)
        return 1
    print("오류 0건 — 모든 상대 링크·에셋·sitemap URL이 실제 파일과 맞습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
