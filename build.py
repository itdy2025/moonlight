#!/usr/bin/env python3
"""
달빛안내 — 정적 사이트 생성 스크립트

    python3 build.py            # 전국 시·도/시·군·구 페이지 전부 생성
    python3 build.py --only gyeonggi-ansan seoul   # 특정 지역만 다시 생성

입력  data/hospitals.json   (scripts/collect.py 가 만든 정제 데이터)
출력  index.html
      regions/{slug}.html   시·도 16장 + 시·군·구 128장
      about.html, privacy.html, contact.html   고정 안내 페이지
      sitemap.xml, robots.txt, ads.txt
"""
import argparse
import json
import os
import re
import shutil
from datetime import datetime, timedelta, timezone
from html import escape as _esc

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(ROOT, "data", "hospitals.json")
STATIC = os.path.join(ROOT, "static")
OUT_REGIONS = os.path.join(ROOT, "regions")

# 실제 도메인을 연결하면 이 값만 바꾸면 됩니다. (끝에 / 없이)
# GitHub Pages 프로젝트 페이지: https://itdy2025.github.io/moonlight/ — 모든 내부 링크는 상대경로라
# 이 서브경로 아래에서도 그대로 동작합니다.
SITE_URL = "https://itdy2025.github.io/moonlight"
SITE_NAME = "달빛안내"
SITE_TAGLINE = "전국 달빛어린이병원 진료시간 안내"
KST = timezone(timedelta(hours=9))

# 부모들이 실제로 많이 쓰는 연관 검색어(야간 소아과·주말·일요일·공휴일 소아과).
# 나열이 아니라 문장·FAQ·지역 페이지 안내에 자연스럽게 녹여 쓴다.
BASE_KEYWORDS = (
    "달빛어린이병원,달빛병원,야간 소아과,소아과 야간진료,소아 야간진료,"
    "일요일 소아과,주말 소아과,공휴일 소아과,밤에 여는 소아과,응급실 대신,아이 열,소아청소년과"
)
# 지역 페이지 keywords 뒤에 붙는 핵심어(지역어만으로 끝나지 않도록)
CORE_KEYWORDS = "달빛어린이병원,달빛병원,야간 소아과,소아과 야간진료,일요일 소아과,주말 소아과,공휴일 소아과"

# ---------------------------------------------------------------- 슬러그
SIDO_SLUG = {
    "서울": "seoul", "부산": "busan", "대구": "daegu", "인천": "incheon",
    "광주": "gwangju", "대전": "daejeon", "울산": "ulsan", "세종": "sejong",
    "경기": "gyeonggi", "강원": "gangwon", "충북": "chungbuk", "충남": "chungnam",
    "전북": "jeonbuk", "전남광주": "jeonnam-gwangju", "전남": "jeonnam",
    "경북": "gyeongbuk", "경남": "gyeongnam", "제주": "jeju",
}

TOKEN_SLUG = {
    "강남구": "gangnam-gu", "강동구": "gangdong-gu", "강릉시": "gangneung",
    "강서구": "gangseo-gu", "거제시": "geoje", "거창군": "geochang-gun",
    "검단구": "geomdan-gu", "경산시": "gyeongsan", "경주시": "gyeongju",
    "계양구": "gyeyang-gu", "고양시": "goyang", "공주시": "gongju",
    "광명시": "gwangmyeong", "광산구": "gwangsan-gu", "광양시": "gwangyang",
    "광주시": "gwangju", "광진구": "gwangjin-gu", "구로구": "guro-gu",
    "구리시": "guri", "구미시": "gumi", "군산시": "gunsan",
    "권선구": "gwonseon-gu", "금정구": "geumjeong-gu", "기장군": "gijang-gun",
    "기흥구": "giheung-gu", "김제시": "gimje", "김포시": "gimpo",
    "김해시": "gimhae", "나주시": "naju", "남구": "nam-gu",
    "남양주시": "namyangju", "남원시": "namwon", "남해군": "namhae-gun",
    "노원구": "nowon-gu", "단원구": "danwon-gu", "달서구": "dalseo-gu",
    "달성군": "dalseong-gun", "대덕구": "daedeok-gu", "덕양구": "deogyang-gu",
    "덕진구": "deokjin-gu", "동구": "dong-gu", "동래구": "dongnae-gu",
    "동안구": "dongan-gu", "동탄구": "dongtan-gu", "마산회원구": "masan-hoewon-gu",
    "마포구": "mapo-gu", "목포시": "mokpo", "미추홀구": "michuhol-gu",
    "밀양시": "miryang", "부산진구": "busanjin-gu", "부안군": "buan-gun",
    "부천시": "bucheon", "부평구": "bupyeong-gu", "북구": "buk-gu",
    "분당구": "bundang-gu", "사천시": "sacheon", "사하구": "saha-gu",
    "상당구": "sangdang-gu", "서구": "seo-gu", "서귀포시": "seogwipo",
    "서북구": "seobuk-gu", "서산시": "seosan", "서초구": "seocho-gu",
    "서해구": "seohae-gu", "성남시": "seongnam", "성동구": "seongdong-gu",
    "성북구": "seongbuk-gu", "성산구": "seongsan-gu", "세종시": "sejong",
    "소사구": "sosa-gu", "속초시": "sokcho", "송파구": "songpa-gu",
    "수성구": "suseong-gu", "수영구": "suyeong-gu", "수원시": "suwon",
    "수지구": "suji-gu", "순천시": "suncheon", "아산시": "asan",
    "안산시": "ansan", "안성시": "anseong", "안양시": "anyang",
    "양산시": "yangsan", "양주시": "yangju", "양천구": "yangcheon-gu",
    "여수시": "yeosu", "연수구": "yeonsu-gu", "영도구": "yeongdo-gu",
    "영등포구": "yeongdeungpo-gu", "영월군": "yeongwol-gun",
    "영종구": "yeongjong-gu", "영천시": "yeongcheon", "영통구": "yeongtong-gu",
    "오산시": "osan", "완산구": "wansan-gu", "용인시": "yongin",
    "울주군": "ulju-gun", "원미구": "wonmi-gu", "원주시": "wonju",
    "유성구": "yuseong-gu", "은평구": "eunpyeong-gu", "의왕시": "uiwang",
    "의정부시": "uijeongbu", "일산서구": "ilsanseo-gu", "장안구": "jangan-gu",
    "전주시": "jeonju", "제주시": "jeju", "중구": "jung-gu",
    "중랑구": "jungnang-gu", "진주시": "jinju", "진천군": "jincheon-gun",
    "창원시": "changwon", "천안시": "cheonan", "청원구": "cheongwon-gu",
    "청주시": "cheongju", "춘천시": "chuncheon", "충주시": "chungju",
    "태백시": "taebaek", "통영시": "tongyeong", "파주시": "paju",
    "팔달구": "paldal-gu", "평택시": "pyeongtaek", "포천시": "pocheon",
    "포항시": "pohang", "하남시": "hanam", "함양군": "hamyang-gun",
    "해운대구": "haeundae-gu", "화성시": "hwaseong", "흥덕구": "heungdeok-gu",
}

SIDO_ORDER = ["서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종",
              "경기", "강원", "충북", "충남", "전북", "전남광주", "전남",
              "경북", "경남", "제주"]


def sigungu_slug(sigungu):
    parts = [TOKEN_SLUG.get(t, re.sub(r"[^a-z0-9-]", "", t.lower()) or "area")
             for t in sigungu.split()]
    return "-".join(parts)


def region_slug(sido, sigungu=None):
    base = SIDO_SLUG.get(sido, "etc")
    return base if not sigungu else base + "-" + sigungu_slug(sigungu)


# ---------------------------------------------------------------- 포맷 유틸
def esc(s):
    return _esc("" if s is None else str(s), quote=True)


def fmt_range(s):
    if not s:
        return ""
    p = s.split("~")
    return p[0] + "–" + p[1] if len(p) == 2 else s


def hours_rows(h):
    hours = h["hours"]
    sun = hours.get("sun", "")
    weeks = hours.get("sun_weeks", "")
    if sun and weeks and weeks != "1,2,3,4,5":
        sun = f"{sun} ({weeks.replace(',', '·')}째주)"
    weekday = hours.get("weekday", "")
    if not weekday and (hours.get("sat") or hours.get("sun") or hours.get("holiday")):
        weekday = "미등록"
    return [("평일", weekday), ("토요일", hours.get("sat", "")),
            ("일요일", sun), ("공휴일", hours.get("holiday", ""))]


def closing_minute(v):
    m = re.search(r"~(\d{1,2}):(\d{2})", v or "")
    if not m:
        return None
    return int(m.group(1)) * 60 + int(m.group(2))


def facility_short(h):
    f = (h.get("facility") or "").split(">")[-1].strip()
    return f or ("의원" if h["name"].endswith("의원") else "병원")


def is_late_evening(h):
    """평일 23시 이후까지 진료"""
    hours = h["hours"]
    for k in ("mon", "tue", "wed", "thu", "fri"):
        c = closing_minute(hours.get(k, ""))
        if c and c >= 23 * 60:
            return True
    return False


def has_open_hours(h):
    hours = h["hours"]
    return any(hours.get(k) for k in ("weekday", "sat", "sun", "holiday"))


def human_weeks(weeks):
    if not weeks or weeks == "1,2,3,4,5":
        return "매주 일요일"
    return "·".join(weeks.split(",")) + "째주 일요일"


# ---------------------------------------------------------------- 통계
def region_stats(hs):
    n = len(hs)
    return {
        "n": n,
        "late": sum(1 for h in hs if is_late_evening(h)),
        "sunday": sum(1 for h in hs if h["hours"].get("sun")),
        "saturday": sum(1 for h in hs if h["hours"].get("sat")),
        "holiday": sum(1 for h in hs if h["hours"].get("holiday")),
        "vulnerable": sum(1 for h in hs if h["kind"] == "취약지"),
    }


# ---------------------------------------------------------------- 카드
def card_html(h, with_status_slot=True):
    rows = "".join(
        f'<div><dt>{esc(lbl)}</dt><dd class="{"" if val else "off"}">'
        f'{esc(fmt_range(val)) if val else "휴진"}</dd></div>'
        for lbl, val in hours_rows(h)
    )
    badges = [
        f'<span class="badge {"warn" if h["kind"] == "취약지" else "mint"}">'
        f'{"취약지 야간·휴일" if h["kind"] == "취약지" else "달빛어린이병원"}</span>',
        f'<span class="badge">{esc(h["sido"])} {esc(h["sigungu"])}</span>',
        f'<span class="badge">{esc(facility_short(h))}</span>',
    ]
    tel = re.sub(r"[^0-9]", "", h.get("tel") or "")
    status = ('<span class="status closed status-slot" data-code="' + esc(h["code"]) +
              '">진료시간 확인</span>') if with_status_slot else ""
    if not has_open_hours(h):
        warn = ('<p class="addr" style="color:#b25a2b">등록된 운영시간이 없습니다. '
                '방문 전 전화로 확인하세요.</p>')
    elif not h["hours"].get("weekday"):
        warn = ('<p class="addr" style="color:#8a6a2b">평일 진료시간이 등록되어 있지 않습니다. '
                '평일 방문 전 전화로 확인하세요.</p>')
    else:
        warn = ""
    return f'''<article class="hospital" id="h-{esc(h["code"])}" data-code="{esc(h["code"])}">
  <div class="hospital-top">
    <div>
      <h3>{esc(h["name"])}</h3>
      <div class="badges">{''.join(badges)}</div>
    </div>
    {status}
  </div>
  <p class="addr">{esc(h["addr"])}</p>
  {warn}
  <dl class="hours">{rows}</dl>
  <div class="hospital-actions">
    {f'@@TEL@@' if tel else ''}
    <button type="button" class="btn ghost map-jump" data-map-code="{esc(h["code"])}">지도에서 보기</button>
    <a class="btn" target="_blank" rel="noopener" href="https://map.kakao.com/link/search/{esc(h["name"] + " " + h["addr"])}">카카오맵</a>
  </div>
</article>'''


def render_card(h, with_status_slot=True):
    html = card_html(h, with_status_slot)
    tel = re.sub(r"[^0-9]", "", h.get("tel") or "")
    btn = (f'<a class="btn primary tel" href="tel:{tel}">전화 {esc(h["tel"])}</a>'
           if tel else "")
    return html.replace("@@TEL@@", btn)


# ---------------------------------------------------------------- 전체 지도
def map_panel(hs, area_label="전국"):
    """상단 전체 지도 패널 — Leaflet + OpenStreetMap (static/leaflet 로컬 벤더링)"""
    n = len(hs)
    vul = sum(1 for h in hs if h["kind"] == "취약지")
    moon = n - vul
    vul_legend = (
        f'<span><i class="pin-key pin-vul" aria-hidden="true">야</i>취약지 야간·휴일 <b>{vul}</b></span>'
        if vul else ""
    )
    return f'''<section class="map-panel" id="map-panel" tabindex="-1" aria-labelledby="map-title">
  <div class="map-head">
    <div class="map-head-text">
      <h2 id="map-title">지도에서 한눈에 보기</h2>
      <p>핀을 누르면 병원 이름·전화·오늘 진료시간과 길찾기 링크가 바로 뜹니다. <b id="map-visible">{n}</b>곳 표시 중</p>
    </div>
    <div class="map-legend" aria-label="지도 범례">
      <span><i class="pin-key pin-moon" aria-hidden="true">달</i>달빛어린이병원 <b>{moon}</b></span>
      {vul_legend}
      <span><i class="pin-key pin-ring" aria-hidden="true"></i>지금 진료 중 <b data-map-open-count>0</b></span>
    </div>
  </div>
  <div id="map" role="application" aria-label="{esc(area_label)} 달빛어린이병원 지도"></div>
  <p class="map-foot">
    <span>카드의 <b>지도에서 보기</b>를 누르면 해당 병원으로 지도가 이동하고 말풍선이 열립니다.</span>
    <span>지도 © OpenStreetMap contributors</span>
  </p>
  <p class="map-empty" id="map-empty" hidden>조건에 맞는 병원이 없습니다. 필터를 해제해 보세요.</p>
</section>'''


def region_filter_bar(label):
    return f'''<form class="region-filter" id="region-filter" role="search" onsubmit="return false">
  <div class="rf-row">
    <input id="rf-q" type="search" placeholder="{esc(label)}에서 병원 이름·주소로 찾기" autocomplete="off" aria-label="{esc(label)} 병원 검색">
  </div>
  <div class="chips" role="group" aria-label="빠른 필터">
    <button type="button" class="chip" data-rfilter="open" aria-pressed="false"><span class="dot"></span>지금 진료 중</button>
    <button type="button" class="chip" data-rfilter="sunday" aria-pressed="false">일요일 진료</button>
    <button type="button" class="chip" data-rfilter="late" aria-pressed="false">평일 밤 11시 이후까지</button>
    <button type="button" class="chip" data-rfilter="only" aria-pressed="false">달빛어린이병원만</button>
    <button type="button" class="chip" id="rf-reset">필터 초기화</button>
  </div>
</form>'''


# ---------------------------------------------------------------- 공통 레이아웃
def layout(title, description, canonical, body, jsonld=None, rel_root=".", keywords=None,
           with_map=False):
    jsonld_tag = ""
    if jsonld:
        jsonld_tag = ('<script type="application/ld+json">' +
                      json.dumps(jsonld, ensure_ascii=False) + "</script>")
    leaflet_css = (f'<link rel="stylesheet" href="{rel_root}/static/leaflet/leaflet.css">'
                   if with_map else "")
    leaflet_js = (f'<script src="{rel_root}/static/leaflet/leaflet.js"></script>\n'
                  if with_map else "")
    map_js = (f'<script src="{rel_root}/static/map.js" defer></script>\n' if with_map else "")
    return f'''<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="keywords" content="{esc(keywords or BASE_KEYWORDS)}">
<meta name="robots" content="index,follow">
<meta name="author" content="{SITE_NAME}">
<link rel="canonical" href="{SITE_URL}/{canonical}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{SITE_URL}/{canonical}">
<meta property="og:locale" content="ko_KR">
<meta name="twitter:card" content="summary">
<meta name="theme-color" content="#17324d">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='9' fill='%2317324d'/%3E%3Cpath d='M20.5 8a8.5 8.5 0 1 0 0 16 9.5 9.5 0 0 1 0-16z' fill='%23ffe9a8'/%3E%3C/svg%3E">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="{rel_root}/static/style.css">
{leaflet_css}
{jsonld_tag}
</head>
<body>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="{rel_root}/index.html">
      <span class="brand-mark" aria-hidden="true">☾</span>
      <span class="brand-name">{SITE_NAME}</span>
      <span class="brand-sub">· {SITE_TAGLINE}</span>
    </a>
    <nav class="site-nav" aria-label="주요 메뉴">
      <a href="{rel_root}/index.html#list">병원 찾기</a>
      <a href="{rel_root}/index.html#map-panel">전체 지도</a>
      <a href="{rel_root}/index.html#guide">이용 안내</a>
      <a href="{rel_root}/index.html#regions">지역별</a>
    </nav>
  </div>
</header>
<main id="main">
{body}
</main>
<footer class="site-footer">
  <div class="wrap footer-grid">
    <div>
      <p><strong>{SITE_NAME}</strong> — {SITE_TAGLINE}</p>
      <p>자료 출처: 응급의료포털 E-Gen(중앙응급의료센터) 달빛어린이병원 목록·진료시간. 공개된 사실 정보만 정리해 안내합니다.</p>
      <p>기준일 {REF_MONTH}. 병원 지정과 진료시간은 바뀔 수 있으니 방문 전 전화로 확인하세요.</p>
    </div>
    <div>
      <p><strong>응급 상황</strong> — 호흡곤란·경련·의식저하처럼 급한 증상은 119에 신고하거나 가까운 응급실로 가세요.</p>
      <p>야간·휴일 진료 상담: 119 구급상황관리센터, 보건복지상담센터 129</p>
    </div>
    <div>
      <p class="footer-links"><a href="{rel_root}/about.html">소개</a><span>·</span><a href="{rel_root}/privacy.html">개인정보처리방침</a><span>·</span><a href="{rel_root}/contact.html">문의</a></p>
      <p>© {YEAR} {SITE_NAME}. 정보 제공 목적의 안내 사이트이며, 의료 진단·상담을 대신하지 않습니다.</p>
      <p>본 사이트는 Google AdSense 광고를 게재할 수 있습니다. 자세한 내용은 <a href="{rel_root}/privacy.html">개인정보처리방침</a>을 확인하세요.</p>
    </div>
  </div>
</footer>
{leaflet_js}<script src="{rel_root}/static/app.js" defer></script>
{map_js}</body>
</html>
'''


# ---------------------------------------------------------------- 안내 문구
GUIDE_STEPS = [
    ("증상을 먼저 확인하세요", "열·구토·설사·기침처럼 가벼운 증상이면 달빛어린이병원이 맞습니다. 숨쉬기 힘들거나 의식이 흐리고 경련이 있는 경우는 응급실로 바로 가야 합니다."),
    ("오늘 문을 여는지 확인하세요", "달빛어린이병원은 병원마다 여는 요일과 시간이 다릅니다. 이 사이트의 진료시간 표에서 오늘 요일 칸을 먼저 보고, 일요일은 몇째 주까지 여는지도 함께 확인하세요."),
    ("전화로 접수 가능 시간을 물어보세요", "진료시간은 접수 기준입니다. 환자가 몰리면 마감이 빨라질 수 있어 출발 전에 전화로 대기 인원과 접수 마감 시간을 묻는 편이 안전합니다."),
    ("진찰·처방 후에는 약국을 확인하세요", "야간에 문을 여는 약국이 따로 있습니다. 처방전을 받으면 병원 근처 심야 약국이나 24시간 약국 위치를 함께 확인하세요."),
    ("다음 날 아침에도 상태를 살피세요", "밤 진료는 응급 처치에 가깝습니다. 열이 계속되거나 증상이 나빠지면 다음 날 소아청소년과에서 다시 진료받는 것이 좋습니다."),
]

COMPARE_ROWS = [
    ("대상 환자", "만 18세 이하 소아·청소년의 가벼운 증상", "중증·응급 환자, 중증도 분류 후 진료"),
    ("진료 형태", "소아청소년과 중심의 일반 외래 진료", "응급의학과 중심의 응급 진료"),
    ("진료비", "외래 진찰료 기준(응급의료관리료 없음)", "응급의료관리료가 더해져 부담이 큰 편"),
    ("대기 시간", "비교적 짧은 편", "중증 환자가 우선이라 경증은 오래 기다릴 수 있음"),
    ("운영 시간", "병원별로 평일 야간·주말·공휴일 일부", "대개 24시간"),
    ("이럴 때", "열, 장염, 감기, 가벼운 다침", "호흡곤란, 경련, 의식저하, 심한 탈수"),
]

FAQ = [
    ("‘달빛병원’과 ‘달빛어린이병원’은 같은 곳인가요?",
     "같은 곳입니다. 정식 명칭은 보건복지부와 응급의료포털 E-Gen이 쓰는 ‘달빛어린이병원’이고, ‘달빛병원’은 이를 짧게 줄여 부르는 말입니다. 부모들 사이에서는 ‘달빛병원’으로 검색하는 경우도 많아, 이 사이트는 두 이름을 함께 안내합니다. 아래 목록에 있는 곳은 모두 같은 달빛어린이병원 지정 기관입니다."),
    ("달빛어린이병원은 응급실인가요?",
     "아닙니다. 응급실이 아니라 야간·휴일에 문을 여는 소아청소년과 외래입니다. 응급의료기관이 아니므로 중증 환자를 위한 장비와 인력은 갖추지 않은 곳이 많습니다. 아이가 힘들어하거나 증상이 급하면 119에 도움을 요청하세요."),
    ("몇 살까지 진료받을 수 있나요?",
     "만 18세 이하 소아·청소년이 대상입니다. 성인은 일반 병·의원이나 응급실을 이용해야 합니다. 생후 몇 개월 되지 않은 아기의 발열처럼 월령이 어린 경우는 달빛어린이병원보다 응급실이 안전할 수 있으니 119 상담을 먼저 받으세요."),
    ("예약 없이 가도 되나요?",
     "대부분 예약 없이 접수 순서대로 진료합니다. 다만 야간에는 환자가 몰릴 수 있어 출발 전에 전화로 접수 가능 여부와 대기 시간을 확인하는 것이 좋습니다."),
    ("진료비는 얼마나 나오나요?",
     "응급실이 아니라 외래이므로 일반 진찰료 체계가 적용되고 응급의료관리료는 붙지 않습니다. 다만 야간·공휴일에는 병원별로 가산이 붙을 수 있고, 검사나 처치 여부에 따라 달라지므로 정확한 금액은 병원에 문의하세요."),
    ("주말과 공휴일에도 문을 여나요?",
     "병원마다 다릅니다. 토요일만 여는 곳, 일요일까지 여는 곳, 공휴일은 쉬는 곳이 섞여 있습니다. 이 사이트의 진료시간 표와 E-Gen 최신 목록을 함께 확인하고, 명절 연휴에는 운영시간이 따로 공지되므로 전화 확인이 필요합니다."),
    ("목록에 있는데 갔더니 문이 닫혀 있었어요.",
     "지정이 해제되었거나 의료기관 사정으로 임시 휴진일 수 있습니다. E-Gen은 실시간으로 '진료중·진료종료·임시중단'을 표시하므로 방문 직전에 확인하고, 급하면 119 구급상황관리센터에서 가까운 진료 가능 기관을 안내받으세요."),
]


def faq_html(items):
    return "\n".join(
        f'<details class="faq"><summary>{esc(q)}</summary><p>{esc(a)}</p></details>'
        for q, a in items
    )


def faq_jsonld(items):
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q,
             "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in items
        ],
    }


# ---------------------------------------------------------------- 연관 검색어 보강
def clock_text(minutes):
    """마감 시각을 말로 — 1380→밤 11시, 1440→자정, 1500→다음 날 1시"""
    h, m = divmod(minutes, 60)
    suffix = f" {m}분" if m else ""
    if h == 24:
        return "자정" if m == 0 else f"다음 날 0시{suffix}"
    if h > 24:
        return f"다음 날 새벽 {h - 24}시{suffix}"
    if h < 6:
        return f"다음 날 새벽 {h}시{suffix}"
    if h < 12:
        return f"오전 {h}시{suffix}"
    if h < 18:
        return f"오후 {h - 12}시{suffix}"
    if h < 21:
        return f"저녁 {h - 12}시{suffix}"
    return f"밤 {h - 12}시{suffix}"


def latest_weekday_close(hs):
    """지역에서 평일 가장 늦게 마감하는 시각(분). 없으면 None"""
    best = None
    for h in hs:
        for k in ("mon", "tue", "wed", "thu", "fri"):
            c = closing_minute(h["hours"].get(k, ""))
            if c and (best is None or c > best):
                best = c
    return best


def region_keywords(label, area):
    """지역 페이지 meta keywords — 지역+연관 검색어를 앞에, 공통어를 뒤에"""
    keys = [
        f"{label} 야간 소아과",
        f"{label} 소아과 야간진료",
        f"{label} 소아 야간진료",
        f"{label} 일요일 소아과",
        f"{label} 주말 소아과",
        f"{label} 공휴일 소아과",
        f"{label} 달빛어린이병원",
        f"{label} 달빛병원",
    ]
    if area and area != label:
        keys += [f"{area} 야간 소아과", f"{area} 일요일 소아과", f"{area} 공휴일 소아과"]
    out = []
    for k in keys + CORE_KEYWORDS.split(","):
        k = k.strip()
        if k and k not in out:
            out.append(k)
    return ",".join(out)


def region_faq(stats, label, latest):
    """지역 페이지 FAQ — 지역명을 넣은 야간·일요일·공휴일 소아과 문답"""
    if latest:
        latest_text = (f"{label}에서 평일 가장 늦게까지 하는 곳은 {clock_text(latest)}까지 진료합니다.")
    else:
        latest_text = f"{label}는 평일 마감 시간이 등록된 곳이 많지 않습니다."
    return [
        (f"{label}에 야간 소아과(달빛어린이병원)는 몇 곳 있나요?",
         f"{label}에는 달빛어린이병원과 취약지 소아 야간·휴일 진료기관이 모두 {stats['n']}곳 있습니다. "
         f"이 가운데 평일 밤 11시 이후까지 하는 곳이 {stats['late']}곳, 토요일 진료 {stats['saturday']}곳, "
         f"일요일 진료 {stats['sunday']}곳, 공휴일 진료 {stats['holiday']}곳입니다. 위 목록의 진료시간 표에서 요일별로 확인할 수 있습니다."),
        (f"{label}에서 일요일이나 공휴일에 문 여는 소아과는 어디인가요?",
         f"위 목록에서 일요일 칸에 시간이 적힌 곳이 일요일 소아과로 문을 여는 곳입니다. "
         f"{label}의 일요일 진료는 {stats['sunday']}곳, 공휴일 진료는 {stats['holiday']}곳이 등록되어 있습니다. "
         "일부 병원은 1·3째주처럼 주차를 나누어 열기 때문에 표에 적힌 주차를 꼭 확인하고, "
         "명절 연휴에는 운영시간이 따로 공지되므로 방문 전에 전화로 확인하세요."),
        (f"{label} 소아과 야간진료는 몇 시까지 하나요?",
         f"{latest_text} 야간 진료 마감은 병원마다 다르고, 진료시간은 접수 기준이라 환자가 몰리면 더 빨리 마감될 수 있습니다. "
         "출발 전에 전화로 접수 가능 시간과 대기 인원을 함께 물어보세요."),
    ]


def compare_table():
    body = "".join(
        f"<tr><th scope='row'>{esc(a)}</th><td>{esc(b)}</td><td>{esc(c)}</td></tr>"
        for a, b, c in COMPARE_ROWS
    )
    return f'''<div class="table-wrap"><table>
<caption class="sr-only">달빛어린이병원과 응급실 비교</caption>
<thead><tr><th scope="col">구분</th><th scope="col">달빛어린이병원</th><th scope="col">응급실(응급의료기관)</th></tr></thead>
<tbody>{body}</tbody></table></div>'''


def steps_html():
    return '<ol class="steps">' + "".join(
        f"<li><strong>{esc(t)}</strong><br>{esc(d)}</li>" for t, d in GUIDE_STEPS
    ) + "</ol>"


# ---------------------------------------------------------------- 페이지 생성
def build_index(payload):
    hs = payload["hospitals"]
    counts = payload["counts"]
    stats = region_stats(hs)

    latest = latest_weekday_close(hs)
    latest_text = (f"전국에서 평일 가장 늦게까지 하는 곳은 {clock_text(latest)}까지 진료합니다."
                   if latest else "지역마다 다릅니다.")
    index_keyword_faq = [
        ("‘야간 소아과’나 ‘소아과 야간진료’로 검색하면 어디를 봐야 하나요?",
         "달빛어린이병원이 그 역할을 합니다. 동네 소아청소년과는 대개 저녁 6~7시에 문을 닫기 때문에, "
         "그 뒤에 아이를 볼 수 있도록 평일 밤과 휴일에 소아 외래를 여는 지정 병원이 따로 있습니다. "
         "위 목록에서 ‘오늘 밤 11시 이후까지’ 필터를 켜면 야간 소아과로 늦게까지 하는 곳만 남습니다."),
        ("일요일 소아과는 어떻게 찾나요?",
         f"위 목록에서 ‘일요일 진료’ 필터를 켜면 일요일에 문을 여는 곳만 남습니다. "
         f"전국 달빛어린이병원 가운데 일요일 진료를 등록한 곳은 {stats['sunday']}곳이고, "
         "일부 병원은 1·3째주처럼 주차를 나누어 엽니다. 표에 적힌 주차까지 확인하세요."),
        ("공휴일 소아과는 명절 연휴에도 문을 여나요?",
         f"공휴일 진료를 등록한 곳은 전국 {stats['holiday']}곳입니다. 다만 명절 당일에는 휴진하거나 운영시간을 줄이는 경우가 많고, "
         "연휴 운영시간은 보통 연휴 직전에 따로 공지됩니다. 방문 전에 전화로 확인하고, 급하면 119 구급상황관리센터나 "
         "보건복지상담센터(129)에서 당일 진료 가능한 기관을 안내받으세요."),
        ("소아과 야간진료는 몇 시까지 하나요?",
         f"{latest_text} 다만 진료시간은 접수 기준이라 환자가 몰리면 마감이 빨라집니다. "
         "출발 전에 전화로 접수 가능 시간과 대기 인원을 함께 물어보세요."),
    ]
    index_faq = FAQ + index_keyword_faq

    sido_counts = {}
    for h in hs:
        sido_counts[h["sido"]] = sido_counts.get(h["sido"], 0) + 1
    order = [s for s in SIDO_ORDER if s in sido_counts] + \
            [s for s in sido_counts if s not in SIDO_ORDER]

    region_cards = "".join(
        f'<a class="region-card" href="./regions/{region_slug(s)}.html">'
        f'{esc(s)}<span>{sido_counts[s]}곳</span></a>'
        for s in order
    )

    data_json = json.dumps(
        {"hospitals": hs, "collected_at": payload["collected_at"]},
        ensure_ascii=False, separators=(",", ":"),
    ).replace("</", "<\\/")

    body = f'''
<section class="hero">
  <div class="wrap">
    <span class="hero-eyebrow">☾ {REF_MONTH} 기준 · 전국 {counts["moonlight"]}곳</span>
    <h1>밤에 아이가 아플 때,<br><em>지금 문을 연</em> 달빛어린이병원 찾기</h1>
    <p class="lead">달빛어린이병원(달빛병원)은 평일 밤과 주말·공휴일에 소아청소년과 외래로 아이를 볼 수 있도록 지정된 병·의원입니다.
    응급실보다 가깝고 부담이 적습니다. 부모들이 ‘야간 소아과’ ‘소아과 야간진료’ ‘주말 소아과’ ‘일요일 소아과’ ‘공휴일 소아과’로
    검색해 찾는 곳도 같은 병원입니다. 지역을 고르고 오늘 진료시간을 확인하세요.</p>
    <div class="hero-stats">
      <div class="stat"><b>{counts["moonlight"]}</b><span>달빛어린이병원</span></div>
      <div class="stat"><b>{stats["late"]}</b><span>평일 밤 11시 이후 진료</span></div>
      <div class="stat"><b>{stats["sunday"]}</b><span>일요일 진료</span></div>
      <div class="stat"><b>{counts["sido"]}</b><span>시·도</span></div>
    </div>
    <p class="hero-note">여기에 취약지 소아 야간·휴일 진료기관 {counts["vulnerable"]}곳을 더해 {counts["total"]}곳을 함께 안내합니다.</p>
  </div>
</section>

<section class="search-panel" id="search">
  <div class="wrap">
    <form class="search-card" role="search" onsubmit="return false">
      <div class="search-grid">
        <div class="field">
          <label for="f-sido">시·도</label>
          <select id="f-sido"><option value="">전국</option></select>
        </div>
        <div class="field">
          <label for="f-sigungu">시·군·구</label>
          <select id="f-sigungu"><option value="">시·군·구 전체</option></select>
        </div>
        <div class="field search-full">
          <label for="f-q">병원 이름·주소 검색</label>
          <input id="f-q" type="search" placeholder="예: 안산, 분당, 아동병원" autocomplete="off">
        </div>
      </div>
      <div class="chips" role="group" aria-label="빠른 필터">
        <button type="button" class="chip" data-filter="open" aria-pressed="false"><span class="dot"></span>지금 진료 중</button>
        <button type="button" class="chip" data-filter="late" aria-pressed="false">오늘 밤 11시 이후까지</button>
        <button type="button" class="chip" data-filter="weekend" aria-pressed="false">주말 진료</button>
        <button type="button" class="chip" data-filter="sunday" aria-pressed="false">일요일 진료</button>
        <button type="button" class="chip" data-filter="only" aria-pressed="false">달빛어린이병원만</button>
        <button type="button" class="chip" id="f-reset">필터 초기화</button>
      </div>
      <p class="search-hint">진료 상태는 한국 시간 기준으로 계산되며, 병원 사정에 따라 실제와 다를 수 있습니다.</p>
    </form>
  </div>
</section>

<div class="wrap">
  {map_panel(hs, "전국")}
</div>

<div class="wrap">
  <div class="ad-slot tall">광고</div>
</div>

<section class="results wrap" id="list">
  <div class="results-head">
    <h2 id="result-title">전체 달빛어린이병원</h2>
    <p class="results-count" id="result-count">총 <b>{counts["total"]}</b>곳</p>
  </div>
  <div class="card-grid" id="hospital-list"></div>
</section>

<section class="region-links wrap" id="regions">
  <h2>지역별로 찾기</h2>
  <p class="sub">시·도를 고르면 그 지역 병원만 모아 정리한 페이지로 이동합니다. 시·군·구별 페이지도 있습니다.</p>
  <div class="region-grid">{region_cards}</div>
</section>

<section class="guide wrap" id="guide">
  <h2>달빛어린이병원, 이렇게 이용하세요</h2>
  <p>아이가 갑자기 아픈 밤, 응급실까지 갈 정도인지 망설여질 때가 많습니다. 달빛어린이병원의 용도와 이용 순서를 알아두면 그런 밤에 훨씬 빨리 움직일 수 있습니다.</p>
  <p>이는 ‘달빛병원’으로 줄여 부르는 곳과 같은 제도입니다. 이름만 짧을 뿐, 목록에 있는 곳은 모두 같은 달빛어린이병원 지정 기관입니다.</p>

  <h3>야간 소아과·주말 소아과·공휴일 소아과, 이렇게 다릅니다</h3>
  <p><strong>평일 야간 소아과</strong>는 저녁 6~7시에 동네 소아청소년과가 문을 닫은 뒤에 아이를 볼 수 있는 곳을 말합니다.
  이 사이트에 정리한 {counts['total']}곳 가운데 {stats['late']}곳은 평일 밤 11시가 넘어서까지 진료하고, 일부는 자정을 넘겨 접수합니다.
  <strong>주말 소아과</strong>는 토요일 오후와 일요일에 해당합니다. 토요일 오전은 일반 소아과도 정상 진료를 하는 곳이 많아,
  실제로 병원을 찾게 되는 때는 토요일 늦은 오후부터입니다. <strong>일요일 소아과</strong>로 문을 여는 곳은 {stats['sunday']}곳,
  <strong>공휴일 소아과</strong> 진료를 등록한 곳은 {stats['holiday']}곳입니다. 공휴일과 명절 연휴는 운영시간이 평소와 달라지므로
  방문 전에 전화로 확인하는 것이 안전합니다.</p>
  {steps_html()}

  <h3>응급실과 무엇이 다른가요</h3>
  {compare_table()}

  <div class="notice"><b>이럴 때는 응급실로 가세요.</b> 숨쉬기 힘들어하거나 숨이 가쁠 때, 경련을 할 때, 의식이 흐릴 때, 물도 못 넘길 만큼 토할 때, 생후 3개월 미만 아기가 38℃ 이상 열이 날 때는 달빛어린이병원이 아니라 119에 신고하거나 가까운 응급실로 가야 합니다.</div>

  <h3>방문 전 전화 확인, 이렇게 물어보세요</h3>
  <p>“지금 접수 가능한가요, 마감은 몇 시인가요?” “오늘 야간 진료 선생님이 소아청소년과 전문의인가요?” 두 가지만 물어도 헛걸음을 크게 줄일 수 있습니다. 명절 연휴에는 운영시간이 평소와 달라지므로 연휴 전 공지도 함께 확인하세요.</p>

  <h3>자주 묻는 질문</h3>
  {faq_html(index_faq)}
</section>
'''

    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebSite",
                "name": SITE_NAME,
                "alternateName": ["달빛병원 안내", "야간 소아과·주말 소아과 안내", "공휴일 소아과 찾기"],
                "url": SITE_URL,
                "description": ("전국 달빛어린이병원(달빛병원) 진료시간 안내 — 야간 소아과, "
                                "일요일·주말 소아과, 공휴일 소아과 검색"),
                "keywords": "야간 소아과,소아과 야간진료,소아 야간진료,주말 소아과,일요일 소아과,공휴일 소아과,달빛어린이병원,달빛병원",
                "inLanguage": "ko",
            },
            {
                "@type": "ItemList",
                "name": "전국 달빛어린이병원 목록 — 야간·주말·공휴일 소아과",
                "numberOfItems": counts["total"],
                "itemListElement": [
                    {"@type": "ListItem", "position": i + 1,
                     "name": h["name"], "url": f'{SITE_URL}/regions/{region_slug(h["sido"], h["sigungu"])}.html'}
                    for i, h in enumerate(hs[:30])
                ],
            },
            faq_jsonld(index_faq),
        ],
    }

    html = layout(
        f"{SITE_NAME} — 야간·주말·공휴일 소아과 진료시간 · 전국 달빛어린이병원(달빛병원)",
        f"{REF_MONTH} 기준 전국 {counts['moonlight']}곳 달빛어린이병원(달빛병원)의 주소·전화·진료시간을 한눈에. "
        f"야간 소아과·일요일·주말·공휴일 소아과로 검색하는 부모를 위해 지금 진료 중인 곳과 "
        f"밤 11시 이후까지 여는 병원을 지역별로 정리했습니다.",
        "index.html", body, jsonld, rel_root=".",
        keywords="전국 야간 소아과,지금 진료 중인 소아과," + BASE_KEYWORDS,
        with_map=True,
    )
    # 필터용 전체 데이터 (file:// 로 열어도 동작하도록 페이지에 심는다)
    html = html.replace("</body>", f'<script id="hospital-data" type="application/json">{data_json}</script>\n</body>')
    with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)
    return counts["total"]


# ---------------------------------------------------------------- 고정 안내 페이지
CONTACT_EMAIL = "itdy2025@naver.com"
POLICY_DATE = "2026-11-28"
STATIC_PAGES = ("about.html", "privacy.html", "contact.html")
COLLECTED_AT = ""


def static_page(slug, title, description, h1, intro, body, meta="", jsonld=None):
    meta_html = f'<p class="meta">{esc(meta)}</p>' if meta else ""
    page_body = f'''
<div class="wrap">
  <nav class="breadcrumb" aria-label="위치"><a href="./index.html">홈</a><span>›</span>{esc(h1)}</nav>
  <header class="page-head">
    <h1>{esc(h1)}</h1>
    <p>{esc(intro)}</p>
    {meta_html}
  </header>
  <article class="prose">
{body}
  </article>
</div>
'''
    html = layout(title, description, slug, page_body, jsonld, rel_root=".")
    with open(os.path.join(ROOT, slug), "w", encoding="utf-8") as f:
        f.write(html)


def build_about(payload):
    c = payload["counts"]
    collected = COLLECTED_AT or REF_MONTH
    body = f'''<p class="prose-lead">달빛안내는 밤이나 휴일에 아이가 갑자기 아플 때, 지금 문을 여는 달빛어린이병원을 빠르게 찾을 수 있도록 만든 안내 사이트입니다.
    응급실까지 갈 정도인지 망설여지는 밤에, 가까운 소아청소년과 외래가 어디까지 열려 있는지 확인하는 것이 이 사이트의 목적입니다.
    정식 명칭은 ‘달빛어린이병원’이고, ‘달빛병원’은 이를 짧게 줄여 부르는 말입니다.</p>

<h2>무엇을 정리했나요</h2>
<p>전국 달빛어린이병원 <strong>{c["moonlight"]}곳</strong>과 취약지 소아 야간·휴일 진료기관 <strong>{c["vulnerable"]}곳</strong>, 모두 <strong>{c["total"]}곳</strong>의
병원명·주소·전화번호·평일/토요일/일요일/공휴일 진료시간을 정리했습니다. 전국을 시·도 {c["sido"]}개, 시·군·구 {c["sigungu"]}개 단위로 나누어
지역 페이지에서 가까운 병원만 골라 볼 수 있게 했습니다. 일요일 진료처럼 주차를 나누어 여는 병원은 몇째 주에 여는지도 함께 표시합니다.</p>
<p>진료 예약을 대신해 드리거나 증상에 대한 의학적 판단을 해 드리는 곳은 아닙니다. 병원 선택과 방문 판단은 보호자와 의료진의 몫입니다.</p>

<h2>자료 출처</h2>
<p>병원 목록과 진료시간은 <strong>응급의료포털 E-Gen</strong>(중앙응급의료센터 운영, <a href="https://www.e-gen.or.kr/moonlight/main.do" target="_blank" rel="noopener">e-gen.or.kr</a>)이
공개하는 달빛어린이병원 목록과 기관별 상세 화면에서 확인한 사실 정보입니다.</p>
<ul>
  <li><strong>병원 목록·지정 구분</strong> — E-Gen 달빛어린이병원 목록 (달빛어린이병원 / 취약지 소아 야간·휴일 진료기관)</li>
  <li><strong>주소·전화번호·요일별 진료시간·좌표</strong> — E-Gen 기관별 상세 정보 화면</li>
  <li><strong>보조 확인</strong> — 국립중앙의료원 달빛어린이병원 안내(<a href="https://www.nmc.or.kr/nmc/babyList" target="_blank" rel="noopener">nmc.or.kr</a>)</li>
</ul>
<p>원본 화면의 문구나 디자인을 그대로 옮기지 않고, 공개된 사실 정보만 표로 정리했습니다. 지어낸 병원이나 추정으로 채운 진료시간은 없습니다.
원본에 값이 없는 칸은 비워 두고 “미등록”, “휴진”으로 표시합니다.</p>

<h2>갱신 주기</h2>
<p>원본 자료를 <strong>주 1회</strong> 다시 확인하는 것을 원칙으로 하고, 확인한 날짜를 모든 페이지에 기준일로 표시합니다.
현재 기준은 <strong>{REF_MONTH}</strong>({esc(collected)})입니다. 병원 지정이 해제되거나 진료시간이 바뀌면 다음 갱신에 반영됩니다.
원본 반영이 늦는 경우가 있어, 화면의 시간과 실제 운영이 다를 수 있습니다.</p>
<div class="notice"><b>방문 전 전화 확인은 꼭 필요합니다.</b> 진료시간은 접수 기준이라 환자가 몰리면 마감이 빨라집니다.
임시 휴진과 명절 연휴 운영시간은 원본에도 늦게 반영되므로, 출발 전에 병원으로 전화해 접수 가능 시간을 확인하세요.</div>

<h2>이 사이트가 하지 않는 일</h2>
<ul>
  <li>진료·처방·응급 여부 판단 같은 의료 행위와 상담은 하지 않습니다. 아이 상태가 급하면 119에 신고하거나 가까운 응급실로 가세요.</li>
  <li>병원 예약이나 접수를 대신하지 않습니다. 모든 병원은 현장 접수 또는 병원 자체 전화 접수로 운영됩니다.</li>
  <li>광고비를 받고 특정 병원을 추천하거나 목록 순서를 바꾸지 않습니다. 화면의 광고는 구글 애드센스가 자동으로 게재하는 것이며,
      광고주와 병원 목록은 무관합니다.</li>
</ul>

<h2>운영</h2>
<p>달빛안내는 개인이 운영하는 정보 안내 사이트입니다. 서버·도메인 같은 유지 비용은 화면에 게재되는 구글 애드센스 광고 수익으로 충당합니다.</p>
<p>잘못된 정보 제보나 운영 문의는 <a href="./contact.html">문의 페이지</a> 또는 <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>으로 보내주세요.
수집한 정보는 <a href="./privacy.html">개인정보처리방침</a>에 적힌 대로만 사용합니다.</p>

<h2>바로가기</h2>
<ul>
  <li><a href="./index.html">전국 달빛어린이병원 목록과 진료시간 검색</a></li>
  <li><a href="./index.html#guide">달빛어린이병원 이용 순서와 응급실과의 차이</a></li>
  <li><a href="./index.html#regions">시·도·시·군·구별 병원 페이지</a></li>
  <li><a href="./contact.html">잘못된 병원 정보 제보</a></li>
  <li><a href="./privacy.html">개인정보처리방침</a></li>
</ul>'''
    jsonld = {
        "@context": "https://schema.org",
        "@type": "AboutPage",
        "name": f"{SITE_NAME} 소개",
        "url": f"{SITE_URL}/about.html",
        "inLanguage": "ko",
        "description": "달빛안내의 운영 목적과 자료 출처(응급의료포털 E-Gen), 갱신 주기 안내",
    }
    static_page(
        "about.html",
        f"{SITE_NAME} 소개 — 달빛병원(달빛어린이병원) 자료 출처와 운영 안내",
        "달빛안내가 어떤 사이트인지, 병원 정보를 어디서 가져왔는지(응급의료포털 E-Gen), 얼마나 자주 갱신하는지 안내합니다. 달빛병원(달빛어린이병원) 진료시간 안내 사이트입니다.",
        f"{SITE_NAME} 소개",
        "밤과 휴일에 아이를 볼 수 있는 병원을 찾는 일을 돕는 안내 사이트입니다. 자료 출처와 운영 방식을 투명하게 적어 둡니다.",
        body,
        f"기준 {REF_MONTH} · 자료: 응급의료포털 E-Gen(중앙응급의료센터)",
        jsonld,
    )


def build_privacy():
    body = f'''<p class="prose-lead">달빛안내(이하 “사이트”)는 이용자의 개인정보를 소중히 여기며 아래와 같이 처리 방침을 안내합니다.
    이 방침은 사이트의 모든 페이지에 적용됩니다.</p>

<h2>1. 수집하는 개인정보</h2>
<p>사이트는 회원가입과 로그인 절차가 없으며, 이름·전화번호·주민등록번호·주소 같은 개인정보를 직접 수집하지 않습니다.
병원을 찾기 위해 고르는 지역과 입력하는 검색어는 이용자의 브라우저 안에서만 처리되고 서버로 전송되지 않습니다.</p>
<p>다만 이메일로 문의하거나 정보 수정을 요청하실 때는 답변을 위해 <strong>보내는 사람의 이메일 주소와 메일 내용</strong>을 받게 됩니다.
이 정보는 문의 처리 목적으로만 사용하고, 처리가 끝난 뒤 3개월 안에 파기합니다.</p>

<h2>2. 자동으로 기록되는 정보</h2>
<p>사이트는 정적 호스팅 서비스를 이용합니다. 서비스를 제공하는 과정에서 접속 기록(IP 주소, 접속 시각, 브라우저·기기 정보, 방문한 페이지)이
호스팅 사업자와 웹 서버에 자동으로 남을 수 있습니다. 이 기록은 보안과 장애 대응 목적으로만 쓰이며, 개인을 식별하려는 목적으로 사용하지 않습니다.</p>

<h2>3. 쿠키와 제3자 광고</h2>
<p>사이트는 <strong>Google AdSense</strong>를 통해 광고를 게재합니다. Google을 비롯한 제3자 광고 사업자는 쿠키(예: DoubleClick 쿠키)를 사용해
이용자가 이 사이트나 다른 사이트를 방문한 기록을 바탕으로 광고를 게재할 수 있습니다.</p>
<ul>
  <li>Google은 광고 게재에 쿠키를 사용하며, 이를 통해 이용자에게 맞춤 광고를 표시할 수 있습니다.</li>
  <li>이용자는 <a href="https://www.google.com/settings/ads" target="_blank" rel="noopener">Google 광고 설정</a>에서 맞춤 광고를 끌 수 있습니다.</li>
  <li>제3자 광고 사업자의 쿠키 사용을 한 번에 거부하려면 <a href="https://www.youronlinechoices.com/kr/" target="_blank" rel="noopener">youronlinechoices.com</a> 또는
      <a href="https://www.aboutads.info/choices/" target="_blank" rel="noopener">aboutads.info/choices</a>를 이용하세요.</li>
  <li>브라우저 설정에서 쿠키 저장을 거부하거나 저장된 쿠키를 삭제할 수 있습니다. 다만 이 경우 일부 화면이 정상적으로 보이지 않을 수 있습니다.</li>
</ul>
<p>Google의 광고와 쿠키 사용에 대한 자세한 내용은 <a href="https://policies.google.com/technologies/ads?hl=ko" target="_blank" rel="noopener">Google 광고 정책</a>에서 확인할 수 있습니다.
사이트는 아동을 대상으로 한 맞춤 광고를 요청하지 않으며, 게재되는 광고의 내용과 선택은 Google의 정책에 따릅니다.
광고 상품의 거래는 이용자와 광고주 사이에서 이루어지고, 사이트는 그 거래의 당사자가 아닙니다.</p>

<h2>4. 개인정보의 제3자 제공</h2>
<p>사이트는 이용자의 개인정보를 제3자에게 제공하지 않습니다. 법령에 따라 수사기관이 요구하는 경우만 예외로 합니다.</p>

<h2>5. 이용자의 권리</h2>
<p>문의 과정에서 보낸 이메일의 열람·정정·삭제를 요청할 수 있습니다. 아래 문의처로 알려주시면 확인 후 지체 없이 처리합니다.</p>

<h2>6. 아동의 개인정보</h2>
<p>사이트는 만 14세 미만 아동의 개인정보를 수집하지 않습니다. 아동이 문의한 사실을 알게 되면 해당 내용을 확인 후 파기합니다.</p>

<h2>7. 방침의 변경</h2>
<p>이 방침이 바뀌면 이 페이지에 바뀐 내용과 시행일을 함께 표시합니다. 중요한 변경이 있을 때는 첫 화면에 안내를 더할 수 있습니다.</p>

<h2>8. 문의처</h2>
<ul>
  <li>운영: 달빛안내</li>
  <li>이메일: <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></li>
  <li>정보 수정 요청: <a href="./contact.html">문의 페이지</a></li>
</ul>'''
    jsonld = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": f"{SITE_NAME} 개인정보처리방침",
        "url": f"{SITE_URL}/privacy.html",
        "inLanguage": "ko",
        "description": "달빛안내의 개인정보 처리 방침 — 수집 항목, 쿠키와 Google AdSense 광고, 문의처 안내",
    }
    static_page(
        "privacy.html",
        f"{SITE_NAME} 개인정보처리방침 — 쿠키·광고 고지",
        "달빛안내가 수집하는 정보와 수집하지 않는 정보, 쿠키와 Google AdSense 제3자 광고 쿠키 사용, 문의처를 안내합니다.",
        "개인정보처리방침",
        "사이트가 어떤 정보를 받고 어떤 정보를 받지 않는지, 쿠키와 광고는 어떻게 동작하는지 적어 두었습니다.",
        body,
        f"시행일 {POLICY_DATE}",
        jsonld,
    )


CONTACT_FORM_SCRIPT_TMPL = '''
<script>
(function () {
  var form = document.getElementById("report-form");
  if (!form) return;
  function val(id) {
    var el = document.getElementById(id);
    return el && el.value ? el.value.trim() : "";
  }
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var subject = "[달빛안내] 병원 정보 제보 - " + (val("rf-name") || "병원명 미입력");
    var lines = [
      "병원명: " + val("rf-name"),
      "지역: " + val("rf-area"),
      "잘못된 정보: " + val("rf-wrong"),
      "올바른 정보·출처: " + val("rf-right"),
      "회신 이메일: " + val("rf-mail")
    ];
    location.href = "mailto:__CONTACT_EMAIL__?subject=" + encodeURIComponent(subject) +
      "&body=" + encodeURIComponent(lines.join(String.fromCharCode(10)));
  });
})();
</script>
'''


def contact_form_script():
    """제보 양식 스크립트 — 문의 메일 주소는 CONTACT_EMAIL 한 곳에서만 바꾼다."""
    return CONTACT_FORM_SCRIPT_TMPL.replace("__CONTACT_EMAIL__", CONTACT_EMAIL)


def build_contact():
    body = f'''<p class="prose-lead">병원 정보가 실제와 다르거나 사이트 운영에 대해 궁금한 점이 있으면 아래 방법으로 알려주세요.
    메일은 확인하는 대로 답변드리며, 보통 2~3일 안에 회신합니다.</p>

<h2>병원 정보가 틀렸을 때</h2>
<p>진료시간·전화번호·주소·운영 요일이 실제와 다르면 알려주세요. 확인한 뒤 다음 갱신에 반영합니다.
아래 내용을 함께 적어 주시면 훨씬 빠르게 확인할 수 있습니다.</p>
<ul>
  <li>병원 이름과 지역(시·도, 시·군·구)</li>
  <li>어떤 항목이 잘못되었는지 (예: 토요일 진료시간, 전화번호, 이전한 주소)</li>
  <li>확인하신 날짜와 올바른 정보 — 가능하면 응급의료포털 E-Gen 화면이나 병원 공지 링크</li>
</ul>
<p>병원 관계자분이 수정을 요청하실 때는 기관명과 연락 가능한 번호를 함께 적어 주세요. 본인 확인 뒤 반영합니다.</p>

<h2>제보 양식</h2>
<p>아래 칸을 채우고 <strong>메일로 제보하기</strong>를 누르면 사용하시는 메일 앱에 내용이 채워집니다.
보내기 전에 내용을 확인할 수 있고, 실제 발송은 직접 하시게 됩니다. 입력한 내용은 이 브라우저 밖으로 나가지 않습니다.</p>
<form class="report-form" id="report-form">
  <div class="field-row cols-2">
    <div class="field">
      <label for="rf-name">병원 이름</label>
      <input id="rf-name" type="text" placeholder="예: 안산OO소아청소년과" autocomplete="off">
    </div>
    <div class="field">
      <label for="rf-area">지역</label>
      <input id="rf-area" type="text" placeholder="예: 경기 안산시 단원구" autocomplete="off">
    </div>
  </div>
  <div class="field">
    <label for="rf-wrong">잘못된 정보</label>
    <textarea id="rf-wrong" placeholder="예: 토요일 진료시간이 13:00까지로 나오는데 실제로는 12:00에 접수 마감입니다"></textarea>
  </div>
  <div class="field">
    <label for="rf-right">올바른 정보·확인 출처</label>
    <textarea id="rf-right" placeholder="확인하신 내용과 출처(예: E-Gen 상세 화면, 병원 게시 공지)"></textarea>
  </div>
  <div class="field">
    <label for="rf-mail">회신 받을 이메일 (선택)</label>
    <input id="rf-mail" type="text" placeholder="답변을 받으실 주소" autocomplete="off">
  </div>
  <p class="form-note">보내실 곳: <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></p>
  <div class="form-actions">
    <button type="submit" class="btn primary">메일로 제보하기</button>
    <a class="btn" href="mailto:{CONTACT_EMAIL}?subject=%5B%EB%8B%AC%EB%B9%9B%EC%95%88%EB%82%B4%5D%20%EB%AC%B8%EC%9D%98">메일 앱 바로 열기</a>
  </div>
</form>

{contact_form_script()}

<h2>제보한 내용은 이렇게 처리합니다</h2>
<ol class="steps">
  <li><strong>접수</strong><br>메일로 받은 내용을 확인하고, 병원 이름과 지역으로 해당 페이지를 찾습니다.</li>
  <li><strong>원본 확인</strong><br>응급의료포털 E-Gen의 최신 목록과 기관 상세 정보를 다시 조회합니다.</li>
  <li><strong>반영</strong><br>원본에 바뀐 값이 있으면 다음 갱신에 맞춰 페이지를 고치고, 기준일을 새로 표시합니다.</li>
  <li><strong>회신</strong><br>반영했는지, 원본에 아직 반영되지 않았는지 알려드립니다. 원본 갱신이 늦으면 그 사실을 함께 적어 둡니다.</li>
</ol>
<p>사이트는 E-Gen 공개 자료를 그대로 정리하는 곳이라, 원본에 없는 정보를 임의로 넣지는 않습니다.
병원이 직접 알려주신 내용은 원본과 다를 수 있다는 점을 페이지에 함께 표시할 수 있습니다.</p>

<h2>운영·광고 문의</h2>
<p>사이트 운영, 자료 사용, 광고 게재에 관한 문의도 같은 메일로 받습니다.
다만 진료 예약·접수 대행, 증상 상담, 특정 병원 추천은 하지 않습니다.</p>

<h2>응급 상황은 메일로 문의하지 마세요</h2>
<div class="notice"><b>아이가 지금 위험한 상태라면 메일을 기다리지 마세요.</b>
숨쉬기 힘들어하거나 경련을 할 때, 의식이 흐릴 때, 생후 3개월 미만 아기가 38℃ 이상 열이 날 때는
<strong>119</strong>에 신고하거나 가까운 응급실로 바로 가야 합니다. 야간·휴일 진료 가능 기관은 119 구급상황관리센터와
보건복지상담센터(129)에서도 안내받을 수 있습니다.</div>

<h2>문의처</h2>
<ul>
  <li>이메일: <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></li>
  <li>운영: 달빛안내 (개인 운영)</li>
  <li>개인정보 처리에 관한 문의: <a href="./privacy.html">개인정보처리방침</a> 참고</li>
</ul>'''
    jsonld = {
        "@context": "https://schema.org",
        "@type": "ContactPage",
        "name": f"{SITE_NAME} 문의",
        "url": f"{SITE_URL}/contact.html",
        "inLanguage": "ko",
        "description": "잘못된 병원 정보 제보와 사이트 운영 문의 안내",
    }
    static_page(
        "contact.html",
        f"{SITE_NAME} 문의 — 병원 정보 제보·운영 문의",
        "달빛안내에 잘못된 병원 정보를 제보하거나 운영·광고 문의를 보내는 방법을 안내합니다. 제보 처리 절차와 응급 상황 안내도 함께 적었습니다.",
        "문의·정보 수정 요청",
        "잘못된 병원 정보 제보와 사이트 운영 문의를 받습니다. 응급 상황은 119에 신고하세요.",
        body,
        f"문의처 {CONTACT_EMAIL} · 보통 2~3일 안에 답변",
        jsonld,
    )


ADS_TXT = '''# ============================================================
#  ads.txt — 달빛안내 (Google AdSense)
# ------------------------------------------------------------
#  애드센스에서 퍼블리셔 ID(pub- 로 시작하는 16자리)를 발급받은 뒤
#  아래 google.com 줄의 주석(#)을 지우고, pub-0000000000000000 자리에
#  본인 ID를 넣어 저장하면 됩니다. 그 한 줄만 채우면 됩니다.
#
#  예)  google.com, pub-1234567890123456, DIRECT, f08c47fec0942fa0
#
#  지금은 발급 전이라 실제 줄이 주석 처리되어 있습니다.
#  발급 뒤에는 반드시 주석을 풀어 주세요. 애드센스의 [사이트] 화면에서도
#  같은 값을 확인할 수 있습니다.
# ============================================================

# google.com, pub-0000000000000000, DIRECT, f08c47fec0942fa0
'''


def build_ads_txt():
    with open(os.path.join(ROOT, "ads.txt"), "w", encoding="utf-8") as f:
        f.write(ADS_TXT)


def build_static_pages(payload):
    build_about(payload)
    build_privacy()
    build_contact()
    build_ads_txt()
    return list(STATIC_PAGES)


def region_page(hs, sido, sigungu=None, city=None, siblings=None, child_regions=None):

    """sigungu=None·city=None 이면 시·도 페이지, city만 있으면 시(예: 안산시) 페이지"""
    stats = region_stats(hs)
    area = sigungu or city
    slug = region_slug(sido, area)
    label = f"{sido} {area}".strip() if area else sido
    h1 = f"{label} 야간·주말 소아과 진료시간 · 달빛어린이병원 {stats['n']}곳"
    title = f"{label} 야간·주말 소아과 진료시간 — 달빛어린이병원 {stats['n']}곳 ({REF_MONTH})"
    desc = (f"{label} 야간 소아과·일요일·주말·공휴일 소아과 진료시간. "
            f"달빛어린이병원(달빛병원) {stats['n']}곳의 주소·전화번호와 평일·토요일·일요일·공휴일 진료시간을 한눈에. "
            f"평일 밤 11시 이후 {stats['late']}곳, 일요일 진료 {stats['sunday']}곳.")
    region_faq_items = region_faq(stats, label, latest_weekday_close(hs))
    intro = (f"{label}에서 밤이나 휴일에 아이를 볼 수 있는 달빛어린이병원은 {stats['n']}곳입니다. "
             f"{label} 야간 소아과나 일요일·주말 소아과, 공휴일 소아과를 찾을 때 이 목록을 그대로 보시면 됩니다. "
             f"이 가운데 평일 밤 11시 이후까지 진료하는 곳은 {stats['late']}곳, 일요일에도 문을 여는 곳은 "
             f"{stats['sunday']}곳, 공휴일 진료가 등록된 곳은 {stats['holiday']}곳입니다.")
    if stats["vulnerable"]:
        intro += (f" 병원명에 별표(*)가 붙은 취약지 소아 야간·휴일 진료기관 {stats['vulnerable']}곳은 "
                  "운영 요일이 적은 대신 가까운 지역에서 야간 진료를 이어가는 곳입니다.")

    cards = "\n".join(render_card(h) for h in hs)

    # 주변 지역 (같은 시·도 내 다른 시·군·구, 또는 시·도 목록)
    nearby = ""
    if siblings:
        links = "".join(
            f'<a class="region-card" href="./{sl}.html">{esc(d)}<span>{n}곳</span></a>'
            for d, sl, n in siblings[:12]
        )
        nearby = f'''<section class="region-links" style="padding-top:8px">
  <h2>{esc(sido)}의 다른 지역</h2>
  <p class="sub">같은 시·도 안에서 가까운 시·군·구 병원도 함께 살펴보세요.</p>
  <div class="region-grid">{links}</div>
</section>'''
    elif child_regions:
        links = "".join(
            f'<a class="region-card" href="./{sl}.html">{esc(d)}<span>{n}곳</span></a>'
            for d, sl, n in child_regions
        )
        nearby = f'''<section class="region-links" style="padding-top:8px">
  <h2>{esc(sido)} 시·군·구별 바로가기</h2>
  <p class="sub">우리 동네 페이지에서 가까운 병원만 골라 볼 수 있습니다.</p>
  <div class="region-grid">{links}</div>
</section>'''

    crumb_parent = '<a href="../index.html">홈</a><span>›</span>'
    if sigungu:
        crumb = (crumb_parent +
                 f'<a href="./{region_slug(sido)}.html">{esc(sido)}</a><span>›</span>' +
                 (f'<a href="./{region_slug(sido, city)}.html">{esc(city)}</a><span>›</span>' if city and city != sigungu else "") +
                 esc(sigungu))
    elif city:
        crumb = (crumb_parent +
                 f'<a href="./{region_slug(sido)}.html">{esc(sido)}</a><span>›</span>{esc(city)}')
    else:
        crumb = crumb_parent + esc(sido)

    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "CollectionPage", "name": title,
             "alternateName": [f"{label} 달빛병원", f"{label} 야간 소아과",
                               f"{label} 주말 소아과", f"{label} 공휴일 소아과"],
             "url": f"{SITE_URL}/regions/{slug}.html",
             "inLanguage": "ko", "description": desc,
             "keywords": region_keywords(label, area),
             "areaServed": {"@type": "AdministrativeArea", "name": label}},
            {"@type": "ItemList", "name": f"{label} 달빛어린이병원",
             "numberOfItems": len(hs),
             "itemListElement": [
                 {"@type": "ListItem", "position": i + 1, "item": {
                     "@type": "MedicalClinic", "name": h["name"],
                     "telephone": h.get("tel", ""),
                     "address": {"@type": "PostalAddress", "streetAddress": h["addr"],
                                 "addressCountry": "KR"},
                     **({"geo": {"@type": "GeoCoordinates", "latitude": h["lat"],
                                 "longitude": h["lng"]}} if h.get("lat") else {}),
                     "medicalSpecialty": "Pediatric",
                 }}
                 for i, h in enumerate(hs)
             ]},
            faq_jsonld(region_faq_items + FAQ),
        ],
    }

    data_json = json.dumps({"hospitals": hs}, ensure_ascii=False, separators=(",", ":")) \
        .replace("</", "<\\/")

    body = f'''
<div class="wrap">
  <nav class="breadcrumb" aria-label="위치">{crumb}</nav>
  <header class="page-head">
    <h1>{esc(h1)}</h1>
    <p>{esc(intro)}</p>
    <p class="meta">기준 {REF_MONTH} · 자료: 응급의료포털 E-Gen · 방문 전 전화 확인 필수</p>
  </header>

  {region_filter_bar(label)}

  {map_panel(hs, label)}

  <div class="ad-slot tall">광고</div>

  <div class="results-head">
    <h2>{esc(label)} 병원 목록</h2>
    <p class="results-count" id="region-count">총 <b>{len(hs)}</b>곳</p>
  </div>
  <div class="card-grid" id="hospital-grid">{cards}</div>
  <div class="empty" id="region-empty" hidden>
    <h3>조건에 맞는 병원이 없습니다</h3>
    <p>검색어를 지우거나 필터를 해제해 보세요. 가까운 다른 지역 페이지도 함께 확인해 보세요.</p>
  </div>

  <div class="ad-slot">광고</div>

  <section class="guide">
    <h2>{esc(label)}에서 아이가 밤에 아플 때</h2>
    <p>{esc(label)}에는 달빛어린이병원이 {stats['n']}곳 있습니다. 밤 9시를 넘겨 아이가 열이 오르거나 배가 아파할 때,
    이 중 오늘 문을 여는 곳을 먼저 확인하세요. 위 목록의 진료시간 표에서 평일·토요일·일요일·공휴일 칸을 각각 확인하면
    오늘 갈 수 있는지 바로 알 수 있습니다.</p>
    <p>{esc(label)} 달빛병원으로 검색하셨다면 같은 목록입니다. ‘달빛병원’은 달빛어린이병원을 짧게 줄여 부르는 말로,
    가까운 곳을 급히 찾을 때 흔히 쓰이는 이름입니다. 아래 목록과 위 진료시간 표를 그대로 보시면 됩니다.</p>

    <h3>{esc(label)} 야간 소아과·주말·공휴일 소아과 찾는 법</h3>
    <p>동네 소아청소년과는 보통 저녁 6~7시에 문을 닫습니다. 그 뒤에 아이가 열이 오르면 부모들은 ‘{esc(label)} 야간 소아과’나
    ‘{esc(area or label)} 소아과 야간진료’로 검색하게 되는데, 그때 볼 수 있는 곳이 위 목록의 달빛어린이병원입니다.
    표의 평일 칸에 적힌 시간이 오늘 밤 몇 시까지 접수하는지를 보여주며, 이 가운데 {stats['late']}곳은 밤 11시가 넘어서까지 진료합니다.</p>
    <p>토요일 오전은 동네 소아과도 정상 진료를 하는 곳이 많아 ‘주말 소아과’ 검색은 토요일 오후 늦은 시간이나 일요일·공휴일에 더 요긴합니다.
    {esc(label)}에서 토요일 진료를 등록한 곳은 {stats['saturday']}곳, 일요일 소아과로 문을 여는 곳은 {stats['sunday']}곳,
    공휴일 진료를 등록한 곳은 {stats['holiday']}곳입니다. 일요일과 공휴일에는 문을 여는 곳이 크게 줄어드니
    몇째 주 일요일에 여는지와 명절 연휴 운영 공지를 표에서 함께 확인하세요.</p>

    <h3>이용 순서</h3>
    {steps_html()}

    <h3>응급실과 진료비·대기시간 차이</h3>
    {compare_table()}

    <div class="notice"><b>이럴 때는 응급실로 가세요.</b> 호흡곤란, 경련, 의식저하, 심한 탈수, 생후 3개월 미만 아기의 38℃ 이상 발열은
    응급실 진료가 필요합니다. 119에 신고하면 가까운 응급의료기관을 안내받을 수 있습니다.</div>

    <h3>방문 전 전화 확인 팁</h3>
    <ul>
      <li><strong>접수 마감 시간</strong>을 먼저 물으세요. 진료시간은 접수 기준이라 마감이 더 이릅니다.</li>
      <li><strong>대기 인원</strong>을 물으면 출발 시각을 정하기 쉽습니다.</li>
      <li><strong>오늘 야간 진료 여부</strong>(임시 휴진·대체 근무)를 확인하세요.</li>
      <li>명절 연휴에는 <strong>연휴 운영시간 공지</strong>가 따로 나옵니다.</li>
    </ul>
  </section>

  {nearby}

  <section class="guide">
    <h2>{esc(label)} 야간 소아과·주말 소아과 자주 묻는 질문</h2>
    {faq_html(region_faq_items + FAQ)}
  </section>

  <div class="pager">
    <a class="btn" href="../index.html">← 전국 목록으로</a>
    <a class="btn" href="./{region_slug(sido)}.html">{esc(sido)} 전체 보기</a>
  </div>
</div>
<script id="page-data" type="application/json">{data_json}</script>
'''

    html = layout(title, desc, f"regions/{slug}.html", body, jsonld, rel_root="..",
                  keywords=region_keywords(label, area), with_map=True)
    with open(os.path.join(OUT_REGIONS, slug + ".html"), "w", encoding="utf-8") as f:
        f.write(html)
    return slug


def build_all(payload, only=None):
    hs = payload["hospitals"]
    by_sido = {}
    by_region = {}
    by_city = {}
    for h in hs:
        by_sido.setdefault(h["sido"], []).append(h)
        by_region.setdefault((h["sido"], h["sigungu"]), []).append(h)
        by_city.setdefault((h["sido"], h["city"]), []).append(h)

    os.makedirs(OUT_REGIONS, exist_ok=True)
    made = []

    # (표시명, 슬러그, 곳수) 목록 만들기 — 시·군·구가 나뉜 시는 시 단위 페이지로 묶는다
    def area_units(sido):
        units = []
        for (s, city), group in by_city.items():
            if s != sido:
                continue
            if sido == "세종":
                continue  # 시·도 페이지 하나로 충분
            subs = sorted({h["sigungu"] for h in group})
            if len(subs) > 1 or (subs and subs[0] != city):
                units.append((city, region_slug(sido, city), len(group)))
            else:
                units.append((city, region_slug(sido, city), len(group)))
        return sorted(units, key=lambda x: (-x[2], x[0]))

    # 1) 시·도 페이지
    for sido, group in by_sido.items():
        slug = region_slug(sido)
        if only and slug not in only:
            continue
        made.append(region_page(group, sido, None, None, None, area_units(sido)))

    # 2) 시 단위 페이지 (구가 나뉜 시: 안산시·수원시·성남시 …)
    for (sido, city), group in by_city.items():
        if all(h["sigungu"] == city for h in group):
            continue  # 구가 없는 시는 시·군·구 페이지와 같으므로 생략
        slug = region_slug(sido, city)
        if only and slug not in only:
            continue
        subs = sorted({h["sigungu"] for h in group})
        children = [(g, region_slug(sido, g), sum(1 for h in group if h["sigungu"] == g))
                    for g in subs]
        made.append(region_page(group, sido, None, city, None, children))

    # 3) 시·군·구 페이지
    for (sido, sigungu), group in by_region.items():
        if sido == "세종" and sigungu == "세종시":
            continue  # 시·도 페이지와 동일
        slug = region_slug(sido, sigungu)
        if only and slug not in only:
            continue
        city = group[0]["city"]
        sibs = []
        for (s, g), v in by_region.items():
            if s != sido or g == sigungu:
                continue
            sl = region_slug(s, g)
            disp = g
            if city and g.startswith(city + " "):
                continue  # 같은 시의 다른 구는 시 페이지에서 안내
            sibs.append((disp, sl, len(v)))
        sibs.sort(key=lambda x: (-x[2], x[0]))
        made.append(region_page(group, sido, sigungu, city if city != sigungu else None,
                                sibs, None))

    # sitemap / robots
    urls = [f"{SITE_URL}/index.html"]
    urls += [f"{SITE_URL}/{p}" for p in STATIC_PAGES]
    for (sido, sigungu) in by_region:
        if sido == "세종" and sigungu == "세종시":
            continue
        urls.append(f"{SITE_URL}/regions/{region_slug(sido, sigungu)}.html")
    for (sido, city), group in by_city.items():
        if all(h["sigungu"] == city for h in group):
            continue
        urls.append(f"{SITE_URL}/regions/{region_slug(sido, city)}.html")
    for sido in by_sido:
        urls.append(f"{SITE_URL}/regions/{region_slug(sido)}.html")
    today = datetime.now(KST).strftime("%Y-%m-%d")
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
               "".join(f"  <url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls) +
               "</urlset>\n")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(sitemap)
    with open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8") as f:
        f.write("User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % SITE_URL)

    return made, len(urls)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None,
                    help="다시 만들 지역 슬러그(예: gyeonggi-ansan seoul)")
    args = ap.parse_args()

    with open(DATA_PATH, encoding="utf-8") as f:
        payload = json.load(f)

    global REF_MONTH, YEAR, COLLECTED_AT
    REF_MONTH = payload.get("reference_month") or datetime.now(KST).strftime("%Y년 %m월")
    YEAR = datetime.now(KST).year
    COLLECTED_AT = payload.get("collected_at") or REF_MONTH

    n = build_index(payload)
    made, n_urls = build_all(payload, set(args.only) if args.only else None)
    pages = build_static_pages(payload)
    print(f"index.html · 병원 {n}곳")
    print(f"regions/ {len(made)}장 (이번 빌드)")
    print(f"고정 페이지 {len(pages)}장 ({', '.join(pages)}) · ads.txt")
    print(f"sitemap.xml {n_urls} URL")


REF_MONTH = ""
YEAR = datetime.now(KST).year

if __name__ == "__main__":
    main()
