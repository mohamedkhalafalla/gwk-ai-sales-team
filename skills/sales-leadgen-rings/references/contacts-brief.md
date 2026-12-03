# Contacts agent brief (fill the {placeholders})

Send one `general-purpose` agent per batch of up to 16 row ids, all in one message:

---
Lead-generation task for {client}. Goal: find working BUSINESS contact numbers for specific establishments.

Input: read "{project_root}/{master_csv}" (UTF-8 with BOM). Column "#" is the id. Handle ONLY rows with # in: {ids}. Each row has name, region, place, type, a source URL (مصدر المنشأة) and sometimes a contact hint (ملاحظات التواصل).

For each one find: phone (landline or mobile), WhatsApp, Instagram/Snapchat/X/TikTok handle, website/email, Google Maps link. Search Arabic and English ("<name> <place> رقم", "<name> واتساب", "<name> instagram"). Good sources: Google Maps listings, gathern.co, the establishment's own social bios and website, Trip.com/Booking pages, regional directories (e.g. yallaasir.com), news.
Google Maps phone numbers: if the built-in browser tools (mcp__Claude_Browser__*) are available to you, open the listing (add &hl=ar), wait ~4 s, then use find "الهاتف:"; also check for "مغلق نهائيًا". Do not call Google's internal data endpoints.

Rules:
- Never invent or guess a number. Record only numbers you saw on a page, with that page's URL in "مصدر الرقم".
- Only channels the establishment publishes for bookings/enquiries. No personal numbers of staff (e.g. a "guard" number), no booking-agency or OTA call-centre numbers (put those in the note instead).
- Confidence: "عالية" = own site/official account/Google Maps listing, or 2 independent sources; "متوسطة" = one directory/booking site; "منخفضة" = before 2024 or unclear ownership.
- Nothing found after a reasonable search → "لم يُعثر".
- If the place is permanently closed or not actually lodging, say so at the start of "ملاحظة" with the word "مغلق" or "ليس سكن".

Write a UTF-8 CSV to "{run_dir}/contacts-{batch}.csv" with exactly this header:
#,الاسم,هاتف,واتساب,حسابات التواصل,موقع/إيميل,رابط خرائط,مصدر الرقم,الثقة,ملاحظة
(one row per id; quote fields with commas; numbers in +{country_code} format where possible).
Then reply in 3–5 lines: how many have a phone/WhatsApp, and which look closed, duplicated, or wrong.
---
