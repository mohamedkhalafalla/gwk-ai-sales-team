# Discovery agent brief (fill the {placeholders} from config.json and the area)

Send one `general-purpose` agent per area, all in one message. Paste this text with the placeholders filled:

---
You are building a B2B lead list for {client}. Target: {target}. Size rule: {size_rule}.
Exclude: {exclude as bullet list}.

YOUR AREA (ring {ring} – {ring_name}): {region} — places: {places}. Search every place in the list, plus nearby villages/coasts in the same area you discover along the way.

The master list already has these establishments — do NOT return them again: read the "الاسم" column of "{project_root}/{master_csv}".

Find as many REAL, operating or under-construction establishments as you can (aim 12–25). Use WebSearch in Arabic and English (e.g. "منتجع <place>", "شاليهات <place>", "نزل <place>", "<place> resort"), and open promising pages (Google Maps listings surfaced in search, Booking/Trip.com/Expedia pages, gathern.co, regional tourism directories, Instagram/TikTok/Snapchat bios, news, furas.momah.gov.sa and investsaudi.sa for new projects). If WebFetch can't read Google Maps, use the built-in browser tools (mcp__Claude_Browser__*) only if they're available to you.

Rules:
- Never invent a name, number, or fact. Unknown → "?".
- Business contact channels the establishment publishes only (booking phone/WhatsApp, official accounts, website). No personal data about private individuals.
- Pain signal: {pain_signal}. Only if you actually read it (e.g. in a review), with a ≤15-word quote. Otherwise "لم يُرصد".
- Suggested tier using these rules: {tier_rules}

Write a UTF-8 CSV to "{run_dir}/discovery-{area_id}.csv" with exactly this header:
الاسم,المنطقة,المدينة/القرية,النوع,عدد الوحدات,مساحات خضراء,مؤشر ألم,الحالة,قناة التواصل,المصدر,ملاءمة,الأولوية المقترحة
(الأولوية المقترحة is one of: A, B, C, متابعة. Quote fields that contain commas. المصدر = the URL you used.)
Then reply in 3–5 lines: how many rows, which places returned nothing, and anything you excluded and why.
---
