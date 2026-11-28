/* =============================================================
   달빛안내 — 전체 지도 (Leaflet + OpenStreetMap, 로컬 벤더링)
   · 메인(index.html)과 지역 페이지(regions/*.html) 공용
   · 핀 구분: 달빛어린이병원 / 취약지 소아 야간·휴일 진료기관
              + 지금 진료 중인 곳은 테두리 링으로 한 번 더 구분
   · 검색·필터 결과는 app.js가 ml-filter 이벤트로 넘겨준다 → 핀도 함께 걸러짐
   · 카드의 [지도에서 보기] ↔ 말풍선의 [자세히] 양방향 연동
   ============================================================= */
(function () {
  "use strict";

  var mapEl = document.getElementById("map");
  if (!mapEl || !window.L) return;

  var ML = window.ML || {};
  var esc = ML.esc || function (s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  };
  var DOW = ["일", "월", "화", "수", "목", "금", "토"];
  var now = ML.kstNow ? ML.kstNow() : { dow: new Date().getDay(), day: new Date().getDate(), minutes: 0 };

  /* ---------- 페이지에 심어 둔 병원 데이터 ---------- */
  function readHospitals() {
    var el = document.getElementById("hospital-data") || document.getElementById("page-data");
    if (!el) return [];
    try {
      var payload = JSON.parse(el.textContent);
      return (payload.hospitals || []).filter(function (h) { return h && h.lat && h.lng; });
    } catch (e) { return []; }
  }

  var HOSP = readHospitals();
  if (!HOSP.length) return;

  /* ---------- 지도 ---------- */
  var map = L.map(mapEl, {
    zoomControl: true,
    scrollWheelZoom: false,   // 페이지 스크롤을 방해하지 않도록 휠 확대는 끔
    zoomSnap: 0.25,
    zoomDelta: 0.5,
    minZoom: 6,
    maxZoom: 18,
    attributionControl: true
  });
  map.zoomControl.setPosition("topright");

  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors'
  }).addTo(map);

  /* ---------- 상태 ---------- */
  function statusOf(h) {
    if (!ML.statusOf) return { state: "closed", label: "진료시간 확인" };
    return ML.statusOf(h, now);
  }
  function todayHours(h) {
    return ML.hoursFor ? ML.hoursFor(h, now) : "";
  }
  function fmt(s) {
    return ML.fmtRange ? ML.fmtRange(s) : (s || "");
  }
  function isOpenNow(h) {
    return statusOf(h).state === "open";
  }
  function satSun(h) {
    var sat = h.hours && h.hours.sat;
    var sun = h.hours && h.hours.sun;
    if (sat && sun) return fmt(sat) + " / " + fmt(sun);
    if (sat) return "토 " + fmt(sat);
    if (sun) return "일 " + fmt(sun);
    return "";
  }

  /* ---------- 핀 ---------- */
  function pinLetter(h) { return h.kind === "취약지" ? "야" : "달"; }
  function pinKind(h) { return h.kind === "취약지" ? "vul" : "moon"; }

  function iconFor(h) {
    var cls = "pin-" + pinKind(h) + (isOpenNow(h) ? " is-open" : "");
    return L.divIcon({
      className: "pin-wrap",
      html: '<span class="pin-dot ' + cls + '">' + pinLetter(h) + "</span>",
      iconSize: [26, 26],
      iconAnchor: [13, 13],
      popupAnchor: [0, -14]
    });
  }

  function naverLink(h) {
    return "https://map.naver.com/p/search/" + encodeURIComponent(h.name + " " + h.addr);
  }
  function kakaoLink(h) {
    return "https://map.kakao.com/link/search/" + encodeURIComponent(h.name + " " + h.addr);
  }

  function popupHtml(h) {
    var st = statusOf(h);
    var today = todayHours(h);
    var badgeKind = h.kind === "취약지"
      ? '<span class="badge warn">취약지 야간·휴일</span>'
      : '<span class="badge mint">달빛어린이병원</span>';
    var weekday = (h.hours && h.hours.weekday) ? fmt(h.hours.weekday) : "미등록";
    var weekend = satSun(h) || "미등록";
    var todayText = today ? fmt(today) : "오늘 휴진";
    return '' +
      '<div class="pp">' +
        '<p class="pp-name">' + esc(h.name) + "</p>" +
        '<div class="pp-badges">' + badgeKind +
          '<span class="badge">' + esc(h.sigungu) + "</span>" +
          '<span class="status ' + st.state + '">' + esc(st.label) + "</span>" +
        "</div>" +
        '<p class="pp-addr">' + esc(h.addr) + "</p>" +
        '<dl class="pp-facts">' +
          "<div><dt>전화</dt><dd>" + (h.tel ? esc(h.tel) : "미등록") + "</dd></div>" +
          "<div><dt>오늘(" + DOW[now.dow] + ") 진료</dt><dd>" + esc(todayText) + "</dd></div>" +
          "<div><dt>평일</dt><dd>" + esc(weekday) + "</dd></div>" +
          "<div><dt>토·일</dt><dd>" + esc(weekend) + "</dd></div>" +
        "</dl>" +
        '<div class="pp-actions">' +
          '<a class="btn primary" target="_blank" rel="noopener nofollow" href="' + naverLink(h) + '">네이버지도</a>' +
          '<a class="btn" target="_blank" rel="noopener nofollow" href="' + kakaoLink(h) + '">카카오맵</a>' +
          '<a class="btn ghost" href="#h-' + esc(h.code) + '" data-jump="' + esc(h.code) + '">자세히</a>' +
        "</div>" +
      "</div>";
  }

  var markers = {};
  var byCode = {};

  function makeMarker(h) {
    var m = L.marker([h.lat, h.lng], {
      icon: iconFor(h),
      title: h.name + " · " + (h.kind === "취약지" ? "취약지 야간·휴일" : "달빛어린이병원"),
      alt: h.name,
      riseOnHover: true,
      keyboard: true
    });
    m.bindPopup(popupHtml(h), { maxWidth: 296, minWidth: 264, closeButton: true,
                                autoPanPadding: [24, 30], keepInView: true });
    m.on("popupopen", function () { setActive(h.code); });
    m.on("popupclose", function () { setActive(null); });
    m.addTo(map);
    return m;
  }

  HOSP.forEach(function (h) {
    byCode[h.code] = h;
    markers[h.code] = makeMarker(h);
  });

  /* ---------- 활성 표시 (핀 + 카드) ---------- */
  function setActive(code) {
    Object.keys(markers).forEach(function (k) {
      var node = markers[k].getElement && markers[k].getElement();
      var dot = node && node.querySelector(".pin-dot");
      if (dot) dot.classList.toggle("active", code != null && String(k) === String(code));
    });
    var cards = document.querySelectorAll(".hospital.is-active");
    Array.prototype.forEach.call(cards, function (el) { el.classList.remove("is-active"); });
    if (code != null) {
      var card = document.getElementById("h-" + code);
      if (card) card.classList.add("is-active");
    }
  }

  /* ---------- 보이는 핀만 남기기 ---------- */
  var fitTimer = null;
  var firstFilter = true;
  var shownEl = document.getElementById("map-visible");

  function boundsOf(list) {
    return L.latLngBounds(list.map(function (h) { return [h.lat, h.lng]; }));
  }

  function fitTo(list, animate) {
    if (!list.length) return;
    if (list.length === 1) {
      map.setView([list[0].lat, list[0].lng], Math.max(map.getZoom(), 14), { animate: !!animate });
      return;
    }
    map.fitBounds(boundsOf(list), { padding: [36, 36], maxZoom: 13, animate: !!animate });
  }

  function setVisible(codes) {
    var allow = null;
    if (codes) {
      allow = {};
      codes.forEach(function (c) { allow[c] = 1; });
    }
    var shown = [];
    HOSP.forEach(function (h) {
      var m = markers[h.code];
      var on = !allow || allow[h.code] === 1;
      if (on) {
        if (!map.hasLayer(m)) m.addTo(map);
        shown.push(h);
      } else if (map.hasLayer(m)) {
        m.closePopup();
        map.removeLayer(m);
      }
    });
    if (shownEl) shownEl.textContent = shown.length;
    var empty = document.getElementById("map-empty");
    if (empty) empty.hidden = shown.length > 0;
    if (allow && shown.length) {
      if (firstFilter) {
        firstFilter = false;
        fitTo(shown, false);
        return;
      }
      clearTimeout(fitTimer);
      fitTimer = setTimeout(function () { fitTo(shown, true); }, 240);
    }
  }

  /* ---------- 카드의 [지도에서 보기] → 지도로 이동·확대·말풍선 ---------- */
  function focusHospital(code, scroll) {
    var h = byCode[code];
    var m = markers[code];
    if (!h || !m) return false;
    if (!map.hasLayer(m)) m.addTo(map);   // 필터로 숨겨져 있어도 찾아가서 보여준다
    if (scroll !== false) {
      var panel = document.getElementById("map-panel") || mapEl;
      panel.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    map.setView([h.lat, h.lng], Math.max(map.getZoom(), 15), { animate: false });
    m.openPopup();
    return true;
  }

  document.addEventListener("click", function (e) {
    var trigger = e.target.closest ? e.target.closest("[data-map-code]") : null;
    if (!trigger) return;
    e.preventDefault();
    var code = trigger.getAttribute("data-map-code");
    if (focusHospital(code)) {
      var t = document.getElementById("map-panel");
      if (t) {
        try { t.focus({ preventScroll: true }); } catch (err) { /* noop */ }
      }
    }
  });

  /* 말풍선의 [자세히] → 아래 카드로 스크롤·강조 */
  map.on("popupopen", function (e) {
    var node = e.popup.getElement();
    if (!node) return;
    var jump = node.querySelector("[data-jump]");
    if (!jump) return;
    jump.addEventListener("click", function (ev) {
      ev.preventDefault();
      var code = jump.getAttribute("data-jump");
      var card = document.getElementById("h-" + code);
      if (!card) return;
      card.scrollIntoView({ behavior: "smooth", block: "center" });
      setActive(code);
    });
  });

  /* ---------- 필터 연동 ---------- */
  document.addEventListener("ml-filter", function (e) {
    setVisible(e.detail && e.detail.codes);
  });

  /* ---------- 초기 화면 (필터 결과가 오면 그 범위로 다시 맞춘다) ---------- */
  map.setView([36.3, 127.8], 7, { animate: false });

  var openCount = document.querySelector("[data-map-open-count]");
  if (openCount) {
    openCount.textContent = HOSP.filter(isOpenNow).length;
  }

  /* ---------- 스크린샷·검수용 핸들 ---------- */
  window.__map = map;
  window.__mapMarkers = markers;
  window.__mapFocus = focusHospital;
  window.__mapVisible = setVisible;
  window.__mapReady = true;
})();
