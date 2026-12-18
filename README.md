# 어디버림 (BinScan)

> Take a photo or type an item name. BinScan tells you how to dispose of it — in Korean or English, for the city you live in.

**Track:** Theme — Rethinking Waste · **Arbiter Hacks V1** · deadline 2026-12-21 14:00 KST
**Repository:** https://github.com/jaeyong62/binscan · Korean version: [README.ko.md](README.ko.md)
**Live:** https://binscan-jaeyong62.vercel.app
**Demo video (unlisted):** https://youtu.be/isXeoOOh_7w
**Devpost:** https://devpost.com/software/binscan-three-seconds-before-you-throw

---

## The problem

Recycling in Korea is not one rule. It depends on the material, on how dirty the container is, and
on the ordinance of the district you live in. One greasy container spoils the whole bag it travels
in, so the sorting facility rejects the lot and it goes to landfill or incineration. Most people
don't check twice — they put the item in the paid-waste bag.

Search doesn't settle it either: results show the national guideline or a blog post from another
district, and never ask whether the container is dirty.

## What it does

1. **One photo, several items.** Gemini vision returns up to five items per photo (for example a
   delivery container, plastic lid, wooden chopsticks and sauce cup), and each gets its own verdict
   card. Typing comma-separated names (`투명 페트병, 컵라면 용기, 나무젓가락`) runs the same rule
   engine per item; English names like `clear PET bottle, milk carton` also match.
2. **Material candidates** with confidence, because labels are often unreadable.
3. **Seven cities' rules, applied to the verdict.** Pick 서울특별시, 부산광역시, 인천광역시,
   대구광역시, 대전광역시, 광주광역시 or 수원시 and the steps, cautions and source for the affected
   items change with that city's official guidance (for example Seoul's designated day for clear
   PET and vinyl, Daegu's Tuesday/Wednesday zones, Busan's district-specific food waste, Suwon's
   clear-PET reward machines). Any other region is marked "check your local office".
4. **Contamination branch, per item.** Each card has a "rinsing is a hassle" toggle. Items with a
   soiled path switch from recycle to paid-waste bag, with different steps and cautions.
5. **Korean / English, instantly.** The header `KO | EN` toggle switches every UI string, category
   badge (`Recycle`, `Paid Waste Bag`, `Needs Check`, `Special Bin`, `Food Waste`), region name
   and verdict card — including results already on screen — without another request.
6. **The reason is there.** The card shows the first step and the rest of the steps, cautions and
   material candidates under "View details". API responses include the rule id, source and rule
   update date; the region panel shows that city's differences and the date the guidance was
   checked (2026-12-16).
7. **"My confusing items TOP 3"**, stored only on the device.
8. **Says "I don't know".** Unknown items and low-confidence photos return *needs checking* with
   next steps. Items outside the rule file get a general material-based answer (for example PP
   material → recycle, mixed material → paid bag) and are marked as a general principle, not a
   district rule.

## Design

> The model answers **what is this**. The rule file and Python answer **how to throw it away, and where**.

`api/classify.py` asks Gemini for an array of up to five items (`name`, `name_en`,
`material_candidates`, `confidence`) and still accepts the old single-object shape. It then matches
each item against `data/disposal_rules.json` (27 bilingual rules + 7 city guides with per-item
overrides, each with steps, cautions, source and an optional soiled path) in plain Python. If
nothing matches above the threshold, the answer is *needs checking*. A photo cannot talk the app
into a regulation.

## Run it

Requires Python 3.10+. No packages to install — standard library only.

```bash
cd projects/arbiter-hacks
python3 dev_server.py            # http://localhost:8787
```

- **No API key needed** for the typed item lookup, the rule engine and the eval harness.
- For photo recognition, copy `.env.example` to `.env` and set `GEMINI_API_KEY`
  ([Google AI Studio](https://aistudio.google.com/apikey), free tier, no card).
  `GEMINI_MODEL` defaults to `gemini-3.5-flash-lite` (`gemini-2.5-flash` returned 404 for a new
  key on 2026-12-16; `gemini-3.5-flash` also works).
- Without a key, photo upload returns a clearly labelled **demo** verdict (`mode: "demo"`), so the
  screen still works for a rehearsal. Nothing pretends to be a real recognition.

### API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/meta` | rule count, source, update date, per-category counts, 7 city guides, whether a key is configured |
| `POST` | `/api/classify` | `{item_name}` (comma-separated for several items) **or** `{image_base64, mime}` **or** `{items:[…]}` re-judge, plus `region`, `soiled` → verdict |
| `GET` | `/api/classify` | same payload as `/api/meta` (Vercel single-function convenience) |

Response (trimmed; single item mirrored at top level for compatibility):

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

`mode` is one of `live` (photo + key), `manual` (typed item), `demo` (photo, no key), `quota`
(free-tier rate limit) or `error`. Each item carries `variants.clean` / `variants.soiled`, so the
UI switches contamination and language without another request. Changing the region re-runs
`{items:[…]}` through the rule engine only (no second vision call).

## Test and measure

```bash
python3 tests/smoke.py      # 85 checks, no key, includes a real HTTP round trip
python3 eval/run_eval.py    # 20-item rule accuracy + 13 structure checks
```

Measured on 2026-12-16 (re-run 2026-12-18; see [docs/eval-results.md](docs/eval-results.md)):

| Metric | Result |
|---|---|
| Category match, item name given (n=20) | **20/20 (100%)** |
| Exact rule match, item name given (n=20) | **20/20 (100%)** |
| Contamination branch (`-soiled` rule) | **2/2** |
| Unknown item → *needs checking* (no invented rule) | pass |
| Multi-item batch (18 clean items, comma-separated) | **18/18** |
| Everyday synonyms (11 terms, including `페트병`) | **11/11** |
| Bilingual field completeness (27 rules, 20 verdicts, soiled branches) | pass |
| Region differences (7 cities, ko + en) | 7/7 distinct PET verdicts |
| Structure checks in `eval/run_eval.py` | **13/13** |
| Smoke test | **85/85** |

The 100% is the **rule engine's** accuracy when the item name is given. It is reproducible without
an API key and does not include vision errors. Photo recognition accuracy is not measured yet:
`python3 eval/run_eval.py --photos photos/` runs the same 20 items from `01.jpg … 20.jpg` and needs
real photos plus a key.

### Live checks (not accuracy measurements)

- 2026-12-16, three real photos through the deployed pipeline: an XPS insulation board → *needs
  checking* (`insulation-foam`), a baseball cap → *paid-waste bag* (`hat`), black sweatpants →
  *textile recycling* (`clothes`). The first two rules were added after this test exposed the gap.
- v2 live check (2026-12-16): the deployed page returned three verdict cards for
  `투명 페트병, 컵라면 용기, 나무젓가락` with Daegu selected. `EN` switched the cards and region panel
  without a request; the per-item toggle moved only the cup noodle card to Paid Waste Bag;
  switching the city to Busan re-judged the items through the keyless `{items:[…]}` path and kept
  the soiled state. A real baseball-cap photo returned HTTP 200, `mode: "live"` → Paid Waste Bag
  (`hat`).
- After the copy/hero update (2026-12-16 evening), the live page shows the new header 어디버림 /
  `이거, 어디에 버릴까요?` and the region dropdown with seven cities.
- Latency on the free tier: about 1.2–6 s per photo verdict. Free-tier rate limit returns HTTP 429;
  `api/classify.py` retries twice and then reports `mode: "quota"`.

## Repository layout

```
index.html                 single-page app (no build step) with KO|EN toggle and region select
assets/app.js, style.css   UI: camera, typed lookup, per-item verdict cards, per-item soiled toggle,
                           instant KO/EN re-render, region notice + dynamic re-judge, local stats
api/classify.py            serverless function: multi-item vision + bilingual rule engine + HTTP handler
data/disposal_rules.json   27 rules (ko/en + items_en) + 7 city guides with per-rule overrides/sources
dev_server.py              static files + /api/* for local runs
eval/test_items.csv        20-item test set (item, material, expected category/rule)
eval/run_eval.py           keyless (typed) and photo modes + 13 structure checks, writes results-*.csv
tests/smoke.py             85 keyless checks incl. HTTP
docs/                      architecture, eval results, region sources, Devpost writeup, video script
```

## Deploy

Live: **https://binscan-jaeyong62.vercel.app** (Vercel, `GEMINI_API_KEY` set in Production and
Preview; Vercel Authentication turned off so the page is publicly reachable).

Vercel: import the repo, set `GEMINI_API_KEY` in Project → Settings → Environment Variables,
deploy. `index.html` is served statically and `api/classify.py` becomes one function
(`vercel.json` sets a 30 s max duration). A new project starts with Deployment Protection on,
which answers every request with a login redirect — turn it off under Settings → Deployment
Protection for a public demo.

## Honest limitations

- **Seven cities, one date.** Rules are summarised from the Ministry of Environment guideline and
  official guidance from 서울특별시, 부산광역시, 인천광역시, 대구광역시, 대전광역시, 광주광역시 and 수원시,
  checked 2026-12-16 (sources and dates per city: [docs/region-sources.md](docs/region-sources.md)).
  Districts inside those cities still have their own collection days and containers; any place not
  listed is answered with "check your local office".
- **Small test set.** n=20 items, measured by me — a self-assessment, not a user study. Multi-item
  batches and bilingual/region fields are verified structurally (18/18 clean batch matches, 13
  structure checks, 85 smoke checks); photo-level recognition accuracy (single or multi item) is
  not measured.
- **Vision is the weak layer.** Plastic film vs. coated paper, transparent vs. coloured PET, and
  small or overlapping items in a multi-item photo are where recognition slips. The app shows
  material candidates and a typed fallback instead of guessing.
- **Not medical/legal advice.** No personal data is stored server-side; the TOP-3 statistics never
  leave the device.

## Next

- Extend from the 7 cities to every district and the remaining metros — the rule file is the only
  thing that has to change.
- Collection-day and drop-off-point map (planned as the GenHacks extension, a separate submission).
- Photo-level accuracy measurement for single- and multi-item photos.
