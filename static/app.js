/* =============================================================
   달빛안내 — 목록 필터·진료 상태 계산
   · index.html : 전체 목록을 즉시 필터링
   · regions/*.html : 카드 옆 '지금 진료 중' 배지만 계산
   ============================================================= */
(function () {
  "use strict";

  var DAY_KEYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
  var DAY_LABEL = { mon: "월", tue: "화", wed: "수", thu: "목", fri: "금", sat: "토", sun: "일" };

  /* ---------- 시간 유틸 ---------- */
  function kstNow() {
    // 사용자 기기 시간대와 무관하게 한국 시간 기준으로 계산
    var parts;
    try {
      parts = new Intl.DateTimeFormat("en-US", {
        timeZone: "Asia/Seoul", hour12: false,
        year: "numeric", month: "2-digit", day: "2-digit",
        hour: "2-digit", minute: "2-digit", weekday: "short"
      }).formatToParts(new Date());
    } catch (e) {
      parts = null;
    }
    var o = {};
    if (parts) {
      parts.forEach(function (p) { o[p.type] = p.value; });
      var wmap = { Sun: 0, Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 };
      var dow = wmap[o.weekday];
      return {
        dow: dow,
        day: parseInt(o.day, 10),
        minutes: parseInt(o.hour, 10) * 60 + parseInt(o.minute, 10)
      };
    }
    var d = new Date();
    return { dow: d.getDay(), day: d.getDate(), minutes: d.getHours() * 60 + d.getMinutes() };
  }

  function toMin(t) {
    var m = /^(\d{1,2}):(\d{2})$/.exec(t.trim());
    if (!m) return null;
    return parseInt(m[1], 10) * 60 + parseInt(m[2], 10);
  }

  function parseRange(s) {
    if (!s) return null;
    var p = s.replace(/\s/g, "").split("~");
    if (p.length !== 2) return null;
    var a = toMin(p[0]), b = toMin(p[1]);
    if (a === null || b === null) return null;
    if (b <= a) b += 1440;           // 자정을 넘기는 경우
    return [a, b];
  }

  function fmtRange(s) {
    if (!s) return "";
    var p = s.split("~");
    if (p.length !== 2) return s;
    return p[0] + "–" + p[1];
  }

  /* 오늘 그 병원의 진료시간 (일요일은 주차까지 확인) */
  function hoursFor(h, now) {
    var key = DAY_KEYS[now.dow];
    if (key === "sun") {
      var weeks = (h.hours.sun_weeks || "").split(",").filter(Boolean);
      if (weeks.length) {
        var w = Math.ceil(now.day / 7);
        if (weeks.indexOf(String(w)) === -1) return "";
      }
    }
    return h.hours[key] || "";
  }

  function statusOf(h, now) {
    var range = parseRange(hoursFor(h, now));
    if (!range) {
      var anyToday = h.hours[DAY_KEYS[now.dow]];
      return { state: "closed", label: anyToday ? "오늘 휴진" : "오늘 휴진", range: null };
    }
    if (now.minutes >= range[0] && now.minutes < range[1]) {
      return { state: "open", label: "지금 진료 중", range: range };
    }
    if (now.minutes < range[0]) {
      return { state: "before", label: "오늘 " + h.hours[DAY_KEYS[now.dow]].split("~")[0] + " 시작", range: range };
    }
    return { state: "closed", label: "오늘 진료 종료", range: range };
  }

  function closesLate(h, now) {
    // 오늘(요일 기준) 23시 이후까지 여는지
    var r = parseRange(hoursFor(h, now));
    return !!r && r[1] >= 23 * 60;
  }

  function hoursRows(h) {
    var rows = [];
    var wk = h.hours.weekday;
    if (!wk && (h.hours.sat || h.hours.sun || h.hours.holiday)) wk = "미등록";
    rows.push(["평일", wk]);
    rows.push(["토요일", h.hours.sat]);
    var sun = h.hours.sun;
    if (sun && h.hours.sun_weeks && h.hours.sun_weeks !== "1,2,3,4,5") {
      sun = sun + " (" + h.hours.sun_weeks.replace(/,/g, "·") + "째주)";
    }
    rows.push(["일요일", sun]);
    rows.push(["공휴일", h.hours.holiday]);
    return rows;
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function cardHtml(h, now) {
    var st = statusOf(h, now);
    var rows = hoursRows(h).map(function (r) {
      return '<div><dt>' + r[0] + "</dt><dd class=\"" + (r[1] ? "" : "off") + '">' +
        (r[1] ? esc(fmtRange(r[1])) : "휴진") + "</dd></div>";
    }).join("");

    var badges = '<span class="badge ' + (h.kind === "취약지" ? "warn" : "mint") + '">' +
      (h.kind === "취약지" ? "취약지 야간·휴일" : "달빛어린이병원") + "</span>" +
      '<span class="badge">' + esc(h.sido) + " " + esc(h.sigungu) + "</span>";

    var anyHours = !!(h.hours.weekday || h.hours.sat || h.hours.sun || h.hours.holiday);
    var warn2 = "";
    if (!anyHours) warn2 = '<p class="addr" style="color:#b25a2b">등록된 운영시간이 없습니다. 방문 전 전화로 확인하세요.</p>';
    else if (!h.hours.weekday) warn2 = '<p class="addr" style="color:#8a6a2b">평일 진료시간이 등록되어 있지 않습니다. 평일 방문 전 전화로 확인하세요.</p>';

    var tel = (h.tel || "").replace(/[^0-9]/g, "");
    return '' +
      '<article class="hospital" id="h-' + esc(h.code) + '" data-code="' + esc(h.code) + '">' +
        '<div class="hospital-top">' +
          "<div>" +
            "<h3>" + esc(h.name) + "</h3>" +
            '<div class="badges">' + badges + "</div>" +
          "</div>" +
          '<span class="status ' + st.state + '">' + esc(st.label) + "</span>" +
        "</div>" +
        '<p class="addr">' + esc(h.addr) + "</p>" + warn2 +
        '<dl class="hours">' + rows + "</dl>" +
        '<div class="hospital-actions">' +
          (tel ? '<a class="btn primary tel" href="tel:' + tel + '">전화 ' + esc(h.tel) + "</a>" : "") +
          '<button type="button" class="btn ghost map-jump" data-map-code="' + esc(h.code) + '">지도에서 보기</button>' +
          '<a class="btn" target="_blank" rel="noopener" href="https://map.kakao.com/link/search/' +
            encodeURIComponent(h.name + " " + h.addr) + '">카카오맵</a>' +
        "</div>" +
      "</article>";
  }

  /* ---------- 지역별 페이지: 상태 배지만 ---------- */
  function initStatusSlots() {
    var dataEl = document.getElementById("page-data");
    var slots = document.querySelectorAll(".status-slot");
    if (!dataEl || !slots.length) return;
    var hospitals;
    try { hospitals = JSON.parse(dataEl.textContent).hospitals || []; } catch (e) { return; }
    var byCode = {};
    hospitals.forEach(function (h) { byCode[h.code] = h; });
    var now = kstNow();
    Array.prototype.forEach.call(slots, function (el) {
      var h = byCode[el.getAttribute("data-code")];
      if (!h) return;
      var st = statusOf(h, now);
      el.className = "status " + st.state + " status-slot";
      el.textContent = st.label;
    });
  }

  /* ---------- 메인 페이지 ---------- */
  function initIndex() {
    var dataEl = document.getElementById("hospital-data");
    if (!dataEl) return;
    var payload;
    try { payload = JSON.parse(dataEl.textContent); } catch (e) { return; }
    var hospitals = payload.hospitals || [];

    var $sido = document.getElementById("f-sido");
    var $sgg = document.getElementById("f-sigungu");
    var $q = document.getElementById("f-q");
    var $list = document.getElementById("hospital-list");
    var $count = document.getElementById("result-count");
    var $head = document.getElementById("result-title");
    var chips = Array.prototype.slice.call(document.querySelectorAll(".chip"));

    var filters = { open: false, late: false, weekend: false, sunday: false, only: false };
    var now = kstNow();

    /* 시도 목록 */
    var sidos = {};
    hospitals.forEach(function (h) { sidos[h.sido] = (sidos[h.sido] || 0) + 1; });
    Object.keys(sidos).sort(function (a, b) { return sidos[b] - sidos[a]; }).forEach(function (s) {
      var o = document.createElement("option");
      o.value = s;
      o.textContent = s + " (" + sidos[s] + ")";
      $sido.appendChild(o);
    });

    function fillSigungu() {
      $sgg.innerHTML = '<option value="">시·군·구 전체</option>';
      var seen = {};
      hospitals.filter(function (h) { return !$sido.value || h.sido === $sido.value; })
        .forEach(function (h) { seen[h.sigungu] = (seen[h.sigungu] || 0) + 1; });
      Object.keys(seen).sort().forEach(function (s) {
        var o = document.createElement("option");
        o.value = s;
        o.textContent = s + " (" + seen[s] + ")";
        $sgg.appendChild(o);
      });
    }

    function applyUrl() {
      var p = new URLSearchParams(location.search);
      if (p.get("sido")) $sido.value = p.get("sido");
      fillSigungu();
      if (p.get("sigungu")) $sgg.value = p.get("sigungu");
      if (p.get("q")) $q.value = p.get("q");
      if (p.get("f") === "open") filters.open = true;
      if (p.get("f") === "late") filters.late = true;
      if (p.get("f") === "weekend") filters.weekend = true;
      if (p.get("f") === "sunday") filters.sunday = true;
    }

    function render() {
      var q = ($q.value || "").trim().toLowerCase();
      var rows = hospitals.filter(function (h) {
        if ($sido.value && h.sido !== $sido.value) return false;
        if ($sgg.value && h.sigungu !== $sgg.value) return false;
        if (q) {
          var hay = (h.name + " " + h.addr + " " + h.sigungu + " " + h.sido).toLowerCase();
          if (hay.indexOf(q) === -1) return false;
        }
        if (filters.only && h.kind !== "달빛") return false;
        if (filters.weekend && !(h.hours.sat || h.hours.sun)) return false;
        if (filters.sunday && !h.hours.sun) return false;
        if (filters.late && !closesLate(h, now)) return false;
        if (filters.open && statusOf(h, now).state !== "open") return false;
        return true;
      });

      rows.sort(function (a, b) {
        var rank = { open: 0, before: 1, closed: 2 };
        var ra = rank[statusOf(a, now).state], rb = rank[statusOf(b, now).state];
        if (ra !== rb) return ra - rb;
        return a.name.localeCompare(b.name, "ko");
      });

      var adHtml = '<div class="ad-slot" style="grid-column:1/-1">광고</div>';
      var parts = rows.map(function (h) { return cardHtml(h, now); });
      if (parts.length >= 6) parts.splice(4, 0, adHtml);

      $list.innerHTML = rows.length
        ? parts.join("")
        : '<div class="empty"><h3>조건에 맞는 병원이 없습니다</h3>' +
          "<p>지역을 넓히거나 필터를 해제해 보세요. 달빛어린이병원이 없는 시·군·구도 있습니다.</p>" +
          '<a class="btn" href="./index.html">전체 목록 보기</a></div>';

      $count.innerHTML = "총 <b>" + rows.length + "</b>곳";
      var bits = [];
      if ($sido.value) bits.push($sido.value);
      if ($sgg.value) bits.push($sgg.value);
      $head.textContent = bits.length ? bits.join(" ") + " 달빛어린이병원" : "전체 달빛어린이병원";

      chips.forEach(function (c) {
        var k = c.getAttribute("data-filter");
        c.setAttribute("aria-pressed", filters[k] ? "true" : "false");
      });

      var p = new URLSearchParams();
      if ($sido.value) p.set("sido", $sido.value);
      if ($sgg.value) p.set("sigungu", $sgg.value);
      if (q) p.set("q", $q.value.trim());
      var active = Object.keys(filters).filter(function (k) { return filters[k]; });
      if (active.length === 1) p.set("f", active[0]);
      var qs = p.toString();
      history.replaceState(null, "", qs ? "?" + qs : location.pathname);

      // 지도 핀도 같은 결과로 걸러지도록 알린다 (map.js)
      document.dispatchEvent(new CustomEvent("ml-filter", {
        detail: { codes: rows.map(function (h) { return h.code; }) }
      }));
    }

    $sido.addEventListener("change", function () { fillSigungu(); render(); });
    $sgg.addEventListener("change", render);
    $q.addEventListener("input", render);
    chips.forEach(function (c) {
      c.addEventListener("click", function () {
        var k = c.getAttribute("data-filter");
        if (k === "sunday") filters.sunday = !filters.sunday;
        else filters[k] = !filters[k];
        render();
      });
    });

    applyUrl();
    render();

    var $reset = document.getElementById("f-reset");
    if ($reset) $reset.addEventListener("click", function () {
      $sido.value = ""; $q.value = "";
      fillSigungu(); $sgg.value = "";
      Object.keys(filters).forEach(function (k) { filters[k] = false; });
      render();
    });
  }

  /* ---------- 지역별 페이지: 검색·필터 + 지도 연동 ---------- */
  function initRegionFilter() {
    var form = document.getElementById("region-filter");
    var grid = document.getElementById("hospital-grid");
    var dataEl = document.getElementById("page-data");
    if (!form || !grid || !dataEl) return;
    var hospitals;
    try { hospitals = JSON.parse(dataEl.textContent).hospitals || []; } catch (e) { return; }
    var byCode = {};
    hospitals.forEach(function (h) { byCode[h.code] = h; });

    var $q = document.getElementById("rf-q");
    var $count = document.getElementById("region-count");
    var $empty = document.getElementById("region-empty");
    var chips = Array.prototype.slice.call(form.querySelectorAll(".chip[data-rfilter]"));
    var cards = Array.prototype.slice.call(grid.querySelectorAll(".hospital"));
    var now = kstNow();
    var filters = { open: false, sunday: false, late: false, only: false };

    function apply() {
      var q = ($q && $q.value || "").trim().toLowerCase();
      var codes = [];
      cards.forEach(function (card) {
        var h = byCode[card.getAttribute("data-code")];
        if (!h) return;
        var hit = true;
        if (q) {
          var hay = (h.name + " " + h.addr + " " + h.sigungu + " " + h.sido).toLowerCase();
          if (hay.indexOf(q) === -1) hit = false;
        }
        if (hit && filters.only && h.kind !== "달빛") hit = false;
        if (hit && filters.sunday && !h.hours.sun) hit = false;
        if (hit && filters.late && !closesLate(h, now)) hit = false;
        if (hit && filters.open && statusOf(h, now).state !== "open") hit = false;
        card.hidden = !hit;
        if (hit) codes.push(h.code);
      });
      if ($count) $count.innerHTML = "총 <b>" + codes.length + "</b>곳";
      if ($empty) $empty.hidden = codes.length > 0;
      chips.forEach(function (c) {
        var k = c.getAttribute("data-rfilter");
        c.setAttribute("aria-pressed", filters[k] ? "true" : "false");
      });
      document.dispatchEvent(new CustomEvent("ml-filter", { detail: { codes: codes } }));
    }

    if ($q) $q.addEventListener("input", apply);
    chips.forEach(function (c) {
      c.addEventListener("click", function () {
        var k = c.getAttribute("data-rfilter");
        filters[k] = !filters[k];
        apply();
      });
    });
    var reset = document.getElementById("rf-reset");
    if (reset) reset.addEventListener("click", function () {
      if ($q) $q.value = "";
      Object.keys(filters).forEach(function (k) { filters[k] = false; });
      apply();
    });
    apply();
  }

  // 지도·상태 배지가 공통으로 쓰는 계산 함수를 밖으로 내보낸다 (static/map.js)
  window.ML = {
    kstNow: kstNow,
    hoursFor: hoursFor,
    statusOf: statusOf,
    fmtRange: fmtRange,
    parseRange: parseRange,
    closesLate: closesLate,
    hoursRows: hoursRows,
    esc: esc
  };

  document.addEventListener("DOMContentLoaded", function () {
    initStatusSlots();
    initIndex();
    initRegionFilter();
  });
})();
