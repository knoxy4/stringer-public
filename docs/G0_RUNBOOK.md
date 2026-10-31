# G0 runbook — judging the look

Criteria live in GATES.md and are frozen once signed. This is only the procedure. **The gate desk runs it:** double-click `tools\gate_desk.cmd` (or `C:\Python313\python.exe tools\gate_desk.py`). It blocks each step until the one before is written, so follow the page; this file is what it does.

Current capture: **g0d**, the retry on the dressed street with the preset cast (D33, D34), 2026-10-30 19:11. Earliest judging: **2026-10-31 19:11** (24 h rule). Three earlier captures are kept unjudged: `g0d-merrick` (the old cast), `g0d-waist` (jeans through the shirt, S15) and `g0d-ball` (S16). g0c failed (0 of 12); g0b is void (S3). This is the last try: a second fail is RETHINK.

Before G0.c runs again, take anything with a face or a legible plate out of `_scratch\g0_foils`, and keep the count at 19. g0c's grader notes show some got through.

## 1. Seal
Seal any pending GATES amendment on the desk (commit as `knx`) before anything else. An amendment only counts if it's sealed before any result.

## 2. Pick the develop setting (before the full-size view)
The desk shows the three contact sheets:
- `_shots\look\g0c\print\contact_sheet.png` → **mid** (SPREAD 1.9, BLACK_POINT 0.04, the default)
- `_shots\look\g0c\print_dev_hard\contact_sheet.png` → **hard** (SPREAD 1.5, BLACK_POINT 0.06)
- `_shots\look\g0c\print_dev_soft\contact_sheet.png` → **soft** (SPREAD 2.3, BLACK_POINT 0.03)

Pick one. It goes in the GATES.md results table and gets committed. From here on, only that setting exists.

## 3. Judge (G0.a, G0.b; on screen, GATES A5)
- **G0.a:** the desk shows all 12 frames of your setting. Tick the ones you'd post with no caption saying it's a game. Click a frame for full size. Written once.
- **G0.b:** the desk plays the clip **once**, then asks y/n. It won't play again until the answer is written.

## 4. Blind grader (G0.c, GATES A1 + A6)
Put 19 of your own photos in `_scratch\g0_foils` (nothing else in the folder; colour is fine, the pack makes them B&W) and choose `film` or `plain`. **They go to a hosted model:** no faces, plates, house numbers or documents. The desk builds the pack with `tools/g0_foil.py` and runs one fresh agent over the 31 images (A4). It never sees `grader_foil_key.json`, the pass bar or the build. Its answer gets scored against the key.

## 5. Verdict
The desk shows the sums; you log the verdict, and it writes the results row and commits as `knx`. It won't log a PASS the criteria don't support. Any fail → name the failure in one line per frame, 1 retry day aimed at those, recapture as g0d, repeat from step 2. Second fail → RETHINK.
