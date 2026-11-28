#!/usr/bin/env python3
"""
달빛안내 — 서브경로 배포 검수 (GitHub Pages 프로젝트 페이지 흉내)

    python3 scripts/check_subpath.py

사이트를 임시 폴더의 `moonlight/` 하위 경로에 그대로 복사해 로컬 서버로 띄운 뒤,
`http://127.0.0.1:<port>/moonlight/` 에서 실제로 렌더링해
  · CSS·JS가 상대경로로 정상 로드되는지 (스타일 적용 여부)
  · 메인 → 지역 페이지 → 메인 이동이 서브경로에서 동작하는지
  · 필터·진료 상태 배지 스크립트가 동작하는지
를 확인하고, 데스크톱·모바일 스크린샷을 downloads/ 에 남긴다.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
WORKSPACE = os.path.dirname(os.path.dirname(PROJECT))
OUT = os.path.join(WORKSPACE, "downloads")
PORT = 8771
SUBDIR = "moonlight"
COPY = ["index.html", "about.html", "contact.html", "privacy.html",
        "robots.txt", "sitemap.xml", "ads.txt", "static", "regions"]


def wait_server(url, tries=40):
    for _ in range(tries):
        try:
            urllib.request.urlopen(url, timeout=1)
            return True
        except Exception:
            time.sleep(0.25)
    return False


def main():
    tmp = tempfile.mkdtemp(prefix="moonlight-subpath-")
    root = os.path.join(tmp, SUBDIR)
    os.makedirs(root)
    for name in COPY:
        src = os.path.join(PROJECT, name)
        dst = os.path.join(root, name)
        if os.path.isdir(src):
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)

    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                           cwd=tmp, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{PORT}/{SUBDIR}"
    checks, problems = [], []

    try:
        if not wait_server(base + "/index.html"):
            print("서버가 뜨지 않았습니다")
            return 1
        os.makedirs(OUT, exist_ok=True)
        with sync_playwright() as p:
            browser = p.chromium.launch()

            def ctx(width, height):
                return browser.new_context(viewport={"width": width, "height": height},
                                           device_scale_factor=1, locale="ko-KR",
                                           timezone_id="Asia/Seoul")

            # 1) 메인 (데스크톱)
            c = ctx(1280, 900)
            pg = c.new_page()
            failed = []
            pg.on("requestfailed", lambda r: failed.append(r.url))
            pg.goto(base + "/index.html", wait_until="networkidle")
            pg.wait_for_timeout(700)

            sheets = pg.evaluate("document.styleSheets.length")
            header_bg = pg.evaluate("getComputedStyle(document.querySelector('.site-header')).backgroundColor")
            cards = pg.locator("#hospital-list article.hospital").count()
            open_badges = pg.locator("#hospital-list .status.open").count()
            checks.append(f"메인 CSS: stylesheet {sheets}개, header 배경 {header_bg}")
            checks.append(f"메인 카드 {cards}장 렌더링, '지금 진료 중' 배지 {open_badges}개")
            if sheets < 2 or header_bg in ("rgba(0, 0, 0, 0)", "transparent"):
                problems.append("메인에서 CSS가 적용되지 않았습니다")
            if cards < 50:
                problems.append(f"메인 카드가 {cards}장뿐입니다 (JS 실행 문제)")

            # 필터 동작
            pg.click("button[data-filter='sunday']")
            pg.wait_for_timeout(300)
            sunday_cards = pg.locator("#hospital-list article.hospital").count()
            pg.click("button[data-filter='sunday']")
            pg.wait_for_timeout(300)
            checks.append(f"필터 '일요일 진료' → 카드 {sunday_cards}장, 해제 후 {pg.locator('#hospital-list article.hospital').count()}장")
            if not (0 < sunday_cards < cards):
                problems.append("필터가 결과를 좁히지 못했습니다")
            pg.screenshot(path=os.path.join(OUT, "moonlight_itdy_subpath_desktop.png"))

            # 2) 메인 지역 링크 → 지역 페이지 (상대경로 ./regions/)
            region_href = pg.get_attribute("a.region-card", "href")
            pg.click("a.region-card")
            pg.wait_for_load_state("networkidle")
            pg.wait_for_timeout(500)
            url1 = pg.url
            sheets1 = pg.evaluate("document.styleSheets.length")
            slots = pg.evaluate("""() => {
                const el = document.querySelector('.status-slot');
                return el ? el.className : null; }""")
            checks.append(f"지역 페이지 이동: {region_href} → {url1.split(str(PORT))[-1]} (CSS {sheets1}개, 상태배지 {'계산됨' if slots and 'status-slot' in slots else slots})")
            if f"/{SUBDIR}/regions/" not in url1:
                problems.append(f"지역 페이지 URL이 서브경로가 아닙니다: {url1}")
            if sheets1 < 2:
                problems.append("지역 페이지에서 ../static/style.css 가 로드되지 않았습니다")
            if not slots or slots.strip().endswith("status-slot"):
                problems.append("지역 페이지 상태 배지가 계산되지 않았습니다")

            # 3) 지역 페이지 → 전국 목록 (../index.html) → 홈 배너 (../index.html)
            pg.click("a.btn[href='../index.html']")
            pg.wait_for_load_state("networkidle")
            url2 = pg.url
            checks.append(f"← 전국 목록으로 → {url2.split(str(PORT))[-1]}")
            if not url2.endswith(f"/{SUBDIR}/index.html"):
                problems.append(f"전국 목록 복귀 URL이 다릅니다: {url2}")

            # 4) 푸터 → 소개·문의·개인정보
            for label, expect in (("소개", "/about.html"), ("개인정보처리방침", "/privacy.html"), ("문의", "/contact.html")):
                pg.goto(base + "/index.html", wait_until="networkidle")
                pg.locator("footer a", has_text=label).first.click()
                pg.wait_for_load_state("networkidle")
                ok = pg.url.endswith(f"/{SUBDIR}{expect}")
                mail = pg.locator("a[href^='mailto:']").first.get_attribute("href") if pg.locator("a[href^='mailto:']").count() else ""
                checks.append(f"푸터 '{label}' → {pg.url.split(str(PORT))[-1]} {'OK' if ok else 'FAIL'} {mail}")
                if not ok:
                    problems.append(f"푸터 '{label}' 링크가 틀렸습니다: {pg.url}")

            # 5) 모바일 화면
            cm = ctx(390, 844)
            pm = cm.new_page()
            pm.goto(base + "/index.html", wait_until="networkidle")
            pm.wait_for_timeout(600)
            overflow = pm.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            checks.append(f"모바일 390px 가로 넘침 {overflow}px")
            if overflow > 1:
                problems.append(f"모바일에서 가로 스크롤이 생깁니다 ({overflow}px)")
            pm.screenshot(path=os.path.join(OUT, "moonlight_itdy_subpath_mobile.png"))

            if failed:
                problems.append("실패한 요청: " + ", ".join(failed[:5]))

            browser.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=5)
        except Exception:
            srv.kill()
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"검수 주소: {base}/ (임시 서버는 종료했습니다)")
    for c in checks:
        print("  ·", c)
    print("스크린샷:", os.path.join(OUT, "moonlight_itdy_subpath_desktop.png"),
          "/", os.path.join(OUT, "moonlight_itdy_subpath_mobile.png"))
    if problems:
        print(f"문제 {len(problems)}건")
        for p_ in problems:
            print("  ✗", p_)
        return 1
    print("문제 0건 — 서브경로에서 CSS·JS·링크·필터·상태배지 모두 정상입니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
