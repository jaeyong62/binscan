// 버리기 전 3초 — 프론트엔드
// 사진(또는 품목 이름)을 /api/classify로 보내고, 판정 카드를 그린다.
// 모든 판단은 서버의 규칙 데이터에서 온다. 이 파일은 화면만 담당한다.

const $ = (id) => document.getElementById(id);
const photoInput = $("photo");
const preview = $("preview");
const goBtn = $("go");
const manualInput = $("manual");
const manualBtn = $("manualGo");
const statusEl = $("status");
const resultEl = $("result");
const STAT_KEY = "binscan.stats.v1";

let imageBase64 = "";
let imageMime = "image/jpeg";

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
    img.onerror = () => reject(new Error("이미지를 읽지 못했어요"));
    img.src = url;
  });
}

photoInput.addEventListener("change", async () => {
  const file = photoInput.files && photoInput.files[0];
  if (!file) return;
  try {
    statusEl.textContent = "사진 준비 중…";
    const { base64, mime, dataUrl } = await resizeToBase64(file);
    imageBase64 = base64;
    imageMime = mime;
    preview.src = dataUrl;
    preview.hidden = false;
    goBtn.disabled = false;
    statusEl.textContent = "준비됐어요. 판정하기를 눌러 주세요.";
  } catch (err) {
    statusEl.textContent = err.message;
  }
});

function badgeClass(category) {
  if (!category) return "";
  if (category.includes("재활용")) return "good";
  if (category.includes("종량제")) return "warn";
  return "bad";
}

function region() {
  return $("region").value;
}

function soiled() {
  return document.querySelector('input[name="soiled"]:checked').value === "true";
}

function render(data) {
  $("badge").textContent = data.category || "확인 필요";
  $("badge").className = "badge " + badgeClass(data.category);
  $("item").textContent = data.item_name || "인식 결과 없음";

  const mats = (data.materials || []).filter(Boolean);
  $("materials").textContent = mats.length
    ? "재질 후보: " + mats.join(" · ") + (data.confidence ? ` (확신도 ${Math.round(data.confidence * 100)}%)` : "")
    : "";

  const steps = $("steps");
  steps.innerHTML = "";
  (data.steps || []).forEach((s) => {
    const li = document.createElement("li");
    li.textContent = s;
    steps.appendChild(li);
  });

  const cautions = $("cautions");
  cautions.innerHTML = "";
  (data.cautions || []).forEach((c) => {
    const li = document.createElement("li");
    li.textContent = c;
    cautions.appendChild(li);
  });

  const notes = [];
  if (data.local_variation) notes.push("지역에 따라 수거 방법이 다를 수 있어요");
  if (data.mode === "demo") notes.push("데모 응답(서버에 AI 키 없음)");
  if (data.mode === "manual") notes.push("품목명 직접 입력");
  if (data.rule_id) notes.push(`규칙 ${data.rule_id}`);
  if (data.rules_updated) notes.push(`기준 ${data.rules_updated}`);
  $("source").textContent = [data.source, ...notes].filter(Boolean).join(" · ");

  resultEl.hidden = false;
  resultEl.scrollIntoView({ behavior: "smooth", block: "start" });
}

function readStats() {
  try { return JSON.parse(localStorage.getItem(STAT_KEY) || "{}"); } catch { return {}; }
}

function renderStats() {
  const stats = readStats();
  const rows = Object.entries(stats).sort((a, b) => b[1] - a[1]).slice(0, 3);
  const ol = $("stats");
  ol.innerHTML = "";
  if (!rows.length) {
    ol.innerHTML = '<li class="empty">아직 기록이 없어요</li>';
    return;
  }
  rows.forEach(([name, count]) => {
    const li = document.createElement("li");
    li.textContent = `${name} — ${count}번`;
    ol.appendChild(li);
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

async function judge(payload, pendingText) {
  statusEl.textContent = pendingText;
  try {
    const res = await fetch("/api/classify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...payload, region: region(), soiled: soiled() }),
    });
    const data = await res.json();
    if (!res.ok || data.error) throw new Error(data.error || "판정에 실패했어요");
    render(data);
    bumpStats(data.item_name, data.category);
    statusEl.textContent = "";
  } catch (err) {
    statusEl.textContent = err.message;
  }
}

goBtn.addEventListener("click", async () => {
  if (!imageBase64) return;
  goBtn.disabled = true;
  await judge({ image_base64: imageBase64, mime: imageMime }, "판정 중… (3초)");
  goBtn.disabled = false;
});

async function judgeByText() {
  const name = manualInput.value.trim();
  if (!name) {
    manualInput.focus();
    return;
  }
  manualBtn.disabled = true;
  await judge({ item_name: name }, "규칙에서 찾는 중…");
  manualBtn.disabled = false;
}

manualBtn.addEventListener("click", judgeByText);
manualInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    e.preventDefault();
    judgeByText();
  }
});

// 규칙 데이터 출처 표시 — "근거를 보여 준다"는 원칙의 화면 쪽 구현
(async () => {
  try {
    const res = await fetch("/api/meta");
    const meta = await res.json();
    if (!res.ok) throw new Error("meta");
    const cats = Object.entries(meta.categories || {})
      .map(([k, v]) => `${k} ${v}`)
      .join(" · ");
    $("meta").textContent =
      `규칙 ${meta.rules_count}개 (${cats}) · ${meta.rules_source} · ${meta.rules_updated} 기준 · ` +
      (meta.key_configured ? "사진 판정 사용" : "사진 판정 키 미설정(직접 입력 가능)");
  } catch {
    $("meta").textContent = "규칙 정보를 불러오지 못했어요 (오프라인일 수 있어요)";
  }
})();

renderStats();
