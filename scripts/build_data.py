"""Ham tarifeleri (data/raw/*) tek bir data/seferler.json dosyasına çevirir.

Kullanım:  python3 scripts/build_data.py
Girdi:     data/raw/sehirhatlari.json   (scripts/parse_sehirhatlari.py çıktısı)
           data/raw/turyol.json         (Turyol tarife formundan)
           data/raw/dentur.txt, data/raw/mavimarmara.txt  (elle aktarılan metin)
"""
import json, re, os, statistics, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'data', 'raw')

# ---------------------------------------------------------------- iskeleler
STOPS = {
    'eminonu': ('Eminönü', 41.0176, 28.9739, 'avrupa'),
    'sirkeci': ('Sirkeci', 41.0158, 28.9800, 'avrupa'),
    'karakoy': ('Karaköy', 41.0219, 28.9768, 'avrupa'),
    'kabatas': ('Kabataş', 41.0336, 28.9930, 'avrupa'),
    'besiktas': ('Beşiktaş', 41.0413, 29.0067, 'avrupa'),
    'ortakoy': ('Ortaköy', 41.0473, 29.0265, 'avrupa'),
    'arnavutkoy': ('Arnavutköy', 41.0671, 29.0436, 'avrupa'),
    'bebek': ('Bebek', 41.0772, 29.0440, 'avrupa'),
    'emirgan': ('Emirgan', 41.1046, 29.0562, 'avrupa'),
    'istinye': ('İstinye', 41.1132, 29.0593, 'avrupa'),
    'buyukdere': ('Büyükdere', 41.1621, 29.0466, 'avrupa'),
    'sariyer': ('Sarıyer', 41.1677, 29.0573, 'avrupa'),
    'rumelikavagi': ('Rumelikavağı', 41.1828, 29.0747, 'avrupa'),
    'kasimpasa': ('Kasımpaşa', 41.0325, 28.9662, 'avrupa'),
    'fener': ('Fener', 41.0302, 28.9520, 'avrupa'),
    'balat': ('Balat', 41.0345, 28.9483, 'avrupa'),
    'haskoy': ('Hasköy', 41.0398, 28.9468, 'avrupa'),
    'ayvansaray': ('Ayvansaray', 41.0428, 28.9417, 'avrupa'),
    'sutluce': ('Sütlüce', 41.0478, 28.9437, 'avrupa'),
    'eyupsultan': ('Eyüpsultan', 41.0483, 28.9343, 'avrupa'),
    'uskudar': ('Üsküdar', 41.0270, 29.0150, 'anadolu'),
    'kuzguncuk': ('Kuzguncuk', 41.0357, 29.0318, 'anadolu'),
    'beylerbeyi': ('Beylerbeyi', 41.0452, 29.0447, 'anadolu'),
    'cengelkoy': ('Çengelköy', 41.0512, 29.0518, 'anadolu'),
    'kandilli': ('Kandilli', 41.0738, 29.0583, 'anadolu'),
    'kucuksu': ('Küçüksu', 41.0787, 29.0640, 'anadolu'),
    'anadoluhisari': ('Anadolu Hisarı', 41.0824, 29.0662, 'anadolu'),
    'asiyan': ('Aşiyan', 41.0853, 29.0560, 'avrupa'),
    'kanlica': ('Kanlıca', 41.0996, 29.0667, 'anadolu'),
    'cubuklu': ('Çubuklu', 41.1062, 29.0822, 'anadolu'),
    'pasabahce': ('Paşabahçe', 41.1168, 29.0893, 'anadolu'),
    'beykoz': ('Beykoz', 41.1353, 29.0932, 'anadolu'),
    'anadolukavagi': ('Anadolukavağı', 41.1747, 29.0893, 'anadolu'),
    'kadikoy': ('Kadıköy', 40.9926, 29.0230, 'anadolu'),
    'moda': ('Moda', 40.9822, 29.0262, 'anadolu'),
    'bostanci': ('Bostancı', 40.9527, 29.0952, 'anadolu'),
    'maltepe': ('Maltepe', 40.9183, 29.1302, 'anadolu'),
    'pendik': ('Pendik', 40.8758, 29.2335, 'anadolu'),
    'tuzla': ('Tuzla', 40.8160, 29.3015, 'anadolu'),
    'kinaliada': ('Kınalıada', 40.9094, 29.0527, 'adalar'),
    'burgazada': ('Burgazada', 40.8801, 29.0671, 'adalar'),
    'heybeliada': ('Heybeliada', 40.8771, 29.0992, 'adalar'),
    'buyukada': ('Büyükada', 40.8741, 29.1289, 'adalar'),
    'sedefadasi': ('Sedef Adası', 40.8548, 29.1497, 'adalar'),
}

TR = str.maketrans('çğıöşüÇĞİÖŞÜâ', 'cgiosuCGIOSUa')


def stop_id(name):
    n = name.strip()
    n = re.sub(r'\((?:K|V|Eski|Yeni)\)', '', n)
    n = n.replace('A.Hisari', 'Anadolu Hisarı').replace('A.Hisarı', 'Anadolu Hisarı')
    n = n.replace('İ', 'i').replace('I', 'ı').lower()
    key = n.translate(TR)
    key = re.sub(r'[^a-z]', '', key)
    key = key.replace('iskele', '').replace('metro', '').replace('yeni', '')
    if key not in STOPS:
        raise KeyError(f'bilinmeyen iskele: {name!r} -> {key}')
    return key


def hm(s):
    m = re.search(r'(\d{1,2})[:.](\d\d)', s)
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def head_days(head):
    h = head.lower().replace('i̇', 'i')
    h = h.translate(TR)
    if 'cuma' in h and 'baglayan' in h:
        return ['fri', 'sat']
    if 'her' in h and 'gun' in h:
        return ['wd', 'sat', 'sun']
    has_wd = 'hafta ici' in h or 'haftaici' in h
    has_sat = 'cumartesi' in h
    has_sun = 'pazar' in h
    days = [d for d, ok in (('wd', has_wd), ('sat', has_sat), ('sun', has_sun)) if ok]
    if not days:
        raise ValueError(f'gün başlığı anlaşılmadı: {head!r}')
    return days


# Şehir Hatları dipnotları: yıldız sayısı -> kural (sayfa sayfa elle okundu)
NOSUN = ('nosun', None)
SUNONLY = ('only', ['sun'])
WDONLY = ('only', ['wd'])
FOOTNOTES = {
    'anadolukavagi-rumelikavagi-sariyer-168': {1: NOSUN, 2: SUNONLY},
    'besiktas-halic-hatti-2019': {1: NOSUN, 2: SUNONLY},
    'beykoz-sariyer-767': {1: NOSUN, 2: SUNONLY},
    'cengelkoy-istinye-170': {1: ('nosat', None)},
    'cengelkoy-kuzguncuk-besiktas-kabatas-hatti-2021': {1: NOSUN},
    'kadikoy-besiktas-165': {1: WDONLY, 2: NOSUN},
    'kadikoy-halic-hatti-2017': {1: NOSUN, 2: SUNONLY},
    'kadikoy-karakoy-besiktas-768': {1: ('note', "Kadıköy Eski İskele'den"), 2: ('note', "Kadıköy Yeni İskele'den")},
    'kadikoy-karakoy-eminonu-163': {1: WDONLY, 2: NOSUN, 3: ('dropcell', None)},
    'kadikoy-sariyer-171': {1: ('note', "Kadıköy Eski İskele'den")},
    'maltepe-buyukada-heybeliada-burgazada-kinaliada-hatti-2020': {1: NOSUN},
    'ortakoy-besiktas-eminonu-2078': {1: ('only', ['sat', 'sun'])},
    'ortakoy-uskudar-kadikoy-173': {1: ('ignore', None)},
    'uskudar-halic-hatti-37': {1: NOSUN, 2: SUNONLY},
    'uskudar-karakoy-eminonu-164': {1: NOSUN},
    'asiyan-anadolu-hisari-kucuksu-ring-hatti-2014': {1: ('ignore', None)},
}

# Tek iskele sütunlu (karşılıklı) hatlar: diğer uç + tahmini süre (dk)
SHUTTLES = {
    'kadikoy-besiktas-165': (('kadikoy', 'besiktas'), 20),
    'kadikoy-kabatas-766': (('kadikoy', 'kabatas'), 20),
    'beykoz-sariyer-767': (('beykoz', 'sariyer'), 15),
    'istinye-cubuklu-3598': (('istinye', 'cubuklu'), 10),
    'kucuksu-istinye-175': (('kucuksu', 'istinye'), 20),
    'uskudar-asiyan-2015': (('uskudar', 'asiyan'), 25),
}

LINE_NAMES = {}

trips = []


def add_trip(op, line, days, stops, note=None, approx=False, src=None):
    # stops: [(stop_id, minutes)] ; zaman sırası ve gece yarısı düzeltmesi
    if len(stops) < 2:
        return
    trips.append({'op': op, 'line': line, 'days': days, 'stops': stops,
                  'note': note, 'approx': approx, 'src': src})


def build_sehirhatlari():
    raw = json.load(open(os.path.join(RAW, 'sehirhatlari.json'), encoding='utf-8'))
    for L in raw:
        slug = L['slug']
        title = L['title'].split('|')[0].strip()
        title = re.sub(r'\s*-\s*Şehir Hatları.*', '', title)
        fn = FOOTNOTES.get(slug, {})
        last_head = None
        seen = set()
        for t in L['tables']:
            head = t['head'][0] if t['head'] else last_head
            if head is None:
                raise ValueError(slug)
            last_head = head
            base_days = head_days(head)
            stop_ids = [stop_id(s.title() if s.isupper() else s) for s in t['stops']]
            shuttle = SHUTTLES.get(slug)
            prev_first = None
            for row in t['rows']:
                stars = max((len(re.findall(r'\*', c)) for c in row), default=0)
                days = list(base_days)
                note = None
                rule = fn.get(stars) if stars else None
                if rule:
                    kind, val = rule
                    if kind == 'nosun':
                        days = [d for d in days if d != 'sun']
                    elif kind == 'nosat':
                        days = [d for d in days if d != 'sat']
                    elif kind == 'only':
                        days = [d for d in days if d in val] or list(val)
                    elif kind == 'note':
                        note = val
                elif stars and slug not in FOOTNOTES:
                    raise ValueError(f'dipnotu tanımsız: {slug} {row}')
                if not days:
                    continue
                pts = []
                for i, c in enumerate(row):
                    if i >= len(stop_ids):
                        break
                    m = hm(c)
                    if m is None:
                        continue
                    if rule and rule[0] == 'dropcell' and '*' * stars in c:
                        continue
                    pts.append([stop_ids[i], m, c.strip().startswith('(')])
                if not pts:
                    continue
                if shuttle:
                    (a, b), dur = shuttle
                    origin = stop_ids[0]
                    dest = b if origin == a else a
                    dep = pts[0][1]
                    if prev_first is not None and dep < prev_first - 600:
                        dep += 1440
                    prev_first = dep
                    stops = [(origin, dep), (dest, dep + dur)]
                    approx = True
                else:
                    # gece yarısı geçişi (tablo içinde)
                    first = pts[0][1]
                    roll = 0
                    if prev_first is not None and first + roll < prev_first - 600:
                        roll = 1440
                    stops = []
                    last = None
                    for sid, m, paren in pts:
                        m += roll
                        if last is not None and m < last - 600:
                            m += 1440
                        stops.append((sid, m, paren))
                        if not paren:
                            last = m
                    prev_first = stops[0][1] if not stops[0][2] else prev_first
                    # parantezsizlerde aynı/geri giden saat: veri hatası, at
                    clean = []
                    lastm = None
                    for sid, m, paren in stops:
                        if not paren and lastm is not None and m <= lastm:
                            clean.append((sid, None))  # aynı/geri saat: tahminle doldurulacak
                            continue
                        clean.append((sid, m))
                        if not paren:
                            lastm = m
                    stops = clean if any(m is None for _, m in clean) else sorted(clean, key=lambda x: x[1])
                    approx = False
                if slug == 'kadikoy-karakoy-besiktas-768':
                    # gece seferleri: Cuma ve Cumartesi gecesi (takvimde Cmt/Paz sabahı)
                    stops = [(s, None if m is None else (m + 1440 if m < 720 else m)) for s, m in stops]
                key = (tuple(stops), tuple(days))
                if key in seen:
                    continue
                seen.add(key)
                add_trip('Şehir Hatları', title, days, stops, note, approx,
                         f'https://sehirhatlari.istanbul/tr/seferler/ic-hatlar/x/{slug}')


TURYOL_DUR = {('kadikoy', 'karakoy'): 20, ('kadikoy', 'eminonu'): 25, ('uskudar', 'karakoy'): 15,
              ('uskudar', 'eminonu'): 15}


def build_turyol():
    raw = json.load(open(os.path.join(RAW, 'turyol.json'), encoding='utf-8'))
    for k, cols in raw.items():
        if k.startswith('A_'):
            continue
        a, b = k.split('__')
        pier_note = None
        if a.startswith('kadikoy') or b.startswith('kadikoy'):
            pier_note = 'Kadıköy Metro İskelesi' if 'metro' in k else 'Kadıköy Yeni İskele (Turyol)'
        a, b = stop_id(a.split('_')[0]), stop_id(b.split('_')[0])
        dur = TURYOL_DUR.get((a, b)) or TURYOL_DUR.get((b, a))
        for day, times in cols.items():
            prev = None
            for t in times:
                m = hm(t)
                if prev is not None and m < prev - 600:
                    m += 1440
                prev = m
                add_trip('Turyol', 'Turyol şehir içi', [day], [(a, m), (b, m + dur)], pier_note, True,
                         'https://www.turyol.com/Home/Tarifeler')


def build_dentur():
    # Beşiktaş–Kadıköy: iki yönden 30 dk'da bir, aynı saatler (sitede liste)
    wdsat = [hm(f'{h:02d}:{m:02d}') for h in range(7, 22) for m in (0, 30) if (h, m) >= (7, 30) and (h, m) <= (21, 0)]
    sun = [x for x in wdsat if x >= hm('08:30')]
    src = 'https://www.denturavrasya.com/tr-TR/hatlarimiz/besiktaskadikoy'
    for days, times in ((['wd', 'sat'], wdsat), (['sun'], sun)):
        for m in times:
            add_trip('Dentur Avrasya', 'Beşiktaş – Kadıköy', days, [('besiktas', m), ('kadikoy', m + 25)], None, True, src)
            add_trip('Dentur Avrasya', 'Beşiktaş – Kadıköy', days, [('kadikoy', m), ('besiktas', m + 25)], None, True, src)
    # Adalar turizm seferi (kış tarifesi, hafta içi = hafta sonu)
    src = 'https://www.denturavrasya.com/tr-TR/hatlarimiz/adalar'
    go = [['09:30', '09:45', '10:00', '11:00', '11:15'], ['11:30', '11:45', '12:00', '13:00', '13:15']]
    back = [['14:30', '14:45', '15:45', '16:00', '16:15'], ['15:30', '15:45', '16:45', '17:00', '17:15']]
    for row in go:
        add_trip('Dentur Avrasya', 'Adalar turizm seferi', ['wd', 'sat', 'sun'],
                 list(zip(['besiktas', 'kabatas', 'sirkeci', 'heybeliada', 'buyukada'], map(hm, row))), 'Turizm seferi, ayrı bilet', False, src)
    for row in back:
        add_trip('Dentur Avrasya', 'Adalar turizm seferi', ['wd', 'sat', 'sun'],
                 list(zip(['buyukada', 'heybeliada', 'sirkeci', 'kabatas', 'besiktas'], map(hm, row))), 'Turizm seferi, ayrı bilet', False, src)


FREQ = [
    # Dentur Üsküdar–Kabataş
    {'op': 'Dentur Avrasya', 'line': 'Üsküdar – Kabataş', 'from': 'uskudar', 'to': 'kabatas', 'dur': 15,
     'src': 'https://www.denturavrasya.com/tr-TR/hatlarimiz/uskudar-kabatas',
     'bands': {'wd': [['06:45', '21:00', 10], ['21:00', '24:00', 20]],
               'sat': [['08:00', '21:00', 15], ['21:00', '24:00', 20]],
               'sun': [['09:00', '21:00', 20], ['21:00', '24:00', 20]]}},
    {'op': 'Dentur Avrasya', 'line': 'Üsküdar – Kabataş', 'from': 'kabatas', 'to': 'uskudar', 'dur': 15,
     'src': 'https://www.denturavrasya.com/tr-TR/hatlarimiz/uskudar-kabatas',
     'bands': {'wd': [['06:55', '21:10', 10], ['21:10', '24:15', 20]],
               'sat': [['08:10', '21:10', 15], ['21:10', '24:15', 20]],
               'sun': [['09:10', '21:10', 20], ['21:10', '24:15', 20]]}},
    # Dentur Üsküdar–Beşiktaş: "arası sürekli sefer" (aralık yazmıyor, ~15 dk varsayıldı)
    {'op': 'Dentur Avrasya', 'line': 'Üsküdar – Beşiktaş', 'from': 'uskudar', 'to': 'besiktas', 'dur': 15,
     'src': 'https://www.denturavrasya.com/tr-TR/hatlarimiz/uskudar-besiktas',
     'bands': {'wd': [['06:10', '24:45', 15]], 'sat': [['06:10', '24:45', 15]], 'sun': [['06:20', '24:45', 15]]},
     'note': 'Sürekli ring seferi; aralık sitede yazmıyor, ~15 dk varsayıldı'},
    {'op': 'Dentur Avrasya', 'line': 'Üsküdar – Beşiktaş', 'from': 'besiktas', 'to': 'uskudar', 'dur': 15,
     'src': 'https://www.denturavrasya.com/tr-TR/hatlarimiz/uskudar-besiktas',
     'bands': {'wd': [['06:20', '25:00', 15]], 'sat': [['06:20', '25:00', 15]], 'sun': [['06:30', '25:00', 15]]},
     'note': 'Sürekli ring seferi; aralık sitede yazmıyor, ~15 dk varsayıldı'},
]


def hm24(s):
    h, m = s.split(':')
    return int(h) * 60 + int(m)


# Mavi Marmara Bostancı–Adalar: kalkış saati + güzergâh. Ara süreler tahmini.
MM_LEG = {('bostanci', 'kinaliada'): 15, ('kinaliada', 'burgazada'): 10, ('bostanci', 'heybeliada'): 20,
          ('heybeliada', 'buyukada'): 10, ('bostanci', 'buyukada'): 25, ('burgazada', 'heybeliada'): 10}


def leg(a, b):
    return MM_LEG.get((a, b)) or MM_LEG.get((b, a))


def build_mavimarmara():
    src = 'https://mavimarmara.net/tarifeler'
    data = json.load(open(os.path.join(RAW, 'mavimarmara.json'), encoding='utf-8'))
    for origin, rows in data.items():
        for t, route, star in rows:
            seq = [origin] + [stop_id(x.replace('DİREKT', '').strip().title()) for x in re.split(r'\s*-\s*', route) if x.strip()]
            m = hm(t)
            stops = [(seq[0], m)]
            for a, b in zip(seq, seq[1:]):
                m += leg(a, b)
                stops.append((b, m))
            days = ['wd', 'sat'] if star else ['wd', 'sat', 'sun']
            add_trip('Mavi Marmara', 'Bostancı – Adalar', days, stops, None, True, src)


def fill_unknown():
    pair = {}
    for t in trips:
        S = t['stops']
        for (a, x), (b, y) in zip(S, S[1:]):
            if x is not None and y is not None and 0 < y - x < 120:
                pair.setdefault((a, b), []).append(y - x)
    med = {k: statistics.median(v) for k, v in pair.items()}
    for t in trips:
        S = t['stops']
        if all(m is not None for _, m in S):
            continue
        out = []
        for sid, m in S:
            if m is None:
                if out and (out[-1][0], sid) in med:
                    out.append((sid, out[-1][1] + int(med[(out[-1][0], sid)])))
                    t['approx'] = True
            else:
                out.append((sid, m))
        t['stops'] = out
    trips[:] = [t for t in trips if len(t['stops']) >= 2]


# Sitede gösterilen iskeleler: şehir merkezi + Bostancı + Adalar. Diğerleri seferlerden ayıklanır.
KEEP = {'eminonu', 'sirkeci', 'karakoy', 'kabatas', 'besiktas', 'ortakoy', 'bebek', 'uskudar', 'kadikoy', 'moda', 'bostanci',
        'kinaliada', 'burgazada', 'heybeliada', 'buyukada'}


def keep_core():
    for t in trips:
        t['stops'] = [(s, m) for s, m in t['stops'] if s in KEEP]
    trips[:] = [t for t in trips if len({s for s, _ in t['stops']}) >= 2]
    FREQ[:] = [f for f in FREQ if f['from'] in KEEP and f['to'] in KEEP]


def main():
    build_sehirhatlari()
    build_turyol()
    build_dentur()
    build_mavimarmara()
    fill_unknown()
    keep_core()
    used = sorted({s for t in trips for s, _ in t['stops']} | {f['from'] for f in FREQ} | {f['to'] for f in FREQ})
    out = {
        'generated': datetime.date.today().isoformat(),
        'season': '2026–2027 kış tarifesi',
        'sources': [
            {'op': 'Şehir Hatları', 'url': 'https://sehirhatlari.istanbul/tr/seferler/ic-hatlar'},
            {'op': 'Dentur Avrasya', 'url': 'https://www.denturavrasya.com/tr-TR/hatlarimiz'},
            {'op': 'Turyol', 'url': 'https://www.turyol.com/Home/Tarifeler'},
            {'op': 'Mavi Marmara', 'url': 'https://mavimarmara.net/tarifeler'},
        ],
        'holidays': HOLIDAYS,
        'stops': {k: {'name': STOPS[k][0], 'lat': STOPS[k][1], 'lon': STOPS[k][2], 'side': STOPS[k][3]} for k in used},
        'trips': [{k: v for k, v in t.items() if v not in (None, False)} | {'stops': [[s, m] for s, m in t['stops']]} for t in trips],
        'freq': [{**f, 'bands': {d: [[hm24(a), hm24(b), h] for a, b, h in v] for d, v in f['bands'].items()}} for f in FREQ],
    }
    os.makedirs(os.path.join(ROOT, 'public', 'data'), exist_ok=True)
    with open(os.path.join(ROOT, 'public', 'data', 'seferler.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print(len(trips), 'sefer,', len(FREQ), 'sıklık bandı,', len(used), 'iskele')


# Resmi tatiller (Pazar tarifesi uygulanır). Dini bayramlar takvime göre yaklaşık.
HOLIDAYS = [
    '2026-01-01', '2026-03-20', '2026-03-21', '2026-03-22', '2026-04-23', '2026-05-01', '2026-05-19',
    '2026-05-27', '2026-05-28', '2026-05-29', '2026-05-30', '2026-07-15', '2026-08-30', '2026-10-29',
    '2027-01-01', '2027-03-09', '2027-03-10', '2027-03-11', '2027-04-23', '2027-05-01', '2027-05-16',
    '2027-05-17', '2027-05-18', '2027-05-19', '2027-07-15', '2027-08-30', '2027-10-29',
]

if __name__ == '__main__':
    main()
