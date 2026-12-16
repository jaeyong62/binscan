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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
