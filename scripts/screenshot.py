#!/usr/bin/env python3
"""
미리보기 스크린샷 생성 (개발용)

    python3 -m http.server 8765          # 프로젝트 폴더에서 먼저 실행
    python3 scripts/screenshot.py        # downloads/ 에 PNG 저장

playwright(chromium) 로 데스크톱·모바일 화면을 실제 렌더링해 저장한다.
"""
import os
import sys

from playwright.sync_api import sync_playwright

BASE = os.environ.get("PREVIEW_BASE", "http://127.0.0.1:8765")
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))))), "downloads")

SHOTS = [
    # (파일명, 경로, 뷰포트, 전체페이지 여부, 추가 대기 ms, 스크롤 대상)
    ("moonlight_preview_desktop.png", "/index.html", (1280, 900), False, 900, None),
    ("moonlight_preview_mobile.png", "/index.html", (390, 844), False, 900, None),
    ("moonlight_preview_detail.png", "/regions/gyeonggi-ansan.html", (1280, 1100), False, 900, None),
    ("moonlight_preview_mobile_detail.png", "/regions/gyeonggi-ansan.html", (390, 1600), False, 900, None),
    ("moonlight_preview_list.png", "/index.html", (1280, 1000), False, 900, "#list"),
    ("moonlight_preview_mobile_list.png", "/index.html", (390, 1200), False, 900, "#list"),
]


def main():
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, path, vp, full, wait, scroll in SHOTS:
            ctx = browser.new_context(viewport={"width": vp[0], "height": vp[1]},
                                      device_scale_factor=1,
                                      locale="ko-KR", timezone_id="Asia/Seoul")
            page = ctx.new_page()
            page.goto(BASE + path, wait_until="networkidle")
            page.wait_for_timeout(wait)
            if scroll:
                page.add_style_tag(content="html{scroll-behavior:auto !important}")
                page.eval_on_selector(scroll, "el => el.scrollIntoView({block: 'start'})")
                page.wait_for_timeout(400)
            dest = os.path.join(OUT, name)
            page.screenshot(path=dest, full_page=full)
            print("saved", dest)
            ctx.close()
        browser.close()


if __name__ == "__main__":
    sys.exit(main())
