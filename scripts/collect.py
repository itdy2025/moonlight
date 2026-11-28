#!/usr/bin/env python3
"""
전국 달빛어린이병원 목록·진료시간 수집 스크립트

출처: 응급의료포털 E-Gen (중앙응급의료센터) 달빛어린이병원
  - 목록 API : POST https://www.e-gen.or.kr/moonlight/sidoMlEmogList.do   (loca=00 → 전국)
  - 상세 화면 : GET  https://www.e-gen.or.kr/moonlight/retrieve_moonlight_info.do
                     ?jsonSearchCondition={"emogcode": "<기관코드>"}
  두 화면 모두 로그인·API 키 없이 열람 가능한 공개 자료다.

산출물
  data/raw/egen_list.json      목록 원본(필드 그대로)
  data/raw/egen_details.json   상세 화면에서 뽑은 값
  data/hospitals.json          정제본(사이트가 실제로 읽는 파일)
  data/meta.json               출처·기준일·건수

사용법
  python3 scripts/collect.py            # 전체 수집(약 175건, 1~2분)
  python3 scripts/collect.py --limit 5  # 일부만 받아 확인
"""
import argparse
import gzip
import html
import json
import os
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://www.e-gen.or.kr"
LIST_URL = BASE + "/moonlight/sidoMlEmogList.do"
DETAIL_URL = BASE + "/moonlight/retrieve_moonlight_info.do"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
RAW = os.path.join(DATA, "raw")

KST = timezone(timedelta(hours=9))
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def _req(url, data=None):
    headers = {
        "User-Agent": UA,
        "Referer": BASE + "/moonlight/main.do",
        "Accept-Language": "ko-KR,ko;q=0.9",
    }
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        headers["X-Requested-With"] = "XMLHttpRequest"
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=40, context=CTX) as r:
        raw = r.read()
    for enc in ("utf-8", "cp949"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def fetch_list():
    return json.loads(_req(LIST_URL, {"loca": "00"}))


def strip_tags(s):
    s = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", " ", s)
    s = re.sub(r"(?s)<br\s*/?>", "\n", s)
    s = re.sub(r"(?s)<[^>]+>", "\n", s)
    s = html.unescape(s)
    s = s.replace("\xa0", " ")
    return "\n".join(l.strip() for l in s.split("\n") if l.strip())


def _time_norm(v):
    """'18:00~24:00' / '09:00 ~ 18:00' → '18:00~24:00' / '-' → ''(휴진)"""
    if not v:
        return ""
    v = re.sub(r"\s+", "", v)
    if v in ("-", "~", "휴진", "없음"):
        return ""
    v = v.replace("∼", "~").replace("-", "~").replace("–", "~")
    m = re.findall(r"(\d{1,2}:\d{2})", v)
    if len(m) >= 2:
        return f"{m[0].zfill(5) if len(m[0]) == 4 else m[0]}~{m[1].zfill(5) if len(m[1]) == 4 else m[1]}"
    return v


def norm_hours(raw):
    """원본 라벨값 dict → 정규화 dict (일요일 주차 분리 포함)"""
    raw = raw or {}

    def clean_sun(v):
        if not v:
            return "", ""
        m = re.search(r"((?:\d\s*,\s*)*\d)\s*째주", v)
        weeks = ""
        if m:
            weeks = ",".join(x.strip() for x in m.group(1).split(","))
        t = _time_norm(re.sub(r"[^0-9:~]", "", re.sub(r"((?:\d\s*,\s*)*\d)\s*째주", "", v)))
        return t, weeks

    sun, weeks = clean_sun(raw.get("sun", ""))
    return {
        "mon": _time_norm(raw.get("mon", "")), "tue": _time_norm(raw.get("tue", "")),
        "wed": _time_norm(raw.get("wed", "")), "thu": _time_norm(raw.get("thu", "")),
        "fri": _time_norm(raw.get("fri", "")), "sat": _time_norm(raw.get("sat", "")),
        "sun": sun, "sun_weeks": weeks,
        "holiday": _time_norm(raw.get("holiday", "")),
    }


def parse_detail(page, code):
    """상세 화면 HTML → 병원 정보 dict"""
    out = {"code": code}

    m = re.search(r'id="hiddenLatitude"[^>]*value="([^"]*)"', page)
    out["lat"] = float(m.group(1)) if m and m.group(1).strip() else None
    m = re.search(r'id="hiddenLongitude"[^>]*value="([^"]*)"', page)
    out["lng"] = float(m.group(1)) if m and m.group(1).strip() else None

    text = strip_tags(page)
    lines = text.split("\n")

    def after(label, span=1):
        for i, l in enumerate(lines):
            if l == label or l.rstrip(" :") == label:
                nxt = [x for x in lines[i + 1: i + 1 + span * 3] if x]
                return nxt[0] if nxt else ""
        return ""

    out["tel_page"] = after("대표전화")
    out["kind_page"] = after("기관구분")

    # 진료시간 블록: '진료시간' 라벨 이후 ~ '진료과목' 전까지를 한 줄로 이어 라벨별로 자른다
    hours = {}
    try:
        start = lines.index("진료시간")
    except ValueError:
        start = -1
    if start >= 0:
        block = []
        for l in lines[start + 1:]:
            if l in ("진료과목", "의료자원", "목록"):
                break
            block.append(l)
        block_text = " ".join(block)
        day_map = [
            ("월요일", "mon"), ("화요일", "tue"), ("수요일", "wed"),
            ("목요일", "thu"), ("금요일", "fri"), ("토요일", "sat"),
            ("일요일", "sun"), ("공휴일", "holiday"), ("법정공휴일", "legal"),
        ]
        for i, (label, key) in enumerate(day_map):
            m = re.search(label + r"\s*:", block_text)
            if not m:
                continue
            end = len(block_text)
            for nxt_label, _ in day_map[i + 1:]:
                m2 = re.search(nxt_label + r"\s*:", block_text[m.end():])
                if m2:
                    end = m.end() + m2.start()
                    break
            hours[key] = block_text[m.end():end].strip(" ·,")
    for k in ("mon", "tue", "wed", "thu", "fri", "sat", "sun", "holiday", "legal"):
        hours.setdefault(k, "")

    out["hours_raw"] = hours
    out["hours"] = norm_hours(hours)

    # 법정공휴일 안내
    m = re.search(r"법정공휴일\s*:\s*(.+)", text)
    lh = m.group(1).strip() if m else ""
    lh = re.split(r"진료시간이 불규칙", lh)[0].strip(" ,")
    out["legal_holidays"] = lh

    # 진료과목
    subj = []
    try:
        s = lines.index("진료과목")
        for l in lines[s + 1:]:
            if l in ("의료자원", "목록", "현재 페이지에서 열람하신"):
                break
            if len(l) <= 20 and re.search(r"[가-힣]", l):
                subj.append(l)
    except ValueError:
        pass
    out["subjects"] = subj
    return out


SIDO_ALIASES = [
    ("서울특별시", "서울"), ("서울시", "서울"),
    ("부산광역시", "부산"), ("대구광역시", "대구"), ("인천광역시", "인천"),
    ("광주광역시", "광주"), ("대전광역시", "대전"), ("울산광역시", "울산"),
    ("세종특별자치시", "세종"), ("세종시", "세종"),
    ("경기도", "경기"), ("강원특별자치도", "강원"), ("강원도", "강원"),
    ("충청북도", "충북"), ("충청남도", "충남"),
    ("전북특별자치도", "전북"), ("전라북도", "전북"),
    ("전남광주통합특별시", "전남광주"), ("전라남도", "전남"),
    ("경상북도", "경북"), ("경상남도", "경남"),
    ("제주특별자치도", "제주"), ("제주도", "제주"),
]


def split_sido(addr):
    for full, short in SIDO_ALIASES:
        if addr.startswith(full):
            return full, short, addr[len(full):].strip()
    return "", "", addr


def split_sigungu(rest):
    """'안산시 단원구 원포공원1로 20' → ('안산시 단원구', '안산시')"""
    toks = rest.split()
    if not toks:
        return "", ""
    first = toks[0]
    if len(toks) >= 2:
        second = toks[1]
        if re.search(r"(구|군)$", second) and not re.search(r"(로|길|동|읍|면)", second):
            return first + " " + second, first
        if re.search(r"(시|군|구)$", first) and re.search(r"(구)$", second):
            return first + " " + second, first
    return first, first


def slug_sigungu(sido_short, sigungu):
    # 한글 → 로마자 슬러그는 сайт build.py 에서 매핑 테이블로 처리
    return sigungu


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--from-cache", action="store_true",
                    help="상세를 다시 받지 않고 data/raw/egen_details.json 으로 정제만 다시 한다")
    args = ap.parse_args()
    os.makedirs(RAW, exist_ok=True)

    now = datetime.now(KST)
    print("목록 수집…", file=sys.stderr)
    raw_list = fetch_list()
    with open(os.path.join(RAW, "egen_list.json"), "w", encoding="utf-8") as f:
        json.dump(raw_list, f, ensure_ascii=False, indent=1)
    print(f"  {len(raw_list)}건", file=sys.stderr)

    targets = raw_list[: args.limit] if args.limit else raw_list
    details = {}
    cache_path = os.path.join(RAW, "egen_details.json")
    if args.from_cache:
        with open(cache_path, encoding="utf-8") as f:
            details = json.load(f)
        print(f"캐시 사용: {len(details)}건", file=sys.stderr)
    else:
        for i, h in enumerate(targets, 1):
            code = h["EMOGCODE"]
            cond = json.dumps({"emogcode": code}, ensure_ascii=False)
            url = DETAIL_URL + "?jsonSearchCondition=" + urllib.parse.quote(cond)
            try:
                page = _req(url)
                details[code] = parse_detail(page, code)
            except Exception as e:  # noqa: BLE001
                print(f"  ! {code} {h.get('NAME')} : {e}", file=sys.stderr)
                details[code] = {"code": code, "error": str(e)}
            if i % 20 == 0:
                print(f"  상세 {i}/{len(targets)}", file=sys.stderr)
            time.sleep(0.15)
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(details, f, ensure_ascii=False, indent=1)

    hospitals = []
    for h in targets:
        code = h["EMOGCODE"]
        d = details.get(code, {})
        sido_full, sido, rest = split_sido(h["ADDR"])
        sigungu, city = split_sigungu(rest)
        if sido == "세종":
            sigungu, city = "세종시", "세종시"
        hh = norm_hours(d.get("hours_raw", {})) if d.get("hours_raw") else d.get("hours", {})
        hospitals.append({
            "code": code,
            "name": h["NAME"],
            "kind": "취약지" if h.get("EMOGBABY") == "05" else "달빛",
            "sido": sido,
            "sido_full": sido_full,
            "sigungu": sigungu,
            "city": city,
            "addr": h["ADDR"],
            "tel": h["TEL"],
            "lat": d.get("lat"),
            "lng": d.get("lng"),
            "facility": (d.get("kind_page") or "").replace("  ", " ").strip(),
            "hours": {
                "weekday": hh.get("mon") or hh.get("tue") or "",
                "mon": hh.get("mon", ""), "tue": hh.get("tue", ""),
                "wed": hh.get("wed", ""), "thu": hh.get("thu", ""),
                "fri": hh.get("fri", ""), "sat": hh.get("sat", ""),
                "sun": hh.get("sun", ""), "sun_weeks": hh.get("sun_weeks", ""),
                "holiday": hh.get("holiday", ""),
            },
            "hours_raw": d.get("hours_raw", {}),
            "subjects": d.get("subjects", []),
            "legal_holidays": d.get("legal_holidays", ""),
        })

    # 평일 대표 시간(월~금 중 가장 많이 나온 값)
    for x in hospitals:
        hh = x["hours"]
        wk = [hh[k] for k in ("mon", "tue", "wed", "thu", "fri") if hh[k]]
        if wk:
            hh["weekday"] = max(set(wk), key=wk.count)
        x["late"] = is_late(x)
        x["weekend"] = bool(hh["sat"] or hh["sun"])

    payload = {
        "source": {
            "name": "응급의료포털 E-Gen (중앙응급의료센터) 달빛어린이병원",
            "url": BASE + "/moonlight/main.do",
            "list_api": LIST_URL,
            "detail_page": DETAIL_URL,
            "license": "공공기관 공개 자료(사실 정보). 화면 디자인·문구는 옮기지 않음",
        },
        "collected_at": now.strftime("%Y-%m-%d %H:%M KST"),
        "reference_month": now.strftime("%Y년 %m월"),
        "counts": {
            "total": len(hospitals),
            "moonlight": sum(1 for x in hospitals if x["kind"] == "달빛"),
            "vulnerable": sum(1 for x in hospitals if x["kind"] == "취약지"),
            "sido": len({x["sido"] for x in hospitals}),
            "sigungu": len({(x["sido"], x["sigungu"]) for x in hospitals}),
        },
        "hospitals": hospitals,
    }
    with open(os.path.join(DATA, "hospitals.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)

    # 출처·기준일만 따로 (사이트 빌드나 인용할 때 쓰기 좋게)
    meta = dict(payload["source"])
    meta.update({
        "collected_at": payload["collected_at"],
        "reference_month": payload["reference_month"],
        "counts": payload["counts"],
        "files": {"json": "data/hospitals.json", "csv": "data/hospitals.csv",
                  "raw_list": "data/raw/egen_list.json",
                  "raw_details": "data/raw/egen_details.json"},
        "note": "E-Gen 공개 화면에서 읽은 사실 정보(병원명·주소·전화·진료시간)만 정리했습니다. "
                "화면 문구·디자인은 옮기지 않았습니다. 진료시간은 수시로 바뀌므로 방문 전 전화 확인이 필요합니다.",
    })
    with open(os.path.join(DATA, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

    # CSV (엑셀에서 바로 열리도록 utf-8-sig)
    import csv
    cols = ["code", "name", "kind", "sido", "sigungu", "addr", "tel", "lat", "lng",
            "weekday", "sat", "sun", "sun_weeks", "holiday", "facility"]
    with open(os.path.join(DATA, "hospitals.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["기관코드", "병원명", "구분", "시도", "시군구", "주소", "전화",
                    "위도", "경도", "평일", "토요일", "일요일", "일요일주차", "공휴일", "기관구분"])
        for x in hospitals:
            hh = x["hours"]
            w.writerow([x["code"], x["name"], x["kind"], x["sido"], x["sigungu"], x["addr"],
                        x["tel"], x["lat"], x["lng"], hh.get("weekday", ""), hh.get("sat", ""),
                        hh.get("sun", ""), hh.get("sun_weeks", ""), hh.get("holiday", ""),
                        x.get("facility", "")])

    print(f"저장: data/hospitals.json · data/hospitals.csv · data/meta.json ({len(hospitals)}건)",
          file=sys.stderr)


def is_late(h):
    """평일 23시 이후까지 진료하는지"""
    hh = h.get("hours", {}) if isinstance(h.get("hours"), dict) else h
    for k in ("mon", "tue", "wed", "thu", "fri"):
        v = hh.get(k, "")
        m = re.search(r"~\s*(\d{1,2}):(\d{2})", v or "")
        if m and int(m.group(1)) >= 23:
            return True
    return False


if __name__ == "__main__":
    main()
