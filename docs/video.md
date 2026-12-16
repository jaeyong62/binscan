# Demo video script (2:40) — Arbiter Theme Track

Requirements: 2–3 minutes, must show the project **working**, uploaded to YouTube/Vimeo.
Screen recording (phone screen + terminal) with English subtitles. Narration optional.

Target length 2:30–2:50. Over 3:00 is a scoring risk; rehearse twice before recording.

| Time | Screen | Subtitle |
|---|---|---|
| 0:00–0:12 | Kitchen bin, hand holding a cup-noodle container | "In Korea, recycling is not a rule. It's an exam." |
| 0:12–0:26 | Search results disagreeing across districts | "Same container. Different district, different contamination, different answer." |
| 0:26–0:40 | Title card: one bag spoils the load | "One greasy container contaminates the whole bag — so it all goes to landfill." |
| 0:40–1:00 | App opens on phone → take photo → press 판정하기 | "One photo. Three seconds." |
| 1:00–1:20 | Verdict card: 재활용 · 투명 페트병 · 3 steps · source line | "The model only identifies *what* it is. The rule file decides *how* to throw it away." |
| 1:20–1:40 | Same item, toggle "rinsing is a hassle" → category flips to 종량제 | "Contamination changes the verdict — with the reason." |
| 1:40–1:55 | Type "우주선 연료 탱크" (unknown) → 확인 필요 + next steps | "When it doesn't know, it says so. It never invents a regulation." |
| 1:55–2:10 | Typed lookup "깨진 유리병" → 종량제 | "No photo? Type the item. Same rule engine, same evidence." |
| 2:10–2:22 | Rule provenance line + `GET /api/meta` in terminal: 26 rules, source, date | "Every verdict shows the rule and the date it came from. Other districts are marked, not guessed." |
| 2:22–2:35 | `python3 eval/run_eval.py` output: 20/20, 2/2 | "Measured: 20 of 20 items on the rule set. Photo accuracy measured separately — never mixed in." |
| 2:35–2:40 | TOP-3 confusing items card + URL / QR | "Install-free. Open it now." |

## Recording notes

- The photo segment (0:40–1:20) needs `GEMINI_API_KEY` in `.env`. Without a key the response is
  labelled **demo**; recording that as if it were recognition would be dishonest — either set the key
  first, or cut straight from the camera to the typed-lookup segment and say so.
- Terminal font ≥ 18 pt; pre-run once so the eval output appears instantly.
- Show the real numbers from that day's `eval/run_eval.py`, not the ones in this script if they differ.
- Subtitles in English; Korean UI text is fine on screen (add a one-word gloss in the subtitle).
