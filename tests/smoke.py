"""Keyless smoke test for BinScan (no Gemini key, no network calls to the model).

  python3 tests/smoke.py

Covers: rule-file integrity, English field completeness, region data integrity,
rule matching over the 20-item eval set, the soiled branch, multi-item typed input,
per-item soiled variants, bilingual verdicts, region overrides (7 cities + other),
vision-response normalisation (old single object / new array), the "we do not know"
path, demo mode, and the real HTTP surface of dev_server.
"""
from __future__ import annotations

import csv
import json
import os
import pathlib
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "api"))
import classify as core  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'OK  ' if cond else 'FAIL'} {name}{' · ' + detail if detail else ''}")
    if not cond:
        failures.append(name)


# ---------- 1. rule data integrity ----------
rules = core.load_rules()
cats = {"재활용", "종량제", "전용 수거함", "음식물", "확인 필요"}
ids = [r["id"] for r in rules["rules"]]
check("규칙 24개 이상", len(ids) >= 24, f"{len(ids)}개")
check("규칙 id 중복 없음", len(ids) == len(set(ids)))
bad = [
    r["id"]
    for r in rules["rules"]
    if not r.get("steps") or not r.get("items") or not r.get("source") or r.get("category") not in cats
]
check("모든 규칙에 단계·키워드·출처·허용 카테고리", not bad, ", ".join(bad))
check("규칙 기준일 표기", bool(rules["meta"].get("updated")), rules["meta"]["updated"])
soiled_rules = [r["id"] for r in rules["rules"] if "soiled" in r]
check("오염도 분기 규칙 존재", len(soiled_rules) >= 3, ",".join(soiled_rules))

# ---------- 1b. English field completeness (26 rules) ----------
missing_en = []
parity_en = []
for r in rules["rules"]:
    for key in ("title_en", "source_en"):
        if not isinstance(r.get(key), str) or not r[key].strip():
            missing_en.append(f"{r['id']}.{key}")
    for key in ("steps_en", "cautions_en", "items_en"):
        if not isinstance(r.get(key), list):
            missing_en.append(f"{r['id']}.{key}")
    if not r.get("steps_en") or len(r.get("steps_en", [])) != len(r.get("steps", [])):
        parity_en.append(f"{r['id']}.steps_en")
    if len(r.get("cautions_en", [])) != len(r.get("cautions", [])):
        parity_en.append(f"{r['id']}.cautions_en")
    if "soiled" in r:
        s = r["soiled"]
        if not isinstance(s.get("steps_en"), list) or len(s["steps_en"]) != len(s.get("steps", [])):
            parity_en.append(f"{r['id']}.soiled.steps_en")
        if not isinstance(s.get("cautions_en"), list) or len(s["cautions_en"]) != len(s.get("cautions", [])):
            parity_en.append(f"{r['id']}.soiled.cautions_en")
check("26개 규칙 영어 필드 완전성(title_en·steps_en·cautions_en·source_en)", not missing_en, ", ".join(missing_en) or f"{len(ids)}/{len(ids)}")
check("영어 필드가 한국어 필드와 개수까지 일치(오염 분기 포함)", not parity_en, ", ".join(parity_en) or "parity OK")
check("메타 영어 출처·안내", bool(rules["meta"].get("source_en")) and bool(rules["meta"].get("note_en")))

# ---------- 1c. region data integrity ----------
regions = rules.get("regions", [])
region_names = [r["name"] for r in regions]
expected_regions = ["서울특별시", "부산광역시", "인천광역시", "대구광역시", "대전광역시", "광주광역시", "수원시"]
check("지역 규칙 7개 도시", region_names == expected_regions, ", ".join(region_names))
reg_bad = []
for reg in regions:
    for key in ("name_en", "summary", "summary_en", "updated"):
        if not str(reg.get(key) or "").strip():
            reg_bad.append(f"{reg.get('id')}.{key}")
    if not reg.get("notes") or len(reg.get("notes", [])) != len(reg.get("notes_en", [])):
        reg_bad.append(f"{reg.get('id')}.notes")
    if not reg.get("sources") or not any(s.get("url") for s in reg.get("sources", [])):
        reg_bad.append(f"{reg.get('id')}.sources")
    if not reg.get("overrides"):
        reg_bad.append(f"{reg.get('id')}.overrides")
    for rid, ov in reg.get("overrides", {}).items():
        if rid not in ids:
            reg_bad.append(f"{reg['id']}.{rid}:unknown")
        if len(ov.get("steps", [])) != len(ov.get("steps_en", [])) or not ov.get("steps_en"):
            reg_bad.append(f"{reg['id']}.{rid}.steps_en")
        if len(ov.get("cautions", [])) != len(ov.get("cautions_en", [])):
            reg_bad.append(f"{reg['id']}.{rid}.cautions_en")
        if not ov.get("source") or not ov.get("source_en"):
            reg_bad.append(f"{reg['id']}.{rid}.source_en")
check("지역별 안내·출처·영어 필드·품목 override 완전성", not reg_bad, ", ".join(reg_bad) or f"{len(regions)}개 지역")

# ---------- 2. eval set through the rule engine (keyless, item name given) ----------
with open(ROOT / "eval" / "test_items.csv", encoding="utf-8") as f:
    items = list(csv.DictReader(f))
misses = []
for item in items:
    payload = {
        "item_name": item["item"],
        "materials": [item["material"]] if item["material"] else [],
        "soiled": item["expected_rule_id"].endswith("-soiled"),
    }
    res = core.classify(payload)
    if res.get("rule_id") != item["expected_rule_id"]:
        misses.append(f"{item['no']}.{item['item']}→{res.get('rule_id')}")
    if res.get("category") != item["expected_category"]:
        misses.append(f"{item['no']}.{item['item']} 카테고리 {res.get('category')}")
check("20품목 규칙·카테고리 일치", not misses, ", ".join(misses) or "20/20")

# ---------- 3. verdict behaviour ----------
res = core.classify({"item_name": "투명 페트병", "materials": ["PET"]})
check("페트병 → 재활용", res["category"] == "재활용" and res["rule_id"] == "pet-clear")
check("단계 3개 이상 + 출처 표시", len(res["steps"]) >= 3 and bool(res["source"]), res["source"])
check("수동 판정 모드 표시", res["mode"] == "manual")
check(
    "단일 품목 응답에 영어 필드 포함",
    res.get("category_en") == "Recycle" and bool(res.get("steps_en")) and bool(res.get("source_en")) and bool(res.get("item_name_en")),
    f"{res.get('item_name_en')} / {res.get('category_en')}",
)

res = core.classify({"item_name": "컵라면 용기", "soiled": True})
check("오염된 컵라면 → 종량제", res["category"] == "종량제" and res["rule_id"] == "cup-noodle-soiled")
check("오염 분기 영어 카테고리", res.get("category_en") == "Paid Waste Bag" and bool(res.get("steps_en")))

res = core.classify({"item_name": "컵라면 용기", "soiled": False})
check("깨끗한 컵라면 → 재활용", res["category"] == "재활용" and res["rule_id"] == "cup-noodle")

res = core.classify({"item_name": "깨진 음료수병", "materials": ["유리"]})
check("깨진 유리병 → 종량제", res["category"] == "종량제" and res["rule_id"] == "glass-broken")

res = core.classify({"item_name": "우주선 연료 탱크"})
check("모르는 품목 → 확인 필요(지어내지 않음)", res["category"] == "확인 필요" and res["rule_id"] is None)
check("모르는 품목에 '확인 필요' 안내 포함", any("찾지 못했습니다" in s for s in res["steps"]))
check("모르는 품목 영어 안내 포함", res.get("category_en") == "Needs Check" and any("No disposal rule" in s for s in res.get("steps_en", [])))
res_chop = core.classify({"item_name": "나무젓가락"})
check(
    "규칙 없는 흔한 품목도 영어 표시 이름 제공",
    res_chop.get("item_name_en") == "Wooden chopsticks" and any("Wooden chopsticks" in s for s in res_chop.get("steps_en", [])),
    str(res_chop.get("item_name_en")),
)

# all five category labels in English
label_samples = {
    "재활용": "Recycle", "종량제": "Paid Waste Bag", "확인 필요": "Needs Check",
    "전용 수거함": "Special Bin", "음식물": "Food Waste",
}
check("카테고리 배지 영어 매핑 5종", all(core.category_en(k) == v for k, v in label_samples.items()))

# ---------- 3b. multi-item typed input ----------
res = core.classify({"item_name": "투명 페트병, 컵라면 용기, 나무젓가락"})
got_ids = [it.get("rule_id") for it in res.get("items", [])]
got_cats = [it.get("category") for it in res.get("items", [])]
check(
    "쉼표 다중 품목 3개 → 각각 판정",
    res.get("count") == 3 and got_ids == ["pet-clear", "cup-noodle", None] and got_cats == ["재활용", "재활용", "확인 필요"],
    f"{got_ids} / {got_cats}",
)
check("다중 품목 응답에 품목별 영어 제목", res["items"][0].get("item_name_en") == "Clear PET bottle" and res["items"][1].get("item_name_en") == "Cup noodle container")

res = core.classify({"item_name": "컵라면 용기, 배달 용기", "soiled": True})
check(
    "다중 품목 + 오염 토글 → 전부 종량제",
    [it["rule_id"] for it in res["items"]] == ["cup-noodle-soiled", "delivery-container-soiled"]
    and all(it["category"] == "종량제" for it in res["items"]),
)
check(
    "품목별 오염 토글용 clean/soiled 변형 제공",
    all(
        it.get("variants", {}).get("clean", {}).get("category") == "재활용"
        and it.get("variants", {}).get("soiled", {}).get("category") == "종량제"
        and it.get("can_soiled") is True
        for it in res["items"]
    ),
)
# a rule without a soiled branch still gets a soiled variant with the general caution
res_one = core.classify({"item_name": "투명 페트병"})
v = res_one["items"][0]["variants"]
check(
    "오염 분기 없는 품목도 토글 시 일반 주의 추가",
    v["soiled"]["category"] == "재활용" and any("종량제로 배출해야 할 수 있습니다" in c for c in v["soiled"]["cautions"])
    and any("paid waste bag" in c for c in v["soiled"]["cautions_en"]),
)
check("최대 5개 제한", core.classify({"item_name": "투명 페트병, 우유팩, 캔, 건전지, 마스크, 칫솔, 옷"})["count"] == 5)

res = core.classify({"item_name": "clear PET bottle, milk carton"})
check("영어 품목명 직접 입력도 매칭", [it["rule_id"] for it in res["items"]] == ["pet-clear", "paper-carton"], str([it["rule_id"] for it in res["items"]]))

# ---------- 3c. vision normalisation & multi-item photo path ----------
old_single = {"item_name": "투명 페트병", "materials": [{"name": "PET", "confidence": 0.9}], "confidence": 0.9}
check("구 단일 품목 비전 응답 호환", len(core.normalize_vision(old_single)) == 1 and core.normalize_vision(old_single)[0]["materials"] == ["PET"])
new_multi = [
    {"name": "배달 용기", "material_candidates": [{"name": "PP", "confidence": 0.8}], "confidence": 0.85},
    {"name": "비닐 뚜껑", "material_candidates": [{"name": "비닐", "confidence": 0.7}], "confidence": 0.7},
    {"name": "나무젓가락", "material_candidates": [], "confidence": 0.6},
]
norm = core.normalize_vision(new_multi)
check("신 다중 품목 배열 비전 응답 파싱", len(norm) == 3 and norm[0]["name"] == "배달 용기" and norm[0]["materials"] == ["PP"])
check("vision 응답 {\"items\": [...]} 래퍼 호환", len(core.normalize_vision({"items": new_multi})) == 3)
check("vision 응답 5개 초과 시 잘라냄", len(core.normalize_vision(new_multi * 3)) == 5)

with open(ROOT / "eval" / "test_items.csv", encoding="utf-8") as f:
    pass

# ---------- 3d. region-specific verdicts ----------
seoul_pet = core.classify({"item_name": "투명 페트병", "region": "서울특별시"})
daegu_pet = core.classify({"item_name": "투명 페트병", "region": "대구광역시"})
busan_pet = core.classify({"item_name": "투명 페트병", "region": "부산광역시"})
suwon_pet = core.classify({"item_name": "투명 페트병", "region": "수원시"})
step_ko = lambda r: " ".join(r["steps"])
step_en = lambda r: " ".join(r["steps_en"])
check("서울 투명페트병 → 목요일 요일제 안내", "목요일" in step_ko(seoul_pet) and "Thursday" in step_en(seoul_pet))
check("대구 투명페트병 → 지정요일(화/수) 안내", "화요일" in step_ko(daegu_pet) and "Tuesday" in step_en(daegu_pet))
check("부산 투명페트병 → 전용 수거함 안내", "전용 수거함" in step_ko(busan_pet) and "dedicated clear PET bin" in step_en(busan_pet) and "월요일" in " ".join(busan_pet["cautions"]))
check("수원 투명페트병 → 무인회수기 안내", "오이스터" in " ".join(suwon_pet["cautions"]) and "Oyster" in " ".join(suwon_pet["cautions_en"]))
check(
    "지역별 출처가 판정 카드에 반영",
    all(
        r["region"] in r["source"] and r["region_en"] in r["source_en"]
        for r in (seoul_pet, daegu_pet, busan_pet, suwon_pet)
    ),
    f"{seoul_pet['source']} / {daegu_pet['source']}",
)
check(
    "지역별 영어 단계가 서로 다름",
    len({step_en(seoul_pet), step_en(daegu_pet), step_en(busan_pet), step_en(suwon_pet)}) == 4,
)

# every region override actually shows up in a verdict
override_gaps = []
for reg in regions:
    for rid, ov in reg.get("overrides", {}).items():
        rule = next(r for r in rules["rules"] if r["id"] == rid)
        sample = rule["items"][0]
        out = core.classify({"item_name": sample, "region": reg["name"], "soiled": False})
        hit = next((it for it in out["items"] if it.get("rule_id") == rid), None)
        if not hit or hit["steps"] != ov["steps"] or hit["steps_en"] != ov["steps_en"] or hit["source"] != ov["source"]:
            override_gaps.append(f"{reg['id']}:{rid}")
check("모든 지역 override가 판정 결과에 반영", not override_gaps, ", ".join(override_gaps) or "7개 지역 전부")

# region notice info
meta_resp = core.meta_response()
region_names_meta = [r["name"] for r in meta_resp.get("regions", [])]
check("GET /api/meta 지역 목록(7개 도시 + 기타 지역)", all(n in region_names_meta for n in expected_regions + ["기타 지역"]), f"{len(region_names_meta)}개")
seoul_info = core.public_region_info(rules, "서울특별시")
check("지역 안내에 한·영 요약·차이·공식 출처", bool(seoul_info["summary_en"]) and len(seoul_info["notes_en"]) >= 4 and len(seoul_info["sources"]) >= 3)

res = core.classify({"item_name": "투명 페트병", "region": "기타 지역"})
check("타 지역 → 지자체 확인 주의", any("지자체" in c for c in res["cautions"]), " / ".join(res["cautions"])[:80])
check("타 지역 → local_variation", res["local_variation"] is True)
check("타 지역 영어 주의 포함", any("district office" in c for c in res.get("cautions_en", [])))

# region re-judge path (items payload, no model call)
res = core.classify({"items": [{"name": "투명 페트병", "soiled": False}, {"name": "컵라면 용기", "soiled": True}], "region": "대구광역시", "mode": "live"})
check(
    "지역 변경 재판정(items 경로) → 신규 호출 없이 지역 반영·오염 상태 유지",
    res["mode"] == "live" and res["region"] == "대구광역시" and "화요일" in " ".join(res["items"][0]["steps"])
    and res["items"][1]["category"] == "종량제" and res["items"][0]["category"] == "재활용",
)

# demo mode: image path without a key must still answer, and must say it is demo
os.environ.pop("GEMINI_API_KEY", None)
res = core.classify({"image_base64": "Zm9v", "mime": "image/jpeg"})
check("키 없음 → 데모 응답", res["mode"] == "demo" and res["category"] == "재활용", res.get("item_name", ""))
check("데모 응답도 items 배열 포함", isinstance(res.get("items"), list) and len(res["items"]) == 1)

# ---------- 4. HTTP surface (dev_server) ----------
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]

proc = subprocess.Popen(
    [sys.executable, str(ROOT / "dev_server.py")],
    env={**os.environ, "PORT": str(port)},
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)
base = f"http://127.0.0.1:{port}"
try:
    for _ in range(50):
        try:
            with urllib.request.urlopen(base + "/api/meta", timeout=1) as r:
                meta = json.loads(r.read())
            break
        except Exception:  # noqa: BLE001
            time.sleep(0.1)
    else:
        meta = {}

    check("GET /api/meta", meta.get("ok") is True and meta.get("rules_count", 0) >= 24, f"rules={meta.get('rules_count')}")
    check("meta에 출처·기준일", bool(meta.get("rules_source")) and bool(meta.get("rules_updated")))
    check("meta에 지역 수·지역 안내", meta.get("regions_count") == 7 and len(meta.get("regions", [])) == 8)
    check("meta에 영어 출처·카테고리", bool(meta.get("rules_source_en")) and meta.get("categories_en", {}).get("Recycle") == meta.get("categories", {}).get("재활용"))

    req = urllib.request.Request(
        base + "/api/classify",
        data=json.dumps({"item_name": "우유팩", "soiled": False}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        got = json.loads(r.read())
    check("POST /api/classify (직접 입력)", got.get("rule_id") == "paper-carton", str(got.get("category")))

    req = urllib.request.Request(
        base + "/api/classify",
        data=json.dumps({"item_name": "투명 페트병, 컵라면 용기, 나무젓가락", "region": "부산광역시"}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        got = json.loads(r.read())
    check("POST /api/classify (다중 품목)", got.get("count") == 3 and len(got.get("items", [])) == 3 and got["items"][1]["category_en"] == "Recycle")

    req = urllib.request.Request(
        base + "/api/classify",
        data=json.dumps({"items": [{"name": "음식물", "soiled": False}], "region": "서울특별시", "mode": "manual"}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        got = json.loads(r.read())
    check("POST /api/classify (items 지역 재판정)", got.get("region") == "서울특별시" and "RFID" in " ".join(got["items"][0]["steps"]))

    try:
        urllib.request.urlopen(
            urllib.request.Request(base + "/api/classify", data=b"{}", headers={"Content-Type": "application/json"}),
            timeout=5,
        )
        code = 200
    except urllib.error.HTTPError as exc:
        code = exc.code
    check("빈 요청 → 400", code == 400, str(code))

    with urllib.request.urlopen(base + "/", timeout=5) as r:
        html = r.read().decode()
    check("index.html 서빙", "이거, 어디에 버릴까요?" in html)
    check(
        "index.html 새 부제 문구",
        "사진을 찍거나 품목을 검색해 보세요. 우리 동네 분리배출 방법을 알려드릴게요." in html,
    )
    check(
        "index.html 히어로 헤더 구성(브랜드·아이콘·라벨)",
        all(s in html for s in ("class=\"hero\"", "class=\"brand-icon\"", "어디버림", "WHERE TO RECYCLE?", "hero-divider")),
    )
    with urllib.request.urlopen(base + "/assets/app.js", timeout=5) as r:
        js = r.read().decode()
    check(
        "app.js 한·영 제목·부제 문구",
        all(
            s in js
            for s in (
                "이거, 어디에 버릴까요?",
                "Where should I throw this?",
                "어디버림",
                "WhereToThrow",
                "사진을 찍거나 품목을 검색해 보세요. 우리 동네 분리배출 방법을 알려드릴게요.",
                "Take a photo or search an item. I'll show you how to recycle it in your neighborhood.",
            )
        ),
    )
    check("index.html에 직접 입력 UI", 'id="manual"' in html)
    check("index.html KO|EN 토글", 'data-lang="ko"' in html and 'data-lang="en"' in html)
    check("index.html 지역 선택 확장", all(n in html for n in expected_regions) and 'id="regionInfo"' in html)
finally:
    proc.terminate()
    proc.wait(timeout=5)

print()
if failures:
    print(f"실패 {len(failures)}건: {failures}")
    raise SystemExit(1)
print("전체 통과")
