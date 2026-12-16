"""Measure the rule engine against eval/test_items.csv.

Two modes:

  python3 eval/run_eval.py                # keyless: item names from the CSV (rule engine only)
  python3 eval/run_eval.py --photos DIR   # real photos: DIR/01.jpg ... (needs GEMINI_API_KEY)

The keyless run answers one honest question: *given the correct item name*, does the rule
engine return the right category and rule? That separates rule errors from vision errors, and
it is reproducible by a judge without an API key. The photo run measures the whole pipeline.

Writes eval/results-<mode>-<date>.csv and prints a summary you can paste into the writeup.
"""
from __future__ import annotations

import argparse
import csv
import datetime as _dt
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "api"))

import classify as core  # noqa: E402

CSV_PATH = ROOT / "eval" / "test_items.csv"


def load_items() -> list[dict]:
    with open(CSV_PATH, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def run(mode: str, photos: pathlib.Path | None) -> tuple[list[dict], dict]:
    rules = core.load_rules()
    rows: list[dict] = []
    for item in load_items():
        expected_rule = item["expected_rule_id"]
        soiled = expected_rule.endswith("-soiled")
        payload: dict = {"soiled": soiled, "region": rules["meta"]["region_default"]}
        note = ""
        if mode == "text":
            payload["item_name"] = item["item"]
            if item.get("material"):
                payload["materials"] = [item["material"]]
        else:
            path = (photos or pathlib.Path(".")) / f"{int(item['no']):02d}.jpg"
            if not path.is_file():
                rows.append({**item, "mode": mode, "got_category": "", "got_rule": "", "category_ok": "", "rule_ok": "", "note": "사진 없음"})
                continue
            import base64

            payload["image_base64"] = base64.b64encode(path.read_bytes()).decode()
            payload["mime"] = "image/jpeg"

        if mode == "photo":
            time.sleep(2.5)  # 무료 티어 분당 요청 제한(429) 회피
        result = core.classify(payload)
        got_rule = result.get("rule_id") or ""
        got_cat = result.get("category") or ""
        rule_ok = got_rule == expected_rule
        cat_ok = got_cat == item["expected_category"]
        if not rule_ok:
            if got_rule == expected_rule.replace("-soiled", ""):
                note = "오염도 분기 미적용"
            elif got_rule == "":
                note = "규칙 없음/인식 실패"
            else:
                note = f"다른 규칙({got_rule})"
        rows.append(
            {
                **item,
                "mode": result.get("mode", mode),
                "got_category": got_cat,
                "got_rule": got_rule,
                "category_ok": "Y" if cat_ok else "N",
                "rule_ok": "Y" if rule_ok else "N",
                "note": note,
            }
        )

    total = len(rows)
    used = [r for r in rows if r["got_rule"] != "" or r["mode"] not in ("", None)]
    cat_hits = sum(1 for r in rows if r["category_ok"] == "Y")
    rule_hits = sum(1 for r in rows if r["rule_ok"] == "Y")
    soiled_rows = [r for r in rows if r["expected_rule_id"].endswith("-soiled")]
    soiled_hits = sum(1 for r in soiled_rows if r["rule_ok"] == "Y")
    summary = {
        "mode": mode,
        "items": total,
        "answered": len(used),
        "category_hits": cat_hits,
        "rule_hits": rule_hits,
        "soiled_items": len(soiled_rows),
        "soiled_hits": soiled_hits,
        "category_accuracy": round(cat_hits / total * 100, 1) if total else 0.0,
        "rule_accuracy": round(rule_hits / total * 100, 1) if total else 0.0,
    }
    return rows, summary


def structure_checks() -> tuple[list[dict], bool]:
    """Multi-item input + Korean/English completeness + region-variation checks."""
    rules = core.load_rules()
    region_default = rules["meta"]["region_default"]
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # --- multi-item input ---
    sample = core.classify({"item_name": "투명 페트병, 컵라면 용기, 나무젓가락", "region": region_default})
    ids = [it.get("rule_id") for it in sample.get("items", [])]
    add(
        "다중 품목 입력(쉼표 3품목 → 3판정)",
        sample.get("count") == 3 and ids == ["pet-clear", "cup-noodle", "small-disposable"],
        f"{ids}",
    )
    syn = {"페트병": ("pet-clear", "재활용"), "생수병": ("pet-clear", "재활용"), "음료수병": ("pet-clear", "재활용"),
           "플라스틱 병": ("pet-clear", "재활용"), "캔": ("can-metal", "재활용"), "택배상자": ("paper-box", "재활용"),
           "종이상자": ("paper-box", "재활용"), "비닐봉투": ("vinyl", "재활용"), "나무젓가락": ("small-disposable", "종량제"),
           "고무장갑": ("small-disposable", "종량제"), "칫솔": ("toothbrush", "종량제")}
    syn_gaps = []
    for word, (rid, cat) in syn.items():
        out = core.classify({"item_name": word})
        if out.get("rule_id") != rid or out.get("category") != cat:
            syn_gaps.append(f"{word}→{out.get('rule_id')}/{out.get('category')}")
    add("일상 동의어 11종 규칙 매칭(페트병 포함)", not syn_gaps, ", ".join(syn_gaps)[:160] or f"{len(syn)}/{len(syn)}")
    u_pet = core.classify({"item_name": "페트병"})
    add(
        "페트병 → 투명 페트병 단계·출처",
        u_pet.get("category") == "재활용" and "라벨" in " ".join(u_pet.get("steps", [])) and bool(u_pet.get("steps_en")),
        " / ".join(u_pet.get("steps", []))[:60],
    )
    u_pp = core.classify({"item_name": "푸른 덮개", "materials": ["PP"]})
    u_mix = core.classify({"item_name": "정체불명 조각", "materials": ["복합재질"]})
    add(
        "미등록 품목 보편 기준(재질 후보 PP→재활용, 복합재질→종량제)",
        u_pp.get("category") == "재활용" and u_pp.get("rule_id") == "universal-recycle"
        and "환경부 보편 분리배출 원칙" in u_pp.get("source", "") and "Universal Ministry" in u_pp.get("source_en", "")
        and u_mix.get("category") == "종량제" and u_mix.get("rule_id") == "universal-bag"
        and bool(u_pp.get("steps_en")) and bool(u_mix.get("steps_en")),
        f"{u_pp.get('rule_id')} / {u_mix.get('rule_id')}",
    )
    soiled = core.classify({"item_name": "컵라면 용기, 배달 용기", "soiled": True, "region": region_default})
    add(
        "다중 품목 + 오염 토글(개별 오염 분기)",
        [it.get("rule_id") for it in soiled.get("items", [])] == ["cup-noodle-soiled", "delivery-container-soiled"]
        and all(it.get("category") == "종량제" for it in soiled.get("items", [])),
        str([it.get("rule_id") for it in soiled.get("items", [])]),
    )
    add(
        "품목별 clean/soiled 변형 제공(개별 토글용)",
        all(
            it.get("variants", {}).get("clean", {}).get("category") == "재활용"
            and it.get("variants", {}).get("soiled", {}).get("category") == "종량제"
            for it in soiled.get("items", [])
        ),
    )
    # all 20 eval items in comma-separated batches of 5
    items = load_items()
    hits = 0
    batch_misses: list[str] = []
    for start in range(0, len(items), 5):
        batch = items[start : start + 5]
        # soiled items need the soiled flag per item; test clean batches by name only and
        # compare clean-name rules where the expected rule is clean.
        clean_batch = [it for it in batch if not it["expected_rule_id"].endswith("-soiled")]
        if not clean_batch:
            continue
        res = core.classify({"item_name": ", ".join(it["item"] for it in clean_batch), "region": region_default})
        got = res.get("items", [])
        if len(got) != len(clean_batch):
            batch_misses.append(f"batch {start}: count {len(got)}")
            continue
        for it, verdict in zip(clean_batch, got):
            if verdict.get("rule_id") == it["expected_rule_id"] and verdict.get("category") == it["expected_category"]:
                hits += 1
            else:
                batch_misses.append(f"{it['no']}.{it['item']}→{verdict.get('rule_id')}")
    clean_total = sum(1 for it in items if not it["expected_rule_id"].endswith("-soiled"))
    add("다중 품목 일괄 입력에서 깨끗한 18품목 판정 일치", hits == clean_total and not batch_misses, f"{hits}/{clean_total} {', '.join(batch_misses)[:120]}")

    # --- Korean/English field completeness ---
    gaps: list[str] = []
    for r in rules["rules"]:
        for key in ("title_en", "source_en"):
            if not isinstance(r.get(key), str) or not r[key].strip():
                gaps.append(f"{r['id']}.{key}")
        for key in ("steps_en", "cautions_en", "items_en"):
            if not isinstance(r.get(key), list):
                gaps.append(f"{r['id']}.{key}")
        if len(r.get("steps_en", [])) != len(r.get("steps", [])) or not r.get("steps_en"):
            gaps.append(f"{r['id']}.steps_en")
        if len(r.get("cautions_en", [])) != len(r.get("cautions", [])):
            gaps.append(f"{r['id']}.cautions_en")
        if "soiled" in r:
            s = r["soiled"]
            if len(s.get("steps_en", [])) != len(s.get("steps", [])) or not s.get("steps_en"):
                gaps.append(f"{r['id']}.soiled.steps_en")
            if len(s.get("cautions_en", [])) != len(s.get("cautions", [])):
                gaps.append(f"{r['id']}.soiled.cautions_en")
    add(f"{len(rules['rules'])}개 규칙 한영 필드 완전성", not gaps, ", ".join(gaps)[:160] or f"{len(rules['rules'])}/{len(rules['rules'])}")

    verdict_gaps: list[str] = []
    for it in items:
        res = core.classify(
            {
                "item_name": it["item"],
                "materials": [it["material"]] if it["material"] else [],
                "soiled": it["expected_rule_id"].endswith("-soiled"),
            }
        )
        for key in ("category_en", "item_name_en", "source_en"):
            if not res.get(key):
                verdict_gaps.append(f"{it['no']}.{key}")
        if len(res.get("steps_en", [])) != len(res.get("steps", [])) or not res.get("steps_en"):
            verdict_gaps.append(f"{it['no']}.steps_en")
        if len(res.get("cautions_en", [])) != len(res.get("cautions", [])):
            verdict_gaps.append(f"{it['no']}.cautions_en")
    add("20품목 판정 결과 영어 필드 일치", not verdict_gaps, ", ".join(verdict_gaps)[:160] or "20/20")

    unknown = core.classify({"item_name": "우주선 연료 탱크"})
    add(
        "모르는 품목 영어 안내",
        unknown.get("category_en") == "Needs Check" and any("No disposal rule" in s for s in unknown.get("steps_en", [])),
    )

    # --- region differences (ko + en) ---
    regions = rules.get("regions", [])
    add(
        "지역 규칙 7개 도시",
        [r["name"] for r in regions] == ["서울특별시", "부산광역시", "인천광역시", "대구광역시", "대전광역시", "광주광역시", "수원시"],
        f"{len(regions)}개",
    )
    reg_gaps: list[str] = []
    for reg in regions:
        if not reg.get("notes_en") or len(reg.get("notes_en", [])) != len(reg.get("notes", [])) or not reg.get("sources"):
            reg_gaps.append(f"{reg['id']}:notes/sources")
        for rid, ov in reg.get("overrides", {}).items():
            if not ov.get("steps_en") or len(ov.get("steps_en", [])) != len(ov.get("steps", [])):
                reg_gaps.append(f"{reg['id']}:{rid}.steps")
            if len(ov.get("cautions_en", [])) != len(ov.get("cautions", [])) or not ov.get("source_en"):
                reg_gaps.append(f"{reg['id']}:{rid}.cautions/source")
    add("지역별 한영 안내·출처·override 완전성", not reg_gaps, ", ".join(reg_gaps)[:160] or f"{len(regions)}개 지역")

    pet_en = {}
    for name in ["서울특별시", "부산광역시", "인천광역시", "대구광역시", "대전광역시", "광주광역시", "수원시"]:
        r = core.classify({"item_name": "투명 페트병", "region": name})
        pet_en[name] = " ".join(r.get("steps_en", []))
    add("지역별 투명페트병 판정 차이(한국어·영어 반영)", len(set(pet_en.values())) == 7, f"서로 다른 영어 단계 {len(set(pet_en.values()))}/7")

    ok = all(c["ok"] for c in checks)
    return checks, ok


def main() -> int:
    ap = argparse.ArgumentParser(description="BinScan rule-engine evaluation")
    ap.add_argument("--photos", type=pathlib.Path, help="folder with 01.jpg … 20.jpg (needs GEMINI_API_KEY)")
    args = ap.parse_args()
    mode = "photo" if args.photos else "text"

    rows, summary = run(mode, args.photos)
    out = ROOT / "eval" / f"results-{mode}-{_dt.date.today().isoformat()}.csv"
    fields = list(rows[0].keys())
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    print(f"mode={mode}  items={summary['items']}")
    print(f"카테고리 일치 {summary['category_hits']}/{summary['items']} ({summary['category_accuracy']}%)")
    print(f"규칙 일치     {summary['rule_hits']}/{summary['items']} ({summary['rule_accuracy']}%)")
    print(f"오염도 분기   {summary['soiled_hits']}/{summary['soiled_items']}")
    misses = [r for r in rows if r["rule_ok"] == "N"]
    if misses:
        print("\n틀린 항목:")
        for r in misses:
            print(f"  {r['no']}. {r['item']} → {r['got_rule'] or '(없음)'} ({r['note']})")
    print(f"\n결과 저장: {out.relative_to(ROOT)}")
    if mode == "text":
        print("※ 품목명이 정확히 주어졌을 때의 규칙 엔진 정확도다. 사진 인식 정확도는 --photos 로 별도 측정한다.")

    checks, checks_ok = structure_checks()
    print("\n[구조 검사] 다중 품목 · 한영 필드 · 지역 차이")
    for c in checks:
        print(f"{'OK  ' if c['ok'] else 'FAIL'} {c['name']}" + (f" · {c['detail']}" if c["detail"] else ""))
    print(f"구조 검사 {sum(1 for c in checks if c['ok'])}/{len(checks)} 통과")
    if not checks_ok:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
