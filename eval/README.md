# How the accuracy numbers are produced

The impact score needs numbers, not adjectives. There are two separate measurements and they are
never merged:

## 1. Rule engine (no key, reproducible in 5 seconds)

```bash
python3 eval/run_eval.py
```

Takes the item name and material from `test_items.csv`, runs the **real** `classify()` with
`mode="manual"`, and compares category + rule id. Item 16/17 are run with `soiled=true` because
their expected rule is a `-soiled` variant.

Writes `eval/results-text-<date>.csv` and prints:

```
카테고리 일치 20/20 (100.0%)
규칙 일치     20/20 (100.0%)
오염도 분기   2/2
```

This isolates the rule data + matching code. It says nothing about whether the camera recognised the
object — which is the point: a judge can rerun it without an API key.

## 2. Photos (needs `GEMINI_API_KEY`)

```bash
# one photo per item, named 01.jpg … 20.jpg in photos/
python3 eval/run_eval.py --photos photos/
```

Same 20 items, full pipeline. Any miss is tagged in the `note` column as
"오염도 분기 미적용 / 규칙 없음·인식 실패 / 다른 규칙(...)" so the failure can be explained in the
writeup rather than swept away. Writes `eval/results-photo-<date>.csv`.

## 3. Human comparison (optional, needs people)

- Time: 5 items × (portal search vs. app), stopwatch, 3–5 people.
- Contamination quiz: 5 questions, before/after, 3 people.

## Honesty rules

- Report the sample (n=20 items, 1 photo each) and that it is a self-assessment, not a user study.
- Disclose coverage: one district (Seoul), rules dated in `meta.updated`.
- Keep photo accuracy and rule accuracy apart. "20/20" in the writeup must always say *item name
  given*.
- If a number is not measured, leave it blank in the writeup. A blank is survivable; an invented
  number is disqualifying.
