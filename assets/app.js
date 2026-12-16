// 이거, 어디에 버릴까요? (BinScan) — 프론트엔드
// 사진(또는 품목 이름, 쉼표로 여러 품목)을 /api/classify로 보내고, 품목별 판정 카드를 그린다.
// 모든 판단은 서버의 규칙 데이터에서 온다. 이 파일은 화면·언어 전환·지역 전환만 담당한다.

const $ = (id) => document.getElementById(id);
const photoInput = $("photo");
const preview = $("preview");
const goBtn = $("go");
const manualInput = $("manual");
const manualBtn = $("manualGo");
const statusEl = $("status");
const resultEl = $("result");
const itemsEl = $("items");
const regionSelect = $("region");
const regionInfoEl = $("regionInfo");
const metaEl = $("meta");
const statsEl = $("stats");
const langBtns = Array.from(document.querySelectorAll(".lang-btn"));
const STAT_KEY = "binscan.stats.v1";

const CATEGORY_EN = {
  "재활용": "Recycle",
  "종량제": "Paid Waste Bag",
  "확인 필요": "Needs Check",
  "전용 수거함": "Special Bin",
  "음식물": "Food Waste",
};

const MATERIAL_EN = {
  "페트": "PET", "종이": "Paper", "종이팩": "Carton", "유리": "Glass", "금속": "Metal",
  "알루미늄": "Aluminum", "철": "Steel", "플라스틱": "Plastic", "비닐": "Vinyl/film",
  "필름": "Film", "스티로폼": "Styrofoam", "발포수지": "Foam", "복합재질": "Mixed material",
  "기타": "Other", "부직포": "Non-woven fabric", "전자": "Electronics", "배터리": "Battery",
  "가스": "Gas", "의약품": "Medicine", "액체": "Liquid", "기름": "Oil", "음식물": "Food",
  "섬유": "Textile", "도자기": "Ceramic", "골판지": "Cardboard", "액상": "Liquid carton",
};

const I18N = {
  ko: {
    docTitle: "이거, 어디에 버릴까요?",
    brand: "어디버림",
    title: "이거, 어디에 버릴까요?",
    sub: "사진을 찍거나 품목을 검색해 보세요. 우리 동네 분리배출 방법을 알려드릴게요.",
    metaLoading: "규칙 데이터 불러오는 중…",
    metaError: "규칙 정보를 불러오지 못했어요 (오프라인일 수 있어요)",
    metaLine: (m, cats) =>
      `규칙 ${m.rules_count}개 (${cats}) · ${m.rules_source} · ${m.rules_updated} 기준 · ` +
      (m.key_configured ? "사진 판정 사용" : "사진 판정 키 미설정(직접 입력 가능)") +
      ` · 지역 ${m.regions_count}곳`,
    regionLabel: "지역",
    regionSeoul: "서울특별시",
    regionBusan: "부산광역시",
    regionIncheon: "인천광역시",
    regionDaegu: "대구광역시",
    regionDaejeon: "대전광역시",
    regionGwangju: "광주광역시",
    regionSuwon: "수원시",
    regionOther: "기타 지역 (지자체 확인 필요)",
    regionInfoTitle: "이 지역의 분리배출 차이",
    regionSourcesTitle: "공식 출처",
    regionUpdated: "확인 기준일",
    regionApplied: (name) => `📍 ${name} 규칙 적용`,
    regionUnsupported: (name) => `📍 ${name} · 지역별 규칙 없음`,
    viewDetails: "자세한 설명 보기",
    hideDetails: "접기",
    shootText: "사진 찍기 / 고르기",
    previewAlt: "선택한 사진 미리보기",
    contentsLabel: "내용물 상태",
    clean: "깨끗해요",
    soiled: "헹구기 번거로워요",
    judgeBtn: "판정하기",
    manualLabel: "사진 없이 품목 이름으로 찾기 (쉼표로 여러 품목)",
    manualPlaceholder: "예: 투명 페트병, 컵라면 용기, 나무젓가락",
    manualBtn: "판정",
    preparing: "사진 준비 중…",
    ready: "준비됐어요. 판정하기를 눌러 주세요.",
    judging: "판정 중… (3초)",
    searching: "규칙에서 찾는 중…",
    rejudging: "선택한 지역 기준으로 다시 판정 중…",
    judgeFailed: "판정에 실패했어요",
    networkError: "연결에 실패했어요. 잠시 후 다시 시도해 주세요.",
    noResult: "인식 결과 없음",
    materialsLabel: "재질 후보",
    confidence: "확신도",
    itemSoiledLabel: "헹구기 번거로워요",
    noteLocalVariation: "지역에 따라 수거 방법이 다를 수 있어요",
    noteDemo: "데모 응답(서버에 AI 키 없음)",
    noteManual: "품목명 직접 입력",
    rulePrefix: "규칙",
    guidelinesPrefix: "기준",
    statsTitle: "내가 헷갈린 품목 TOP3",
    statsEmpty: "아직 기록이 없어요",
    statsHint: "이 기기에만 저장됩니다. 같은 실수를 줄이는 데 씁니다.",
    statsCount: (label, n) => `${label} — ${n}번`,
    footer: "규칙 기준: 환경부 분리배출 가이드와 7개 지자체 공식 안내 요약 · 기준일 2026-12-16. 수거 요일·방법은 지자체마다 다를 수 있어요. 최종 확인은 관할 구청 안내.",
  },
  en: {
    docTitle: "Where should I throw this?",
    brand: "WhereToThrow",
    title: "Where should I throw this?",
    sub: "Take a photo or search an item. I'll show you how to recycle it in your neighborhood.",
    metaLoading: "Loading rule data…",
    metaError: "Could not load rule information (you may be offline)",
    metaLine: (m, cats) =>
      `${m.rules_count} rules (${cats}) · ${m.rules_source_en || m.rules_source} · updated ${m.rules_updated} · ` +
      (m.key_configured ? "photo verdict on" : "photo key not set (typed lookup available)") +
      ` · ${m.regions_count} regions`,
    regionLabel: "Region",
    regionSeoul: "Seoul",
    regionBusan: "Busan",
    regionIncheon: "Incheon",
    regionDaegu: "Daegu",
    regionDaejeon: "Daejeon",
    regionGwangju: "Gwangju",
    regionSuwon: "Suwon",
    regionOther: "Other region (check your local office)",
    regionInfoTitle: "Local disposal differences",
    regionSourcesTitle: "Official sources",
    regionUpdated: "Checked",
    regionApplied: (name) => `📍 ${name} rules applied`,
    regionUnsupported: (name) => `📍 ${name} · no local rules`,
    viewDetails: "View details",
    hideDetails: "Hide details",
    shootText: "Take / choose a photo",
    previewAlt: "Selected photo preview",
    contentsLabel: "Contents condition",
    clean: "Clean",
    soiled: "Rinsing is a hassle",
    judgeBtn: "Get verdict",
    manualLabel: "Look up by item name without a photo (comma-separate several items)",
    manualPlaceholder: "e.g. clear PET bottle, cup noodle container, wooden chopsticks",
    manualBtn: "Check",
    preparing: "Preparing photo…",
    ready: "Ready. Tap Get verdict.",
    judging: "Checking… (3 seconds)",
    searching: "Searching the rules…",
    rejudging: "Re-judging for the selected region…",
    judgeFailed: "Verdict failed",
    networkError: "Connection failed. Please try again in a moment.",
    noResult: "No result",
    materialsLabel: "Material candidates",
    confidence: "confidence",
    itemSoiledLabel: "Rinsing is a hassle",
    noteLocalVariation: "Collection rules may vary by district",
    noteDemo: "Demo response (no AI key on server)",
    noteManual: "Typed item name",
    rulePrefix: "Rule",
    guidelinesPrefix: "Guidelines",
    statsTitle: "My confusing items TOP 3",
    statsEmpty: "No records yet",
    statsHint: "Stored on this device only. Used to stop repeating the same mistake.",
    statsCount: (label, n) => `${label} — ${n}×`,
    footer: "Rule sources: Ministry of Environment separation guide and official guidance from 7 local governments · rules updated 2026-12-16. Collection days and methods differ by municipality; confirm with your district office.",
  },
};

let lang = "ko";
let imageBase64 = "";
let imageMime = "image/jpeg";
let metaData = null;
let metaFailed = false;
let lastData = null;
let itemSoiled = [];
let itemDetailsOpen = [];
let regionInfoOpen = false;
let statsData = {};

function t(key) {
  return I18N[lang][key];
}

function setStatus(key, raw) {
  statusEl.dataset.key = key || "";
  if (key) statusEl.textContent = t(key);
  else statusEl.textContent = raw || "";
}

function refreshStatus() {
  const key = statusEl.dataset.key;
  if (key) statusEl.textContent = t(key);
}

function applyStatic() {
  document.documentElement.lang = lang;
  document.title = t("docTitle");
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.dataset.i18n;
    if (I18N[lang][key] != null) el.textContent = I18N[lang][key];
  });
  document.querySelectorAll("[data-i18n-html]").forEach((el) => {
    const key = el.dataset.i18nHtml;
    if (I18N[lang][key] != null) el.innerHTML = I18N[lang][key];
  });
  manualInput.placeholder = t("manualPlaceholder");
  preview.alt = t("previewAlt");
  langBtns.forEach((btn) => {
    const active = btn.dataset.lang === lang;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", active ? "true" : "false");
  });
  refreshStatus();
}

function setLang(next) {
  if (next !== "ko" && next !== "en") return;
  lang = next;
  applyStatic();
  renderMeta();
  renderRegionInfo();
  renderStats();
  if (lastData) renderItems();
}

// 긴 변 1024px로 줄여 업로드 크기를 줄인다(모바일 데이터·서버 시간 절약)
function resizeToBase64(file) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      URL.revokeObjectURL(url);
      const max = 1024;
      const scale = Math.min(1, max / Math.max(img.width, img.height));
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(img.width * scale);
      canvas.height = Math.round(img.height * scale);
      canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
      const dataUrl = canvas.toDataURL("image/jpeg", 0.82);
      resolve({ base64: dataUrl.split(",")[1], mime: "image/jpeg", dataUrl });
    };
    img.onerror = () => reject(new Error(lang === "ko" ? "이미지를 읽지 못했어요" : "Could not read the image"));
    img.src = url;
  });
}

photoInput.addEventListener("change", async () => {
  const file = photoInput.files && photoInput.files[0];
  if (!file) return;
  try {
    setStatus("preparing");
    const { base64, mime, dataUrl } = await resizeToBase64(file);
    imageBase64 = base64;
    imageMime = mime;
    preview.src = dataUrl;
    preview.hidden = false;
    goBtn.disabled = false;
    setStatus("ready");
  } catch (err) {
    setStatus("", err.message);
  }
});

function badgeClass(category) {
  if (!category) return "";
  if (category.includes("재활용")) return "good";
  if (category.includes("종량제")) return "warn";
  return "bad";
}

function region() {
  return regionSelect.value;
}

function soiled() {
  return document.querySelector('input[name="soiled"]:checked').value === "true";
}

function renderMeta() {
  if (metaData) {
    const cats = Object.entries(metaData.categories || {})
      .map(([k, v]) => `${lang === "ko" ? k : (CATEGORY_EN[k] || k)} ${v}`)
      .join(" · ");
    metaEl.textContent = t("metaLine")(metaData, cats);
  } else if (metaFailed) {
    metaEl.textContent = t("metaError");
  } else {
    metaEl.textContent = t("metaLoading");
  }
}

function renderRegionInfo() {
  regionInfoEl.innerHTML = "";
  if (!metaData) {
    regionInfoEl.hidden = true;
    return;
  }
  const name = region();
  const info = (metaData.regions || []).find((r) => r.name === name);
  if (!info) {
    regionInfoEl.hidden = true;
    return;
  }
  regionInfoEl.hidden = false;

  // 접힌 상태: 한 줄 요약(지역명 + 규칙 적용) + "자세한 설명 보기" 토글
  const regionName = lang === "ko" ? info.name : (info.name_en || info.name);
  const headLine = info.supported ? t("regionApplied")(regionName) : t("regionUnsupported")(regionName);
  const toggle = document.createElement("button");
  toggle.type = "button";
  toggle.className = "region-toggle" + (regionInfoOpen ? " open" : "");
  toggle.setAttribute("aria-expanded", regionInfoOpen ? "true" : "false");
  toggle.setAttribute("aria-controls", "regionInfoBody");
  const toggleText = document.createElement("span");
  toggleText.className = "region-toggle-text";
  toggleText.textContent = `${headLine} · ${t(regionInfoOpen ? "hideDetails" : "viewDetails")}`;
  toggle.appendChild(toggleText);
  const caret = document.createElement("span");
  caret.className = "region-toggle-caret";
  caret.setAttribute("aria-hidden", "true");
  caret.textContent = "▾";
  toggle.appendChild(caret);
  toggle.addEventListener("click", () => {
    regionInfoOpen = !regionInfoOpen;
    renderRegionInfo();
  });
  regionInfoEl.appendChild(toggle);

  const bodyEl = document.createElement("div");
  bodyEl.id = "regionInfoBody";
  bodyEl.className = "region-info-body";
  bodyEl.hidden = !regionInfoOpen;
  regionInfoEl.appendChild(bodyEl);

  const title = document.createElement("h4");
  title.className = "region-info-title";
  title.textContent = t("regionInfoTitle");
  bodyEl.appendChild(title);

  const summary = document.createElement("p");
  summary.className = "region-summary";
  summary.textContent = lang === "ko" ? info.summary : (info.summary_en || info.summary);
  bodyEl.appendChild(summary);

  const notes = (lang === "ko" ? info.notes : (info.notes_en || info.notes)) || [];
  if (notes.length) {
    const ul = document.createElement("ul");
    ul.className = "region-notes";
    notes.forEach((n) => {
      const li = document.createElement("li");
      li.textContent = n;
      ul.appendChild(li);
    });
    bodyEl.appendChild(ul);
  }

  const sources = (info.sources || []).filter((s) => s && s.url);
  if (sources.length) {
    const st = document.createElement("p");
    st.className = "region-sources-title";
    st.textContent = t("regionSourcesTitle");
    bodyEl.appendChild(st);
    const ul = document.createElement("ul");
    ul.className = "region-sources";
    sources.forEach((s) => {
      const li = document.createElement("li");
      const a = document.createElement("a");
      a.href = s.url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = lang === "ko" ? s.label : (s.label_en || s.label);
      li.appendChild(a);
      if (s.date) {
        const span = document.createElement("span");
        span.className = "source-date";
        span.textContent = ` (${s.date})`;
        li.appendChild(span);
      }
      ul.appendChild(li);
    });
    bodyEl.appendChild(ul);
  }

  if (info.supported && info.updated) {
    const upd = document.createElement("p");
    upd.className = "region-updated";
    upd.textContent = `${t("regionUpdated")} ${info.updated}`;
    bodyEl.appendChild(upd);
  }
}

function buildItemCard(item, index) {
  const st = (item.variants && item.variants[itemSoiled[index] ? "soiled" : "clean"]) || item;
  const card = document.createElement("article");
  card.className = "card item-card";

  const head = document.createElement("div");
  head.className = "item-head";
  const badge = document.createElement("span");
  const catKo = st.category || "확인 필요";
  badge.textContent = lang === "ko" ? catKo : (st.category_en || CATEGORY_EN[catKo] || catKo);
  badge.className = "badge " + badgeClass(catKo);
  head.appendChild(badge);

  const h2 = document.createElement("h2");
  h2.textContent = lang === "ko"
    ? (item.item_name || t("noResult"))
    : (item.item_name_en || item.item_name || t("noResult"));
  head.appendChild(h2);
  card.appendChild(head);

  const steps = lang === "ko" ? (st.steps || []) : ((st.steps_en && st.steps_en.length) ? st.steps_en : (st.steps || []));

  // 기본 화면: 1줄 요약(첫 단계)만 보여 주고, 긴 단계·주의·출처는 "자세한 설명 보기" 안에 둔다.
  const summary = document.createElement("p");
  summary.className = "item-summary";
  summary.textContent = steps[0] || "";
  card.appendChild(summary);

  const soilLabel = document.createElement("label");
  soilLabel.className = "item-soil" + (itemSoiled[index] ? " on" : "");
  const cb = document.createElement("input");
  cb.type = "checkbox";
  cb.checked = !!itemSoiled[index];
  cb.addEventListener("change", () => {
    itemSoiled[index] = cb.checked;
    renderItems();
  });
  const soilText = document.createElement("span");
  soilText.textContent = t("itemSoiledLabel");
  soilLabel.appendChild(cb);
  soilLabel.appendChild(soilText);
  card.appendChild(soilLabel);

  const open = !!itemDetailsOpen[index];
  const detailsToggle = document.createElement("button");
  detailsToggle.type = "button";
  detailsToggle.className = "details-toggle" + (open ? " open" : "");
  detailsToggle.setAttribute("aria-expanded", open ? "true" : "false");
  detailsToggle.textContent = t(open ? "hideDetails" : "viewDetails");
  card.appendChild(detailsToggle);

  const details = document.createElement("div");
  details.className = "item-details";
  details.hidden = !open;
  card.appendChild(details);

  detailsToggle.addEventListener("click", () => {
    itemDetailsOpen[index] = !itemDetailsOpen[index];
    const nowOpen = itemDetailsOpen[index];
    details.hidden = !nowOpen;
    detailsToggle.setAttribute("aria-expanded", nowOpen ? "true" : "false");
    detailsToggle.textContent = t(nowOpen ? "hideDetails" : "viewDetails");
    detailsToggle.classList.toggle("open", nowOpen);
  });

  const mats = (item.materials || []).filter(Boolean);
  if (mats.length) {
    const pMats = document.createElement("p");
    pMats.className = "materials";
    const shown = lang === "ko" ? mats : mats.map((m) => MATERIAL_EN[m] || m);
    const conf = item.confidence ? ` (${t("confidence")} ${Math.round(item.confidence * 100)}%)` : "";
    pMats.textContent = `${t("materialsLabel")}: ${shown.join(" · ")}${conf}`;
    details.appendChild(pMats);
  }

  const ol = document.createElement("ol");
  ol.className = "steps";
  steps.forEach((s) => {
    const li = document.createElement("li");
    li.textContent = s;
    ol.appendChild(li);
  });
  details.appendChild(ol);

  const cautions = lang === "ko" ? (st.cautions || []) : (st.cautions_en || []);
  if (cautions.length) {
    const ul = document.createElement("ul");
    ul.className = "cautions";
    cautions.forEach((c) => {
      const li = document.createElement("li");
      li.textContent = c;
      ul.appendChild(li);
    });
    details.appendChild(ul);
  }

  const pSrc = document.createElement("p");
  pSrc.className = "source";
  const notes = [];
  if (st.local_variation) notes.push(t("noteLocalVariation"));
  if (lastData.mode === "demo") notes.push(t("noteDemo"));
  if (lastData.mode === "manual") notes.push(t("noteManual"));
  if (st.rule_id) notes.push(`${t("rulePrefix")} ${st.rule_id}`);
  if (lastData.rules_updated) notes.push(`${t("guidelinesPrefix")} ${lastData.rules_updated}`);
  const srcText = lang === "ko" ? st.source : (st.source_en || st.source);
  pSrc.textContent = [srcText, ...notes].filter(Boolean).join(" · ");
  details.appendChild(pSrc);

  return card;
}

function renderItems() {
  if (!lastData) {
    resultEl.hidden = true;
    itemsEl.innerHTML = "";
    return;
  }
  const items = (lastData.items && lastData.items.length) ? lastData.items : [lastData];
  itemsEl.innerHTML = "";
  items.forEach((item, i) => itemsEl.appendChild(buildItemCard(item, i)));
  resultEl.hidden = false;
}

function renderResults(data, opts = {}) {
  lastData = data;
  const items = (data.items && data.items.length) ? data.items : [data];
  const prevOpen = itemDetailsOpen;
  itemSoiled = items.map((it) => !!it.soiled);
  itemDetailsOpen = items.map((_, i) => (opts.keepDetails ? !!prevOpen[i] : false));
  renderItems();
  if (opts.scroll !== false) {
    resultEl.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

function readStats() {
  try { return JSON.parse(localStorage.getItem(STAT_KEY) || "{}"); } catch { return {}; }
}

function statLabel(key) {
  if (lang === "ko") return key;
  const m = key.match(/^(.*) \(([^()]*)\)$/);
  if (m && CATEGORY_EN[m[2]]) return `${m[1]} (${CATEGORY_EN[m[2]]})`;
  return key;
}

function renderStats() {
  statsData = readStats();
  const rows = Object.entries(statsData).sort((a, b) => b[1] - a[1]).slice(0, 3);
  statsEl.innerHTML = "";
  if (!rows.length) {
    const li = document.createElement("li");
    li.className = "empty";
    li.textContent = t("statsEmpty");
    statsEl.appendChild(li);
    return;
  }
  rows.forEach(([name, count]) => {
    const li = document.createElement("li");
    li.textContent = t("statsCount")(statLabel(name), count);
    statsEl.appendChild(li);
  });
}

function bumpStats(name, category) {
  if (!name) return;
  const stats = readStats();
  const key = `${name} (${category || "확인 필요"})`;
  stats[key] = (stats[key] || 0) + 1;
  localStorage.setItem(STAT_KEY, JSON.stringify(stats));
  renderStats();
}

function errorText(data, fallback) {
  if (!data) return fallback;
  if (lang === "en") return data.error_en || data.error || fallback;
  return data.error || fallback;
}

async function judge(payload, pendingKey) {
  setStatus(pendingKey);
  try {
    const res = await fetch("/api/classify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...payload, region: region(), soiled: soiled() }),
    });
    const data = await res.json();
    if (!res.ok || data.error) throw new Error(errorText(data, t("judgeFailed")));
    renderResults(data, { scroll: true });
    (data.items || []).forEach((it) => bumpStats(it.item_name, it.category));
    setStatus("");
  } catch (err) {
    const msg = err && err.message === "Failed to fetch" ? t("networkError") : (err && err.message ? err.message : t("networkError"));
    setStatus("", msg);
  }
}

async function rejudgeForRegion() {
  if (!lastData) return;
  const items = (lastData.items || []).map((it, i) => ({
    name: it.item_name,
    name_en: it.item_name_en || "",
    materials: it.materials || [],
    confidence: it.confidence || 0,
    visible_text: it.visible_text || "",
    reason: it.reason || "",
    soiled: !!itemSoiled[i],
  }));
  if (!items.length) return;
  setStatus("rejudging");
  try {
    const res = await fetch("/api/classify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ items, region: region(), mode: lastData.mode }),
    });
    const data = await res.json();
    if (!res.ok || data.error) throw new Error(errorText(data, t("judgeFailed")));
    renderResults(data, { scroll: false, keepDetails: true });
    setStatus("");
  } catch (err) {
    const msg = err && err.message === "Failed to fetch" ? t("networkError") : (err && err.message ? err.message : t("networkError"));
    setStatus("", msg);
  }
}

regionSelect.addEventListener("change", () => {
  regionInfoOpen = false;
  renderRegionInfo();
  rejudgeForRegion();
});

goBtn.addEventListener("click", async () => {
  if (!imageBase64) return;
  goBtn.disabled = true;
  await judge({ image_base64: imageBase64, mime: imageMime }, "judging");
  goBtn.disabled = false;
});

async function judgeByText() {
  const name = manualInput.value.trim();
  if (!name) {
    manualInput.focus();
    return;
  }
  manualBtn.disabled = true;
  await judge({ item_name: name }, "searching");
  manualBtn.disabled = false;
}

manualBtn.addEventListener("click", judgeByText);
manualInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    e.preventDefault();
    judgeByText();
  }
});

langBtns.forEach((btn) => {
  btn.addEventListener("click", () => setLang(btn.dataset.lang));
});

// 규칙·지역 데이터 출처 표시 — "근거를 보여 준다"는 원칙의 화면 쪽 구현
(async () => {
  try {
    const res = await fetch("/api/meta");
    const meta = await res.json();
    if (!res.ok) throw new Error("meta");
    metaData = meta;
    metaFailed = false;
    renderMeta();
    renderRegionInfo();
  } catch {
    metaFailed = true;
    renderMeta();
  }
})();

applyStatic();
renderMeta();
renderStats();
