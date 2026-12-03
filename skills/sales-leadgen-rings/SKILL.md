---
name: sales-leadgen-rings
description: Ring-by-ring B2B lead generation for a client's ICP. It searches the most remote areas first, then closer rings (rural governorates, then the edges of big cities). For each area it finds real establishments, then their business phone/WhatsApp numbers. It dedupes against the client's master list, normalizes every number to +country-code format, and updates the master CSV + XLSX plus a Desktop copy. Use when the user asks for more leads, the next area or ring, or to continue lead generation for a client that has a leadgen/<client>/config.json. Typical phrasing: "جيب ليدز أكتر", "كمّل الحلقة الجاية", "نروح للأماكن الأقرب", "ليد جينيريشن", "زوّد القائمة". Also use it to set up this process for a new client.
---

# Ring lead generation

The method (first tested on hotels and resorts in Saudi Arabia, Nov 2026):
1. **Discover** real establishments area by area.
2. **Enrich** each with business contacts.
3. **Read Google Maps** for the gaps.
4. **Normalize and merge** into one master sheet.

Areas sit in **rings**: ring 1 is the most remote, and each later ring is closer to the big cities. A run always takes the next pending areas, lowest ring first.

State lives in the project, not in this skill:
- `leadgen/<client>/config.json` holds the target, exclusions, tier rules, and the rings and areas with their status.
- The master CSV/XLSX named in the config hold every lead, with columns الحلقة, منطقة البحث and تاريخ الإضافة.
- `leadgen/<client>/runs/<date>/` holds each run's raw agent files.

## Tools
- **Script:** `~/.claude/skills/sales-leadgen-rings/scripts/leadgen.py`.
- **Python:** run it with `~/.claude/skills/sales-leadgen-rings/.venv/bin/python` (it has openpyxl for the .xlsx). If that venv is missing, create it with `python3 -m venv ~/.claude/skills/sales-leadgen-rings/.venv && ~/.claude/skills/sales-leadgen-rings/.venv/bin/pip install -q openpyxl`. The CSV still works without it.
- **Working folder:** run commands from the project folder. Every command takes the config path first. Below, `LG` means `<venv python> ~/.claude/skills/sales-leadgen-rings/scripts/leadgen.py`.

## A run

1. **Plan**
   - Run `LG status <config>`, then `LG next <config> --n 5`.
   - Each area becomes one discovery agent, and a run is about 10 agents (5 discovery + up to 5 contacts).
   - Tell the user in one line which ring and areas this run covers, then start. The user asking for more leads is the go-ahead.
   - If `next` says everything is done, propose new areas or a new ring for the config instead.
2. **Discover**
   - Create `leadgen/<client>/runs/<YYYY-MM-DD>/`.
   - Send one `general-purpose` agent per area **in a single message**, using `references/discovery-brief.md` with every placeholder filled from the config and the area.
   - Each agent writes `discovery-<area_id>.csv` itself.
3. **Merge leads**
   - For each finished area, run `LG add-leads <config> --area <area_id> <run_dir>/discovery-<area_id>.csv`.
   - The script skips names already in the master, assigns new ids, marks the area done, and prints the ids that need contacts.
   - Glance at the duplicates it reports.
   - Any phone a discovery agent wrote in قناة التواصل goes into the phone columns at "متوسطة" confidence. For older rows, `LG backfill-phones <config> --since <date>` does the same.
   - Web searches are capped at about 200 per turn, shared by every agent. Discovery alone can use them up. If it does, skip the contacts agents and go straight to step 5 (the browser isn't counted), or run step 4 in a later turn.
4. **Enrich**
   - Split the printed ids into batches of up to 16, using one agent per batch, in a single message, from `references/contacts-brief.md`.
   - Each agent writes `contacts-<n>.csv`.
   - Then run `LG add-contacts <config> <run_dir>/contacts-*.csv`. This merges, normalizes phones, flags numbers shared by two rows, and exports CSV + XLSX + the Desktop copy.
5. **Read Google Maps for the gaps**
   - Run `LG missing <config>`.
   - For each row with a Google Maps link (or search `https://www.google.com/maps/search/<name> <place>?hl=ar`), use the built-in browser (load the `anthropic-skills:built-in-browser` skill first). In one `browser_batch` per 4–5 rows: navigate, wait 4 s, find "الهاتف:", then find "مغلق".
   - Record what you read:
     - A number: `LG set-phone <config> --id N --phone +966… --source "Google Maps: <url>"`
     - A closed place: `LG set-tier <config> --id N --tier مغلق/مستبعد --reason "مغلق نهائيًا حسب Google Maps"`
   - Also set rows that agents reported as closed or not lodging to `مغلق/مستبعد`. For duplicates, keep both rows; the shared-number flag already marks them.
6. **Report**
   - Run `LG export <config>`, then `LG status <config>`.
   - Tell the user, in Arabic: new leads this run (by tier), how many have a number, the totals, which areas returned little, and the next areas in line.
   - Send the XLSX and CSV with SendUserFile.

## Rules that keep the list trustworthy
- No invented numbers or facts. Every number must have a source URL and a confidence level (عالية / متوسطة / منخفضة).
- Phone columns hold the number only, as `+<country code><national number>` (the script enforces this). Notes go in ملاحظات التواصل.
- Business booking channels only. No staff personal numbers (e.g. "الحارس"), and no OTA or agency call-centre numbers as the establishment's number.
- Respect the config's `exclude` list.
- Never overwrite another client's files. Every client has its own config and master.
- Don't use Google's internal Maps data endpoints. Read the listing page as a user would.

## New client setup
1. Make sure an ICP exists (run `/sales icp` if not).
2. Copy `~/.claude/skills/sales-leadgen-rings/examples/hotels-ksa/config.example.json` to `leadgen/<client>/config.json` and rewrite these fields: client, icp_file, master_csv/xlsx (new names), country_code/national_digits, target, size_rule, exclude, tier_rules, pain_signal, and the rings.
3. Define the rings. Ring 1 is where the ICP's pain is strongest and competition weakest. Later rings move toward cities. Each area is a list of places small enough for one agent (about 4–7 places).
4. Start with step 1 of a run. The master file is created on the first `add-leads`.
