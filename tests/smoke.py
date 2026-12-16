"""Keyless smoke test for BinScan (no Gemini key, no network calls to the model).

  python3 tests/smoke.py

Covers: rule-file integrity, rule matching over the 20-item eval set, the soiled branch,
the "we do not know" path, region handling, demo mode, and the real HTTP surface of
dev_server (/api/meta, /api/classify, static index.html).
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

res = core.classify({"item_name": "컵라면 용기", "soiled": True})
check("오염된 컵라면 → 종량제", res["category"] == "종량제" and res["rule_id"] == "cup-noodle-soiled")

res = core.classify({"item_name": "컵라면 용기", "soiled": False})
check("깨끗한 컵라면 → 재활용", res["category"] == "재활용" and res["rule_id"] == "cup-noodle")

res = core.classify({"item_name": "깨진 음료수병", "materials": ["유리"]})
check("깨진 유리병 → 종량제", res["category"] == "종량제" and res["rule_id"] == "glass-broken")

res = core.classify({"item_name": "우주선 연료 탱크"})
check("모르는 품목 → 확인 필요(지어내지 않음)", res["category"] == "확인 필요" and res["rule_id"] is None)
check("모르는 품목에 '확인 필요' 안내 포함", any("찾지 못했습니다" in s for s in res["steps"]))

res = core.classify({"item_name": "투명 페트병", "region": "기타 지역"})
check("타 지역 → 지자체 확인 주의", any("지자체" in c for c in res["cautions"]), " / ".join(res["cautions"])[:80])
check("타 지역 → local_variation", res["local_variation"] is True)

# demo mode: image path without a key must still answer, and must say it is demo
os.environ.pop("GEMINI_API_KEY", None)
res = core.classify({"image_base64": "Zm9v", "mime": "image/jpeg"})
check("키 없음 → 데모 응답", res["mode"] == "demo" and res["category"] == "재활용", res.get("item_name", ""))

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

    req = urllib.request.Request(
        base + "/api/classify",
        data=json.dumps({"item_name": "우유팩", "soiled": False}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        got = json.loads(r.read())
    check("POST /api/classify (직접 입력)", got.get("rule_id") == "paper-carton", str(got.get("category")))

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
    check("index.html 서빙", "버리기 전 3초" in html)
    check("index.html에 직접 입력 UI", 'id="manual"' in html)
finally:
    proc.terminate()
    proc.wait(timeout=5)

print()
if failures:
    print(f"실패 {len(failures)}건: {failures}")
    raise SystemExit(1)
print("전체 통과")
