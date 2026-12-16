# BinScan — "Three Seconds Before You Throw" (버리기 전 3초)

> One photo tells you whether it's recyclable — judged by *your* district's rules, with the reason shown.

**Track:** Theme — Rethinking Waste · **Arbiter Hacks V1** · deadline 2026-12-21 14:00 KST
**Repository:** https://github.com/jaeyong62/binscan · Korean version: [README.ko.md](README.ko.md)
**Live:** https://binscan-jaeyong62.vercel.app

---

## The problem

Recycling in Korea is not one rule but a stack of them: material, contamination, and the
municipal ordinance of the district you live in. A single greasy container contaminates the
whole bag it travels in, so a sorting facility rejects the lot and it ends up in landfill or
incineration. People give up on figuring it out and put the item in the paid-waste bag —
the safe, expensive, wasteful answer.

Search does not fix this. Search returns the national guideline, or a blog post from another
district, and never asks the one question that changes the answer: *is it dirty?*

## What it does

1. **Photo in, verdict out — for several items at once.** Gemini vision returns up to five
   items per photo (`delivery container + plastic lid + wooden chopsticks + sauce cup`), and each
   one gets its own verdict card. Typing comma-separated names
   (`투명 페트병, 컵라면 용기, 나무젓가락`) runs the same rule engine per item.
2. **Material candidates** with a confidence figure — because the label is often unreadable.
3. **Seven cities' rules, applied to the verdict itself.** Choose 서울특별시, 부산광역시,
   인천광역시, 대구광역시, 대전광역시, 광주광역시 or 수원시 and the steps, cautions and source for
   the affected items change with the city's official guidance (e.g. Seoul's Thursday clear-PET /
   vinyl day, Daegu's designated-day rule, Busan's district-specific food waste, Incheon's 2026
   all-appliance free pickup, Suwon's clear-PET reward machines). Anywhere else is explicitly
   marked *check your local office* instead of guessing.
4. **Contamination branch, per item.** Each item card has its own "rinsing is a hassle" toggle:
   a container that carries a soiled path switches from *recycle* to *paid-waste bag* with the reason.
5. **Korean / English, instantly.** The header `KO | EN` toggle switches all UI text, category
   badges (`Recycle`, `Paid Waste Bag`, `Needs Check`, `Special Bin`, `Food Waste`), region names,
   verdict cards and sources — including results already on screen, with no extra request.
6. **The reason is shown.** Every verdict names the rule id, the city/guideline source and the
   rule update date.
7. **"My confusing items TOP 3".** Local-only statistics so a person stops repeating the same mistake.
8. **Says "I don't know".** Unknown items and low-confidence photos return *needs checking* with
   next steps — the app never invents a disposal method.

## Design in one line

> The model answers **what is this**. The rule file answers **how to throw it away, and where**.

`api/classify.py` asks Gemini for an array of up to five items (`name`, `name_en`,
`material_candidates`, `confidence`) — and still accepts the old single-object shape. It then
matches each item against `data/disposal_rules.json` (26 bilingual rules + 7 city guides with
per-item overrides, each with steps, cautions, source and an optional soiled path) in plain
Python. If nothing matches above a threshold, the answer is *needs checking*. A photo cannot talk
the app into a regulation.

## Run it

Requires Python 3.10+. No packages to install — standard library only.

```bash
cd projects/arbiter-hacks
python3 dev_server.py            # http://localhost:8787
```

- **No API key needed** for the "type the item name" box, the rule engine, and the eval harness.
- For photo recognition, copy `.env.example` to `.env` and set `GEMINI_API_KEY`
  ([Google AI Studio](https://aistudio.google.com/apikey), free tier, no card).
  `GEMINI_MODEL` defaults to `gemini-3.5-flash-lite` (`gemini-2.5-flash` returned 404 for a new
  key on 2026-12-16 — "no longer available to new users"; `gemini-3.5-flash` also works).
- Without a key, photo upload returns a clearly labelled **demo** verdict (`mode: "demo"`) so the
  screen and the demo rehearsal still work. Nothing pretends to be a real recognition.

### API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/meta` | rule count, source, update date, per-category counts, 7 city guides + sources, whether a key is configured |
| `POST` | `/api/classify` | `{item_name}` (comma-separated for several items) **or** `{image_base64, mime}` **or** `{items:[…]}` re-judge, plus `region`, `soiled` → verdict |
| `GET` | `/api/classify` | same payload as `/api/meta` (Vercel single-function convenience) |

Response (trimmed, single item mirrored at the top level for compatibility):

```json
{
  "mode": "manual",
  "count": 3,
  "region": "부산광역시",
  "region_en": "Busan",
  "items": [
    {
      "item_name": "컵라면 용기",
      "item_name_en": "Cup noodle container",
      "category": "종량제",
      "category_en": "Paid Waste Bag",
      "rule_id": "cup-noodle-soiled",
      "steps": ["헹구기 어렵다면 종량제 봉투에 담아 배출한다"],
      "steps_en": ["If rinsing is hard, put it in the paid waste bag and dispose of it"],
      "cautions": ["기름기가 남으면 재활용되지 않는다"],
      "cautions_en": ["It is not recycled if grease remains"],
      "source": "환경부 분리배출 가이드 · 플라스틱류",
      "source_en": "Ministry of Environment separation guide · Plastics",
      "variants": { "clean": { "category": "재활용" }, "soiled": { "category": "종량제" } }
    }
  ],
  "region_info": { "name": "부산광역시", "summary_en": "…", "notes_en": ["…"], "sources": ["…"] },
  "rules_updated": "2026-12-16"
}
```

`mode` is one of `live` (photo + key), `manual` (typed item), `demo` (photo, no key), `error`.
Each item carries `variants.clean` / `variants.soiled` so the UI toggles contamination and language
without another request; changing the region re-runs `{items:[…]}` through the rule engine only
(no second vision call).

## Test and measure

```bash
python3 tests/smoke.py      # 62 checks, no key, includes a real HTTP round trip
python3 eval/run_eval.py    # 20-item rule accuracy + 10 structure checks (multi-item, ko/en, regions)
```

Measured on 2026-12-16 (see [docs/eval-results.md](docs/eval-results.md)):

| Metric | Result |
|---|---|
| Category match, item name given (n=20) | **20/20 (100%)** |
| Exact rule match, item name given (n=20) | **20/20 (100%)** |
| Contamination branch (`-soiled` rule) | **2/2** |
| Unknown item → *needs checking* (no invented rule) | pass |
| Multi-item eval batches (18 clean items, comma-separated) | **18/18** |
| Bilingual field completeness (26 rules, 20 verdicts, soiled branches) | present (checked) |
| Region differences (7 cities, ko + en) | 7/7 distinct PET verdicts (checked) |
| Smoke test | 62/62 |

The 100% is the **rule engine's** accuracy with the correct item name — it separates rule errors
from vision errors and is reproducible without an API key. Photo recognition accuracy is *not*
measured: `python3 eval/run_eval.py --photos photos/` runs the same 20 items from `01.jpg … 20.jpg`
and needs real photos plus a key.

### Live API check (2026-12-16, real photos, not an accuracy measurement)

| Photo | Model said | Verdict | Expected |
|---|---|---|---|
| XPS insulation board | 아이소핑크 단열재 | 확인 필요 (`insulation-foam`) | not household recycling ✔ |
| Baseball cap | 모자 | 종량제 (`hat`) | paid bag ✔ |
| Black sweatpants | 검은색 바지 | 재활용 (`clothes`) | textile recycling ✔ |

Latency 1.2–6 s per verdict on the free tier. The first two rows were *added as rules* after this
test exposed the gap (clothing subitems and construction foam were not in the rule file) — the
free tier also rate-limits bursts (HTTP 429), so `api/classify.py` retries twice and reports
"무료 한도 초과" instead of failing silently.

v2 live check (2026-12-16): the deployed page returned 3 verdict cards for
`투명 페트병, 컵라면 용기, 나무젓가락` in Daegu; the KO→EN toggle changed the cards and region panel
with no network request; per-item contamination moved only the cup noodle card to Paid Waste Bag;
changing the city to Busan re-judged the items through the keyless `{items:[…]}` path and kept the
soiled state; a real baseball-cap photo returned HTTP 200 `mode: "live"` → `Paid Waste Bag` (`hat`).

## Repository layout

```
index.html                 single-page app (no build step) with KO|EN toggle and region select
assets/app.js, style.css   UI: camera, typed lookup, per-item verdict cards, per-item soiled toggle,
                           instant KO/EN re-render, region notice + dynamic re-judge, local stats
api/classify.py            serverless function: multi-item vision + bilingual rule engine + HTTP handler
data/disposal_rules.json   26 rules (ko/en + items_en) + 7 city guides with per-rule overrides/sources
dev_server.py              static files + /api/* for local runs
eval/test_items.csv        20-item test set (item, material, expected category/rule)
eval/run_eval.py           keyless (typed) and photo modes + structure checks, writes results-*.csv
tests/smoke.py             62 keyless checks incl. HTTP
docs/                      architecture, eval results, region sources, Devpost writeup, video script
```

## Deploy

Live: **https://binscan-jaeyong62.vercel.app** (Vercel, `GEMINI_API_KEY` set in Production and
Preview; Vercel Authentication turned off so the page is publicly reachable).

Vercel: import the repo, set `GEMINI_API_KEY` in Project → Settings → Environment Variables,
deploy. `index.html` is served statically and `api/classify.py` becomes one function
(`vercel.json` sets a 30s max duration). Nothing else is required. A new project starts with
Deployment Protection on, which answers every request with a login redirect — turn it off under
Settings → Deployment Protection for a public demo.

## Honest limitations

- **Seven cities, one date.** Rules are summarised from the Ministry of Environment guideline and
  official guidance from 서울특별시, 부산광역시, 인천광역시, 대구광역시, 대전광역시, 광주광역시 and 수원시,
  checked 2026-12-16 (sources and dates per city: [docs/region-sources.md](docs/region-sources.md)).
  Cities and some districts inside them still have their own collection days and containers; any
  place not listed is answered with "check your local office".
- **Small test set.** n=20 items, measured by me — a self-assessment, not a user study. Multi-item
  batches and bilingual/region fields are verified structurally (18/18 clean batch matches, 62 smoke
  checks); photo-level recognition accuracy (single or multi item) is not measured. It is reported as such.
- **Vision is the weak layer.** Plastic film vs. coated paper, transparent vs. coloured PET, and
  small or overlapping items in a multi-item photo are where recognition slips. The app's answer is
  material candidates + the typed fallback + per-item cards, not a confident wrong answer.
- **Not medical/legal advice**, and no personal data is stored server-side; the TOP-3 statistics
  never leave the device.

## Next

- Extend from the 7 cities to every district and the remaining metros — the rule file is the only
  thing that has to change.
- Collection-day and drop-off-point map (this is the GenHacks extension, a separate submission).
- Photo-level accuracy measurement for both single- and multi-item photos.
