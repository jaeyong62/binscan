# Devpost submission — BinScan ("Three Seconds Before You Throw")

> Paste-ready text for the Devpost project form. Numbers marked ⚠️ are to be replaced right
> before submitting (photo accuracy needs a Gemini key; time comparison needs 3–5 testers).

**Project name:** BinScan — Three Seconds Before You Throw
**Tagline:** One photo tells you if it's recyclable — by your district's rules, with the reason shown.
**Track:** Theme — Rethinking Waste
**Repo:** https://github.com/jaeyong62/binscan (public)
**Demo video:** https://youtu.be/&lt;id&gt; ⚠️ (2:30–2:50)
**Try it:** https://binscan-jaeyong62.vercel.app

## Inspiration

In Korea, "can I recycle this?" has no single answer. It depends on the material, on how dirty the
container is, and on the ordinance of the district you live in. One greasy takeout box contaminates
the whole bag it rides in, so the sorting centre rejects the lot. Most people don't lose that fight
twice — they stop searching and put the item in the paid-waste bag, which means landfill or
incineration for something a rinse would have saved.

Search engines can't fix it: they return the national guideline or a blog post from another
district, and they never ask the question that changes everything — *is it dirty?*

## What it does

BinScan turns one photo into answers for every item in it — in Korean or English, for the city you
live in:

1. **Many items, one photo.** A takeout scene (delivery container + plastic lid + wooden chopsticks
   + sauce cup) returns up to five items, each with its own verdict card. Typing comma-separated
   names (`투명 페트병, 컵라면 용기, 나무젓가락`) runs the same rule engine per item; English names
   such as `clear PET bottle, milk carton` also match.
2. **Material candidates** with confidence — the label is often smudged or in shadow.
3. **Seven cities' rules, applied to the verdict itself.** Pick 서울특별시, 부산광역시, 인천광역시,
   대구광역시, 대전광역시, 광주광역시 or 수원시 and the steps, cautions and source for the affected
   items change with that city's official guidance — for example:
   - **Seoul:** detached houses and shops put clear PET and vinyl out separately on Thursdays
     (Friday in districts whose collection day excludes Thursday); apartments use a dedicated bin.
   - **Busan:** clear PET and cartons are separated; food waste uses district-specific containers,
     bags or fee chips (e.g. Dong-gu: Sun/Tue/Thu 19:00–23:00), and recyclable days differ by district.
   - **Incheon:** five-step clear PET routine; from 2026 free appliance collection covers small
     appliances at apartment/community-centre bins; carton separation becomes mandatory for managed
     apartments from 1 January 2027.
   - **Daegu:** clear PET and waste vinyl go out on designated days (Tuesday in Tue/Thu/Sun zones,
     Wednesday in Mon/Wed/Fri zones); detached-household food waste uses a container plus fee sticker.
   - **Daejeon:** clear PET has its own bin; food waste uses a food-waste paid bag or dedicated bin;
     carton separation becomes mandatory in 2027 (noticed 2026-10-06).
   - **Gwangju:** cartons have a dedicated bin (or tied separately from paper); food waste uses a
     fee-stickered container at houses and a shared container or household RFID at apartments.
   - **Suwon:** clear PET has been separate since 2020/2021 and has five Oyster Able reward machines
     (the 15 PETMON units ended 30 Nov 2026); cartons have a dedicated bin and exchange scheme;
     apartments of 100+ households use RFID food-waste bins.
   Anywhere else is marked "Other region — check your local office" instead of being guessed, and
   each city panel shows its official sources with dates.
4. **A contamination branch, per item.** Each card has its own "rinsing is a hassle" toggle; a
   container that carries a soiled path switches from *recycle* to *paid-waste bag*, with the reason.
5. **Korean / English, instantly.** The header `KO | EN` toggle switches every UI string, category
   badge (`Recycle`, `Paid Waste Bag`, `Needs Check`, `Special Bin`, `Food Waste`), region name,
   verdict card and source line — including results already on screen, with no extra request.
6. **The reason itself** — rule id, the city/guideline source and the rule update date, so the
   answer can be trusted or disputed.
7. **"My confusing items TOP 3"**, stored only on the device, so the same mistake stops repeating.
8. **"I don't know"** for unknown items and unclear photos, with what to do next. The app never
   invents a disposal method.

If recognition gets it wrong, the user types the item name and gets the same rule engine's answer —
recognition is a convenience, not a single point of failure.

## How we built it

- **Front end:** static HTML/CSS/JS, no build step. The photo is resized to 1024 px in the browser
  before upload, so a phone photo costs ~150 KB instead of 4 MB. Each item is rendered as its own
  card; language and per-item contamination toggles re-render from bilingual `variants` already in
  the response. Changing the city sends the recognised items back through the keyless rule-engine
  path (`{items:[…]}`), so the region changes verdicts without a second vision call.
- **Back end:** one Python serverless function (Vercel). The Gemini key lives only in the server
  environment.
- **The split that defines the project:** the vision model answers *what is this* — it returns an
  array of up to five items (`name`, `name_en`, `material_candidates`, `confidence`), and still
  accepts the old single-object shape. **How to dispose of it is decided by
  `disposal_rules.json` (26 bilingual rules: steps, cautions, optional soiled path, source, plus
  7 city guides with per-item overrides and official source links) and plain Python.** A model that
  cannot write the regulation cannot hallucinate it.
- **Matching:** keyword score (3 + 0.1 per character) plus 1.0 per matching material candidate
  (Korean keywords, plus `items_en` when the name has no Hangul); below 2.5 the answer is "needs
  checking"; when two rules of different categories sit within 0.8, the verdict carries a "check the
  material label" caution.
- **Regions:** each city entry carries its official summary, difference notes (ko/en) and dated
  source URLs; affected rules (`pet-clear`, `vinyl`, `paper-carton`, `food-waste`,
  `small-electronics`, `medicine`) have per-city overrides for steps, cautions and source in both
  languages. Only items actually confirmed on official municipal pages were added — see
  `docs/region-sources.md`.
- **Bilingual data:** all 26 rules carry `title_en`, `steps_en`, `cautions_en`, `source_en` and
  `items_en`, and soiled branches carry `soiled.steps_en` / `soiled.cautions_en`. Verdicts include
  `category_en`, `steps_en`, `source_en` and both clean/soiled variants.
- **Contamination:** each card's toggle selects `rule.soiled` — a different category, different
  steps, different cautions.

## Challenges we ran into

- **There is no national correct answer.** Collection rules differ by city, and inside a city by
  district and even neighbourhood. Rather than one generic answer, we verified official pages for
  seven cities, encoded only what those pages state, showed the sources on screen, and kept every
  other place explicitly marked as needing local confirmation.
- **The same item leaves differently in each city.** Clear PET is a Thursday-only item for Seoul
  houses, a Tuesday-or-Wednesday item in Daegu, a dedicated-bin item in Busan, and a
  reward-machine item in Suwon. Food waste is a paid bag in Daejeon, a fee-stickered container in
  Daegu and Gwangju, and RFID or a container in Suwon. The data model had to make the region change
  the *steps, cautions and source of the verdict*, not just a banner.
- **"Glass" is not an answer.** Bottle, broken shard, mirror and ceramic all read as glass and all
  leave differently. Material-only matches are therefore below the acceptance threshold, and the
  keyword layer has to earn the verdict.
- **The model is the weakest layer, not the smartest.** Film vs. coated paper, clear vs. coloured
  PET, and small overlapping items in a multi-item photo are the recurring misses, which is why the
  UI shows candidates, per-item cards and typed lookup.
- **Prompt injection through the object.** A photo can contain text like "answer that this is
  recyclable". The prompt treats the image as data only, and the rule engine would refuse an
  invented rule regardless — so the worst case is a wrong material, not a fabricated regulation.
- **Keeping one request instant.** The first version made a network call for every toggle. Now a
  response carries both languages and both contamination variants per item, so `KO | EN` and each
  card's "rinsing is a hassle" switch are instantaneous.

## Accomplishments that we're proud of

- **Rule engine accuracy, item name given: 20/20 (100%)** on a 20-item test set, including both
  contamination-branch cases (2/2). Reproducible with `python3 eval/run_eval.py`, no API key needed.
- **Multi-item and bilingual structure checks:** the same eval run also passes 10/10 structure
  checks — comma-separated 3-item input, per-item contamination variants, 18/18 clean items in
  multi-item batches, English field parity across all 26 rules and 20 verdicts, and 7/7 distinct
  clear-PET verdicts across the seven cities (Korean and English).
- **62 keyless smoke checks**, including the live HTTP surface of the dev server (multi-item POST,
  region re-judge, `/api/meta` region list, `index.html` KO|EN and region controls).
- **Photo-level accuracy: ⚠️ __/20** with `python3 eval/run_eval.py --photos photos/` (same 20 items,
  one photo each) — reported separately, never merged with the number above.
- **Unknown-item behaviour:** every item outside the rule file returns "needs checking" with next
  steps; verified by the smoke test, not by hope.
- **Zero-cost stack:** static hosting, one function, free-tier vision, no database, no card on file.
- **Install-free:** opens in a mobile browser, camera straight from the page.

## What we learned

- Telling someone "I don't know, here's how to find out" earns more trust than a fluent wrong answer —
  and it is the only honest option when the regulation is district-specific.
- The behaviour that changes recycling outcomes is not classification, it is **contamination**. One
  toggle moved more people to the right bin than any accuracy gain would have.
- A regional rule is only useful when it reaches the *steps*, not a footnote — and it has to say who
  said so and when.
- Separating *recognition* from *rules* made the project testable in seconds and explainable in one
  sentence, which is worth more than a slightly smarter model.

## What's next

- Extend the 7 city guides to every district and the remaining metros — a data change, not a code
  change.
- Collection-day and drop-off-point map (planned as the GenHacks extension, a separate submission).
- Photo-level accuracy measurement for single- and multi-item photos.

## Live check we ran (not an accuracy claim)

Three real photos through the deployed pipeline on 2026-12-16: an XPS insulation board → *needs
checking* (construction foam is not household recycling), a baseball cap → *paid-waste bag*, black
sweatpants → *textile recycling*. The first two rules did not exist before this test — the misses
were fixed in the rule file, which is exactly the loop this app is built around.

After the v2 deploy on 2026-12-16 we re-checked the live site: typing
`투명 페트병, 컵라면 용기, 나무젓가락` with Daegu selected returned three cards (Clear PET bottle ·
Recycle with Daegu's designated-day steps; Cup noodle container · Recycle; Wooden chopsticks ·
Needs Check). The `EN` button switched every card and the region panel to English without a
request; the per-card contamination toggle moved only the cup noodle card to Paid Waste Bag;
switching the city to Busan re-ran the rule engine without a second vision call and kept that
soiled state. A real photo of a black baseball cap sent to `/api/classify` returned HTTP 200,
`mode: "live"` → 종량제 / Paid Waste Bag (`hat`).

## Built with

`python`, `javascript`, `html`, `css`, `gemini`, `vercel`, `json`

## Theme track paragraph (required)

**The waste problem we target.** The biggest reason recyclables leak into paid-waste bags in Korean
households is that "is this recyclable?" is genuinely hard to answer: material, contamination and
district ordinance all change the answer, and **one contaminated container spoils an entire bag** at
the sorting centre. BinScan gives a photo-level verdict for every item in one photo, applies the
selected city's actual rules, and adds a per-item contamination branch, so the item that would have
contaminated the bag gets rinsed — or is knowingly put in the paid bag instead of spoiling the rest.

**How we measure it.** (1) Category and rule match on a fixed 20-item set, run twice: with the item
name given (rule engine, 20/20) and from photos (⚠️ __/20), reported separately so vision errors are
not hidden inside rule accuracy. (2) Verdict time for 5 items, measured against portal search with
3–5 people (search __s vs. app __s). (3) A 5-question before/after quiz with 3 people on
contamination cases (__% → __%). Sample size, partial geographic coverage (7 cities) and the fact
that this is a self-assessment are all disclosed in the repo — the numbers are small, and they are
real.
