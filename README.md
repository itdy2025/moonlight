# 달빛안내 — 전국 달빛어린이병원 안내 (정적 사이트 샘플)

밤·휴일에 아이가 아플 때 갈 수 있는 **달빛어린이병원**을 지역별로 찾아 주는 정적 웹사이트 프로토타입입니다.
구글 애드센스 수익화 테스트용으로 만들었고, 병원 정보는 **응급의료포털 E-Gen(중앙응급의료센터)의 공개 자료**에서
직접 수집했습니다. 지어낸 데이터는 없습니다.

- 기준: 2026년 11월 · 달빛어린이병원 157곳 + 취약지 소아 야간·휴일 진료기관 18곳 = **175곳**
- 지역: **시·도 16곳**, **시·군·구 128곳** (시 단위 페이지 13장 포함)

## 폴더 구조

```
moonlight-hospital/
├─ index.html                 메인(검색·필터·지역 링크·이용 안내·FAQ)
├─ about.html                 소개(운영 목적·자료 출처·갱신 주기)
├─ privacy.html               개인정보처리방침(쿠키·Google AdSense 고지)
├─ contact.html               문의·정보 수정 요청(제보 양식)
├─ regions/                   지역 페이지 156장 (시·도 16 + 시 13 + 시·군·구 127)
├─ static/
│  ├─ style.css               디자인(따뜻한 네이비 + 민트, 모바일 퍼스트)
│  └─ app.js                  즉시 필터링·진료 상태 계산
├─ data/
│  ├─ hospitals.json          정제 데이터(사이트가 읽는 원본)
│  ├─ hospitals.csv           같은 내용 CSV(엑셀용, utf-8-sig)
│  ├─ meta.json               출처·수집 시각·건수
│  └─ raw/                    수집 원본(목록 JSON·상세 파싱 결과)
├─ scripts/
│  ├─ collect.py              E-Gen에서 목록·진료시간 수집 → data/ 정제
│  └─ screenshot.py           미리보기 스크린샷(playwright)
├─ build.py                   정적 페이지 생성기
├─ sitemap.xml · robots.txt · ads.txt
```

## 다시 빌드하는 법

```bash
# 1) 데이터 새로 받기 (약 2분, 175곳 상세 화면 조회)
python3 scripts/collect.py

# 2) 이미 받은 원본으로 정제만 다시 (빠름)
python3 scripts/collect.py --from-cache

# 3) HTML 생성 (전국 전체)
python3 build.py

# 4) 특정 지역만 다시 생성
python3 build.py --only gyeonggi-ansan seoul

# 5) 링크·에셋·sitemap 검사 (서브경로 배포 기준, 루트 절대경로는 오류로 잡음)
python3 scripts/check_links.py
```

빌드하면 `index.html`, `regions/*.html`, `about.html`·`privacy.html`·`contact.html`,
`sitemap.xml`, `robots.txt`, `ads.txt`가 다시 만들어집니다.
지역을 추가·삭제하려면 데이터만 바꾸고 `build.py`를 다시 돌리면 됩니다.

## 고정 안내 페이지

애드센스 심사에서 요구하는 페이지를 `build.py`가 함께 만듭니다. 문구는 `build.py`의
`build_about()`·`build_privacy()`·`build_contact()` 함수 안에 있고, 푸터 링크는 `layout()`에 있습니다.

| 페이지 | 내용 |
| --- | --- |
| `about.html` | 운영 목적, 자료 출처(E-Gen·국립중앙의료원), 갱신 주기, 하지 않는 일 |
| `privacy.html` | 개인정보 비수집 원칙, 자동 기록 정보, 쿠키와 Google AdSense 제3자 광고 고지, 문의처 |
| `contact.html` | 병원 정보 제보 안내, 제보 양식(메일 앱으로 내용 전달), 처리 절차, 운영 문의, 응급 상황 안내 |
| `ads.txt` | 애드센스 템플릿 — 퍼블리셔 ID 발급 후 주석 한 줄만 해제 |

모든 페이지 하단 푸터에 `소개 · 개인정보처리방침 · 문의` 링크가 들어가고, 세 페이지는 `sitemap.xml`에도 포함됩니다.

### ads.txt 채우는 법

1. 애드센스에서 사이트를 추가하고 퍼블리셔 ID(`pub-` + 숫자 16자리)를 발급받습니다.
2. `ads.txt` 맨 아래 `# google.com, pub-0000000000000000, DIRECT, f08c47fec0942fa0` 줄의 `#`을 지우고
   `pub-0000000000000000`을 본인 ID로 바꿉니다. (다른 줄은 설명 주석이라 그대로 둡니다.)
3. 같은 내용을 `build.py`의 `ADS_TXT`에도 반영해야 다음 빌드에서 지워지지 않습니다.

## 데이터 출처

| 항목 | 내용 |
| --- | --- |
| 목록 | `POST https://www.e-gen.or.kr/moonlight/sidoMlEmogList.do` (`loca=00` → 전국 175건) |
| 진료시간·좌표 | `GET https://www.e-gen.or.kr/moonlight/retrieve_moonlight_info.do?jsonSearchCondition={"emogcode":"<기관코드>"}` |
| 안내 화면 | https://www.e-gen.or.kr/moonlight/main.do |
| 보조 확인 | 국립중앙의료원 달빛어린이병원 목록 https://www.nmc.or.kr/nmc/babyList |
| 수집 시각 | `data/meta.json`의 `collected_at` |

- 로그인·API 키 없이 열람 가능한 공개 화면에서 **사실 정보(병원명·주소·전화·요일별 진료시간·좌표)** 만 정리했습니다.
  화면의 문구·디자인·이미지는 옮기지 않았습니다.
- 일요일은 원본이 `1,2,3,4,5째주`처럼 주차별로 표시하므로 `sun_weeks`에 그대로 담았습니다.
- 평일 칸이 `-`인 병원은 주말·공휴일만 운영하는 곳으로, 카드에 “평일 미등록” 안내를 함께 표시합니다.

## 화면 기능

- **즉시 필터**: 시·도 → 시·군·구 연동 선택, 병원명·주소 검색, 빠른 필터 5종
  (`지금 진료 중` / `오늘 밤 11시 이후까지` / `주말 진료` / `일요일 진료` / `달빛어린이병원만`)
- **진료 상태 배지**: 한국 시간 기준으로 오늘 요일의 진료시간과 현재 시각을 비교해
  `지금 진료 중` · `오늘 18:00 시작` · `오늘 진료 종료` · `오늘 휴진`을 계산합니다(일요일 주차 포함).
- **지역 페이지**: 병원 카드(주소·전화 걸기·지도 링크·요일별 진료시간) + 이용 순서, 응급실과의 차이,
  방문 전 전화 팁, FAQ. 모든 페이지에 고유 제목·설명·canonical·JSON-LD.
- **광고 자리**: 연한 회색 점선 박스로 표시했습니다.
  메인 상단 배너, 목록 4번째 카드 뒤 인피드(스크립트로 삽입), 지역 페이지 상단·목록 하단.

## 배포 (GitHub Pages · 프로젝트 페이지)

- 주소: **https://itdy2025.github.io/moonlight/** — 저장소 이름이 `moonlight`이고, 저장소 **루트**에 이 폴더의 내용이 올라가야 이 주소가 됩니다.
- `build.py`의 `SITE_URL`은 `https://itdy2025.github.io/moonlight`(끝 슬래시 없이)로 두었습니다. canonical·og:url·JSON-LD·sitemap이 이 값을 씁니다.
- 문의 메일은 `CONTACT_EMAIL`(`itdy2025@naver.com`, 잇디 사업자 메일) 한 곳만 고치면 about·contact·privacy와 제보 양식 스크립트에 모두 반영됩니다.
- 모든 페이지의 내부 링크·CSS·JS는 상대경로(`./`, `../`)만 씁니다. 그래서 `/moonlight/` 같은 하위 경로에 올려도 깨지지 않습니다(`scripts/check_links.py`가 검사).

올리는 순서(저장소가 아직 없을 때는 먼저 저장소를 만들어야 합니다):

```bash
# 1) 저장소 itdy2025/moonlight 생성 후, 이 폴더를 저장소 루트로 올린다
cd projects/moonlight-hospital
git init -b main
git add -A
git commit -m "달빛안내: 초기 빌드"
git remote add origin https://github.com/itdy2025/moonlight.git
git push -u origin main
# 2) GitHub → Settings → Pages → Source: Deploy from a branch / Branch: main / (root)
```

주의할 점:

- `ads.txt`와 `robots.txt`는 원래 **도메인 루트**(`https://itdy2025.github.io/ads.txt`)에서만 읽힙니다. 프로젝트 페이지(`/moonlight/`) 아래에 둔 파일은 애드센스·검색로봇이 자동으로 찾지 않습니다. 애드센스 `ads.txt`가 필요하면 `itdy2025.github.io` 저장소 루트에 같은 내용을 두거나, 나중에 개인 도메인을 붙여야 합니다(개인 도메인을 붙이면 `SITE_URL`만 바꿔 다시 빌드).
- `sitemap.xml`은 서치콘솔에 `https://itdy2025.github.io/moonlight/sitemap.xml`을 직접 제출하면 됩니다.
- 저장소 루트에 `.nojekyll` 빈 파일을 두면 Jekyll 처리를 건너뜁니다(선택).

## 애드센스·배포 메모

1. `build.py` 상단 `SITE_URL`이 배포 주소로 맞는지 확인하고 다시 빌드하세요(canonical·sitemap에 반영). 현재 값은 `https://itdy2025.github.io/moonlight`입니다.
2. 광고 코드는 `ad-slot` 박스 자리에 넣으면 됩니다. 인피드 광고는 `static/app.js`의
   `adHtml` 변수 위치(4번째 카드 뒤 삽입)를 그대로 쓰면 됩니다.
3. 정적 호스팅(Cloudflare Pages, Netlify, GitHub Pages, S3 등)에 폴더째 올리면 바로 동작합니다.
   JS 필터가 데이터를 페이지에 심어 두기 때문에 `file://`로 열어도 목록이 나옵니다.
4. 승인 전에 확인할 것: 고유 콘텐츠(지역별 안내·FAQ), 개인정보처리방침·문의 페이지, `ads.txt`.
   세 페이지와 `ads.txt` 템플릿은 이미 포함되어 있으므로, 심사 신청 전에는 `SITE_URL`(현재 `https://itdy2025.github.io/moonlight`)과
   `CONTACT_EMAIL`을 확인하고 `ads.txt`의 퍼블리셔 ID를 채우면 됩니다.

## 주의

- 진료시간은 수시로 바뀝니다. 사이트에도 “방문 전 전화 확인” 안내를 넣었지만, 실제 운영 시
  데이터 갱신 주기(예: 주 1회 `collect.py`)를 정해 두는 것이 좋습니다.
- 응급 상황(호흡곤란·경련·의식저하·생후 3개월 미만 발열 등)은 달빛어린이병원이 아니라
  119 또는 응급실로 가야 한다는 안내를 모든 페이지에 넣었습니다.
