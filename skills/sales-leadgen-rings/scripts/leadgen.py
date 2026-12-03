#!/usr/bin/env python3
"""Ring-based lead generation helper: config state, merging, phone cleanup, export.

Usage (run from the project folder; CONFIG is the client's leadgen/<client>/config.json):
  leadgen.py status CONFIG
  leadgen.py next CONFIG [--n 5]
  leadgen.py migrate CONFIG --ring 1 --date YYYY-MM-DD
  leadgen.py add-leads CONFIG --area AREA_ID DISCOVERY.csv [...]
  leadgen.py add-contacts CONFIG CONTACTS.csv [...]
  leadgen.py set-phone CONFIG --id N --phone NUMBER --source TEXT [--confidence عالية]
  leadgen.py set-tier CONFIG --id N --tier مغلق/مستبعد [--reason TEXT]
  leadgen.py missing CONFIG
  leadgen.py export CONFIG
Only the Python standard library is required; openpyxl is used for the .xlsx copy when available.
"""
import argparse, csv, datetime, json, os, re, shutil, sys

COLS = ['#', 'الأولوية', 'الاسم', 'المنطقة', 'المدينة/القرية', 'النوع', 'عدد الوحدات',
        'هاتف', 'هاتف 2', 'واتساب', 'حسابات التواصل', 'موقع/إيميل', 'رابط خرائط',
        'ثقة الرقم', 'مصدر الرقم', 'ملاحظات التواصل', 'مساحات خضراء', 'الحالة', 'ملاءمة',
        'مؤشر ألم', 'مصدر المنشأة', 'الحلقة', 'منطقة البحث', 'تاريخ الإضافة']
DISCOVERY_COLS = ['الاسم', 'المنطقة', 'المدينة/القرية', 'النوع', 'عدد الوحدات', 'مساحات خضراء',
                  'مؤشر ألم', 'الحالة', 'قناة التواصل', 'المصدر', 'ملاءمة', 'الأولوية المقترحة']
CONTACT_COLS = ['#', 'الاسم', 'هاتف', 'واتساب', 'حسابات التواصل', 'موقع/إيميل', 'رابط خرائط',
                'مصدر الرقم', 'الثقة', 'ملاحظة']
TIER_ORDER = {'A': 0, 'B': 1, 'C': 2, 'متابعة': 3, 'مغلق/مستبعد': 4}
NA = {'', '?', '—', '-', 'لم يُعثر', 'لم يعثر', 'غير معروف'}
TODAY = datetime.date.today().isoformat()


# ---------- config & master ----------
def load_cfg(path):
    cfg = json.load(open(path, encoding='utf-8'))
    cfg['_path'] = os.path.abspath(path)
    return cfg

def save_cfg(cfg):
    path = cfg.pop('_path')
    json.dump(cfg, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    cfg['_path'] = path

def master_path(cfg):
    return os.path.abspath(cfg['master_csv'])

def load_master(cfg):
    p = master_path(cfg)
    if not os.path.exists(p):
        return []
    rows = list(csv.DictReader(open(p, encoding='utf-8-sig')))
    for r in rows:
        for c in COLS:
            r.setdefault(c, '')
            if r[c] is None:
                r[c] = ''
    return rows

def save_master(cfg, rows):
    rows.sort(key=lambda r: (TIER_ORDER.get(r['الأولوية'], 9), int(r['#'])))
    with open(master_path(cfg), 'w', encoding='utf-8-sig', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)

def all_areas(cfg):
    for ring in cfg['rings']:
        for a in ring['areas']:
            yield ring['ring'], a

def find_area(cfg, area_id):
    for ring, a in all_areas(cfg):
        if a['id'] == area_id:
            return ring, a
    sys.exit(f'unknown area id: {area_id}')


# ---------- normalisation ----------
STOP = r'(منتجع|منتجعات|فندق|فنادق|شاليهات|شاليه|فلل|فيلا|نزل|نُزل|استراحة|استراحات|قرية|مخيم|ريزورت|' \
       r'resort|hotel|chalets?|villas?|lodge|camp|the|al|ال)'

def name_key(name):
    s = re.sub(r'\(.*?\)', ' ', name or '')
    s = re.sub(r'[ً-ْـ]', '', s)          # diacritics, tatweel
    s = re.sub('[إأآا]', 'ا', s).replace('ة', 'ه').replace('ى', 'ي')
    s = s.lower()
    s = re.sub(r'\b' + STOP + r'\b', ' ', s)
    s = re.sub(r'^ال|\sال', ' ', s)
    s = re.sub(r'[^\w]', '', s)
    return s

PHONE_RE = re.compile(r'\+?\d[\d \- ]{6,}\d')

def phones(text, cfg):
    cc, nd = cfg.get('country_code', '966'), int(cfg.get('national_digits', 9))
    out, bad = [], []
    for m in PHONE_RE.findall(text or ''):
        d = re.sub(r'\D', '', m)
        if d.startswith('00' + cc):
            d = d[2 + len(cc):]
        elif d.startswith(cc) and len(d) == len(cc) + nd:
            d = d[len(cc):]
        elif d.startswith('0'):
            d = d[1:]
        if len(d) != nd:
            bad.append(m.strip())
            continue
        n = '+' + cc + d
        if n not in out:
            out.append(n)
    return out, bad

def leftover(text):
    t = PHONE_RE.sub('', text or '')
    for w in NA:
        if w:
            t = t.replace(w, '')
    return t.strip(' ;؛,()–-|')

def has(v):
    return (v or '').strip() not in NA


# ---------- commands ----------
def cmd_status(cfg, a):
    rows = load_master(cfg)
    live = [r for r in rows if r['الأولوية'] in ('A', 'B', 'C')]
    withn = [r for r in live if has(r['هاتف']) or has(r['واتساب'])]
    print(f"{cfg['client']}: {len(rows)} rows | live {len(live)} | with number {len(withn)}")
    for t in ('A', 'B', 'C', 'متابعة', 'مغلق/مستبعد'):
        print(f"  {t}: {sum(1 for r in rows if r['الأولوية'] == t)}")
    for ring in cfg['rings']:
        done = sum(1 for x in ring['areas'] if x['status'] == 'done')
        print(f"Ring {ring['ring']} – {ring['name']}: {done}/{len(ring['areas'])} areas done")
        for x in ring['areas']:
            extra = f" found={x.get('found')} {x.get('date', '')}" if x['status'] == 'done' else ''
            print(f"   [{x['status']}] {x['id']} – {x['region']}: {'، '.join(x['places'])}{extra}")

def cmd_next(cfg, a):
    picked = []
    for ring in sorted(cfg['rings'], key=lambda r: r['ring']):
        for x in ring['areas']:
            if x['status'] != 'done' and len(picked) < a.n:
                picked.append({'ring': ring['ring'], **x})
    print(json.dumps(picked, ensure_ascii=False, indent=2))
    if not picked:
        print('All areas are done. Add new areas or a new ring to the config.')

def cmd_migrate(cfg, a):
    rows = load_master(cfg)
    for r in rows:
        if not r['الحلقة']:
            r['الحلقة'] = str(a.ring)
        if not r['تاريخ الإضافة']:
            r['تاريخ الإضافة'] = a.date
    save_master(cfg, rows)
    print(f'migrated {len(rows)} rows to {len(COLS)} columns')

def seed_phones(r, text, source, cfg):
    """Move numbers a discovery agent put in its contact column into the phone columns."""
    if r['هاتف'] or r['واتساب']:
        return False
    p, _ = phones(text, cfg)
    if not p:
        return False
    if 'واتس' in (text or '') and len(p) == 1 and 'هاتف' not in text:
        r['واتساب'] = p[0]
    else:
        r['هاتف'] = p[0]
        r['هاتف 2'] = p[1] if len(p) > 1 else ''
    r['مصدر الرقم'] = f'بحث المنشآت: {source}'.strip()
    r['ثقة الرقم'] = 'متوسطة'
    return True

def cmd_backfill_phones(cfg, a):
    rows = load_master(cfg)
    n = sum(seed_phones(r, r['ملاحظات التواصل'], r['مصدر المنشأة'], cfg) for r in rows
            if r['الأولوية'] in ('A', 'B', 'C') and r['منطقة البحث'] and r['تاريخ الإضافة'] >= a.since)
    flag_shared(rows)
    save_master(cfg, rows)
    print(f'backfilled phones for {n} rows')

def cmd_add_leads(cfg, a):
    ring, area = find_area(cfg, a.area)
    rows = load_master(cfg)
    keys = {name_key(r['الاسم']): r['#'] for r in rows}
    nxt = max([int(r['#']) for r in rows] or [0]) + 1
    added, dups = [], []
    for f in a.files:
        for d in csv.DictReader(open(f, encoding='utf-8-sig')):
            d = {k.strip(): (v or '').strip() for k, v in d.items() if k}
            if not d.get('الاسم'):
                continue
            k = name_key(d['الاسم'])
            if k in keys:
                dups.append((d['الاسم'], keys[k]))
                continue
            tier = d.get('الأولوية المقترحة', 'B').strip() or 'B'
            if tier not in TIER_ORDER:
                tier = 'B'
            r = {c: '' for c in COLS}
            r.update({'#': str(nxt), 'الأولوية': tier, 'الاسم': d['الاسم'], 'المنطقة': d.get('المنطقة', area['region']),
                      'المدينة/القرية': d.get('المدينة/القرية', ''), 'النوع': d.get('النوع', ''),
                      'عدد الوحدات': d.get('عدد الوحدات', ''), 'مساحات خضراء': d.get('مساحات خضراء', ''),
                      'مؤشر ألم': d.get('مؤشر ألم', ''), 'الحالة': d.get('الحالة', ''), 'ملاءمة': d.get('ملاءمة', ''),
                      'مصدر المنشأة': d.get('المصدر', ''), 'ملاحظات التواصل': d.get('قناة التواصل', ''),
                      'الحلقة': str(ring), 'منطقة البحث': area['id'], 'تاريخ الإضافة': TODAY})
            seed_phones(r, d.get('قناة التواصل', ''), d.get('المصدر', ''), cfg)
            rows.append(r)
            keys[k] = r['#']
            added.append(r)
            nxt += 1
    save_master(cfg, rows)
    area.update({'status': 'done', 'found': area.get('found', 0) + len(added), 'date': TODAY})
    save_cfg(cfg)
    ids = [r['#'] for r in added if r['الأولوية'] != 'متابعة']
    print(f"added {len(added)} new rows from {a.area} (ring {ring}); skipped {len(dups)} duplicates")
    for name, old in dups:
        print(f'  dup: {name} -> already #{old}')
    print('ids needing contacts:', ','.join(ids))

def apply_contact(r, c, cfg):
    p, bad_p = phones(c.get('هاتف', ''), cfg)
    w, bad_w = phones(c.get('واتساب', ''), cfg)
    notes = []
    lp, lw = leftover(c.get('هاتف', '')), leftover(c.get('واتساب', ''))
    if lp:
        notes.append(f'عن الهاتف: {lp}')
    if lw:
        notes.append(f'عن الواتساب: {lw}')
    if len(p) > 2:
        notes.append('أرقام إضافية: ' + ' / '.join(p[2:]))
    if bad_p or bad_w:
        notes.append('أرقام بصيغة غير صالحة اتشالت: ' + ' / '.join(bad_p + bad_w))
    r['هاتف'] = p[0] if p else ''
    r['هاتف 2'] = p[1] if len(p) > 1 else ''
    r['واتساب'] = w[0] if w else ''
    for src, dst in (('حسابات التواصل', 'حسابات التواصل'), ('موقع/إيميل', 'موقع/إيميل'),
                     ('رابط خرائط', 'رابط خرائط'), ('مصدر الرقم', 'مصدر الرقم'), ('الثقة', 'ثقة الرقم')):
        v = (c.get(src) or '').strip()
        r[dst] = v if has(v) else ''
    if not (r['هاتف'] or r['واتساب']):
        r['ثقة الرقم'] = ''
    note = (c.get('ملاحظة') or '').strip()
    r['ملاحظات التواصل'] = ' | '.join(x for x in notes + [note] if x)

def flag_shared(rows):
    seen = {}
    for r in rows:
        for k in ('هاتف', 'هاتف 2', 'واتساب'):
            if r[k]:
                seen.setdefault(r[k], set()).add(r['#'])
    for r in rows:
        r['ملاحظات التواصل'] = re.sub(r'^⚠️ نفس الرقم مسجل كمان لـ [^|]*\| ?', '', r['ملاحظات التواصل'])
        others = sorted({o for k in ('هاتف', 'هاتف 2', 'واتساب') if r[k] for o in seen[r[k]] if o != r['#']}, key=int)
        if others:
            r['ملاحظات التواصل'] = f'⚠️ نفس الرقم مسجل كمان لـ #{", #".join(others)} | ' + r['ملاحظات التواصل']

def cmd_add_contacts(cfg, a):
    rows = load_master(cfg)
    by_id = {r['#']: r for r in rows}
    n = 0
    for f in a.files:
        for c in csv.DictReader(open(f, encoding='utf-8-sig')):
            c = {k.strip(): (v or '') for k, v in c.items() if k}
            r = by_id.get(c.get('#', '').strip())
            if not r:
                print(f"  skip unknown # {c.get('#')}")
                continue
            apply_contact(r, c, cfg)
            n += 1
    flag_shared(rows)
    save_master(cfg, rows)
    print(f'updated contacts for {n} rows')
    cmd_export(cfg, a)

def cmd_set_phone(cfg, a):
    rows = load_master(cfg)
    r = next((x for x in rows if x['#'] == str(a.id)), None)
    if not r:
        sys.exit(f'no row #{a.id}')
    p, bad = phones(a.phone, cfg)
    if not p:
        sys.exit(f'not a valid number: {a.phone}')
    if not r['هاتف']:
        r['هاتف'] = p[0]
    elif r['هاتف'] != p[0] and not r['هاتف 2']:
        r['هاتف 2'] = p[0]
    r['مصدر الرقم'] = (r['مصدر الرقم'] + ' | ' if r['مصدر الرقم'] else '') + a.source
    r['ثقة الرقم'] = a.confidence
    flag_shared(rows)
    save_master(cfg, rows)
    print(f"#{a.id}: {r['هاتف']} {r['هاتف 2']}")

def cmd_set_tier(cfg, a):
    if a.tier not in TIER_ORDER:
        sys.exit(f'tier must be one of {list(TIER_ORDER)}')
    rows = load_master(cfg)
    r = next((x for x in rows if x['#'] == str(a.id)), None)
    if not r:
        sys.exit(f'no row #{a.id}')
    r['الأولوية'] = a.tier
    if a.reason:
        r['ملاحظات التواصل'] = f'⚠️ {a.reason} | ' + r['ملاحظات التواصل']
    save_master(cfg, rows)
    print(f"#{a.id} -> {a.tier}")

def cmd_missing(cfg, a):
    for r in load_master(cfg):
        if r['الأولوية'] in ('A', 'B', 'C') and not (r['هاتف'] or r['واتساب']):
            print(f"#{r['#']} [{r['الأولوية']}] {r['الاسم']} – {r['المدينة/القرية']} | maps: {r['رابط خرائط'] or '-'}")

def cmd_export(cfg, a):
    rows = load_master(cfg)
    save_master(cfg, rows)
    out = [master_path(cfg)]
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
        wb = Workbook()
        ws = wb.active
        ws.title = f"{cfg['client']} Leads"[:31]
        ws.sheet_view.rightToLeft = True
        ws.append(COLS)
        for c in ws[1]:
            c.font = Font(bold=True)
        for r in rows:
            ws.append([r[c] for c in COLS])
        for name in ('هاتف', 'هاتف 2', 'واتساب'):
            col = COLS.index(name) + 1
            for cell in ws.iter_rows(min_row=2, min_col=col, max_col=col):
                cell[0].number_format = '@'
        ws.freeze_panes = 'D2'
        xp = os.path.abspath(cfg['master_xlsx'])
        wb.save(xp)
        out.append(xp)
    except ImportError:
        print('openpyxl not installed: skipped .xlsx (CSV is up to date)')
    if cfg.get('desktop_copy'):
        desk = os.path.expanduser('~/Desktop')
        for p in out:
            shutil.copy2(p, desk)
        print('copied to Desktop:', ', '.join(os.path.basename(p) for p in out))
    live = [r for r in rows if r['الأولوية'] in ('A', 'B', 'C')]
    withn = sum(1 for r in live if r['هاتف'] or r['واتساب'])
    print(f'export done: {len(rows)} rows, {len(live)} live, {withn} with a number')


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest='cmd', required=True)
    for name in ('status', 'missing', 'export'):
        s = sp.add_parser(name); s.add_argument('config')
    s = sp.add_parser('next'); s.add_argument('config'); s.add_argument('--n', type=int, default=5)
    s = sp.add_parser('migrate'); s.add_argument('config'); s.add_argument('--ring', type=int, required=True); s.add_argument('--date', required=True)
    s = sp.add_parser('add-leads'); s.add_argument('config'); s.add_argument('--area', required=True); s.add_argument('files', nargs='+')
    s = sp.add_parser('add-contacts'); s.add_argument('config'); s.add_argument('files', nargs='+')
    s = sp.add_parser('set-phone'); s.add_argument('config'); s.add_argument('--id', required=True)
    s.add_argument('--phone', required=True); s.add_argument('--source', required=True); s.add_argument('--confidence', default='عالية')
    s = sp.add_parser('backfill-phones'); s.add_argument('config'); s.add_argument('--since', default='0000')
    s = sp.add_parser('set-tier'); s.add_argument('config'); s.add_argument('--id', required=True)
    s.add_argument('--tier', required=True); s.add_argument('--reason', default='')
    a = ap.parse_args()
    cfg = load_cfg(a.config)
    os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(cfg['_path']))))  # project root = leadgen/<client>/../..
    {'status': cmd_status, 'next': cmd_next, 'migrate': cmd_migrate, 'add-leads': cmd_add_leads,
     'add-contacts': cmd_add_contacts, 'set-phone': cmd_set_phone, 'set-tier': cmd_set_tier, 'backfill-phones': cmd_backfill_phones, 'missing': cmd_missing,
     'export': cmd_export}[a.cmd](cfg, a)

if __name__ == '__main__':
    main()
