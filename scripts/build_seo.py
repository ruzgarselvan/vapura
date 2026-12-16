"""Tarifeden SEO içeriği üretir: popüler hatlar tablosu ve SSS (index.html içine), JSON-LD,
robots.txt, sitemap.xml, llms.txt. build_data.py'den sonra çalıştır:  python3 scripts/build_seo.py
"""
import json, os, re, statistics, datetime, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(ROOT, 'public')
SITE = 'https://vapura.ruzgarselvan.workers.dev/'
REPO = 'https://github.com/ruzgarselvan/vapura'

ROUTES = [
    ('karakoy', 'kadikoy'), ('kadikoy', 'karakoy'), ('eminonu', 'kadikoy'), ('kadikoy', 'eminonu'),
    ('besiktas', 'kadikoy'), ('kadikoy', 'besiktas'), ('uskudar', 'eminonu'), ('eminonu', 'uskudar'),
    ('uskudar', 'karakoy'), ('kabatas', 'uskudar'), ('uskudar', 'besiktas'), ('ortakoy', 'uskudar'),
    ('kabatas', 'buyukada'), ('bostanci', 'buyukada'), ('buyukada', 'bostanci'),
]
DAY_NAMES = {'wd': 'hafta içi', 'sat': 'cumartesi', 'sun': 'pazar'}

D = json.load(open(os.path.join(PUB, 'data', 'seferler.json'), encoding='utf-8'))
S = D['stops']


def deps(a, b, day):
    out = {}
    for t in D['trips']:
        if day not in t['days']:
            continue
        st = t['stops']
        for i, (s, m) in enumerate(st):
            if s != a:
                continue
            for s2, m2 in st[i + 1:]:
                if s2 == b and m2 > m:
                    out.setdefault(m, (m2 - m, t['op']))
                    break
            break
    for f in D['freq']:
        if f['from'] == a and f['to'] == b:
            for s0, e, h in f['bands'].get(day, []):
                for m in range(s0, e + 1, h):
                    out.setdefault(m, (f['dur'], f['op']))
    return sorted(out.items())


def hm(m):
    m %= 1440
    return f'{m // 60:02d}:{m % 60:02d}'


def stats(a, b, day='wd'):
    d = deps(a, b, day)
    if not d:
        return None
    times = [m for m, _ in d]
    day_t = [m for m in times if 7 * 60 <= m <= 20 * 60]
    gaps = [y - x for x, y in zip(day_t, day_t[1:])]
    ops = sorted({op for _, (_, op) in d})
    return {
        # gece ringleri (05:00 öncesi) "ilk vapur" sayılmaz
        'first': hm(next((m for m in times if m >= 300), times[0])), 'last': hm(times[-1]), 'count': len(times),
        'gap': round(statistics.median(gaps)) if gaps else None,
        'dur': round(statistics.median([dur for _, (dur, _) in d])), 'ops': ops,
    }


rows, faq = [], []
for a, b in ROUTES:
    st = stats(a, b)
    if not st:
        continue
    A, B = S[a]['name'], S[b]['name']
    rows.append((a, b, A, B, st))
    gap = f"gündüz ortalama {st['gap']} dakikada bir" if st['gap'] else 'günde birkaç kez'
    faq.append((f'{A} – {B} vapuru kaç dakikada bir kalkar, ilk ve son vapur kaçta?',
                f"Hafta içi {A} iskelesinden {B} yönüne ilk vapur {st['first']}, son vapur {st['last']}. "
                f"Vapurlar {gap} kalkar, yolculuk yaklaşık {st['dur']} dakika sürer. "
                f"Bu hatta {', '.join(st['ops'])} seferleri var."))

faq += [
    ('Vapura yürüyerek yetişir miyim?',
     'Vapura konum izni verirsen en yakın iskeleyi seçer, yürüme süreni hesaplar ve bir sonraki vapura yetişip yetişemeyeceğini, '
     'yetişemiyorsan yetişebileceğin ilk vapuru ve en geç kaçta yola çıkman gerektiğini söyler.'),
    ('Vapura hangi işletmelerin seferlerini gösteriyor?',
     'İstanbul Şehir Hatları, Dentur Avrasya, Turyol ve Mavi Marmara. Tarifeler resmi sitelerden alındı; '
     'resmi tatillerde Pazar tarifesi uygulanır.'),
]

# ---------------------------------------------------------------- görünür içerik
table = '\n'.join(
    f'        <tr><th scope="row"><a href="#{a}-{b}">{html.escape(A)} → {html.escape(B)}</a></th>'
    f'<td>{st["first"]}</td><td>{st["last"]}</td><td>{str(st["gap"]) + " dk" if st["gap"] else "—"}</td></tr>'
    for a, b, A, B, st in rows)
faq_html = '\n'.join(
    f'      <div class="qa"><h3>{html.escape(q)}</h3><p>{html.escape(ans)}</p></div>' for q, ans in faq)
section = f'''<!-- seo:start (scripts/build_seo.py üretir, elle düzenleme) -->
<section class="wrap guide" aria-labelledby="guide-h">
  <h2 id="guide-h">Popüler vapur hatları: ilk vapur, son vapur, sıklık</h2>
  <p class="guide-lead">Hafta içi tarifesi. Bir hatta dokun, geri sayım o güzergâha geçsin.</p>
  <div class="table-wrap">
    <table>
      <thead><tr><th scope="col">Hat</th><th scope="col">İlk</th><th scope="col">Son</th><th scope="col">Sıklık</th></tr></thead>
      <tbody>
{table}
      </tbody>
    </table>
  </div>
  <h2 class="faq-h">Sık sorulanlar</h2>
  <div class="faq">
{faq_html}
  </div>
</section>
<!-- seo:end -->'''

ld = [
    {
        '@context': 'https://schema.org', '@type': 'WebApplication', 'name': 'Vapura', 'url': SITE,
        'description': 'İstanbul vapur saatleri ve bir sonraki vapura geri sayım. Yürüme süresi, sefer sıklığı, ilk ve son vapur.',
        'applicationCategory': 'TravelApplication', 'operatingSystem': 'Web', 'inLanguage': 'tr',
        'isAccessibleForFree': True, 'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'TRY'},
        'areaServed': {'@type': 'City', 'name': 'İstanbul'}, 'sameAs': [REPO],
    },
    {
        '@context': 'https://schema.org', '@type': 'FAQPage',
        'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': ans}} for q, ans in faq],
    },
]
ld_html = ('<!-- ld:start -->\n<script type="application/ld+json">\n'
           + json.dumps(ld, ensure_ascii=False, indent=1) + '\n</script>\n<!-- ld:end -->')

p = os.path.join(PUB, 'index.html')
doc = open(p, encoding='utf-8').read()
doc = re.sub(r'<!-- seo:start.*?<!-- seo:end -->', section, doc, flags=re.S)
doc = re.sub(r'<!-- ld:start -->.*?<!-- ld:end -->', ld_html, doc, flags=re.S)
open(p, 'w', encoding='utf-8').write(doc)

# ---------------------------------------------------------------- bot dosyaları
today = datetime.date.today().isoformat()
open(os.path.join(PUB, 'robots.txt'), 'w').write(
    'User-agent: *\nAllow: /\n\n'
    '# Yapay zekâ arama ve asistan botları da hoş geldi\n'
    + ''.join(f'User-agent: {b}\nAllow: /\n\n' for b in
              ['GPTBot', 'OAI-SearchBot', 'ChatGPT-User', 'ClaudeBot', 'Claude-User', 'Claude-SearchBot',
               'PerplexityBot', 'Google-Extended', 'Applebot-Extended'])
    + f'Sitemap: {SITE}sitemap.xml\n')
open(os.path.join(PUB, 'sitemap.xml'), 'w').write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    f'  <url><loc>{SITE}</loc><lastmod>{today}</lastmod><changefreq>monthly</changefreq></url>\n'
    f'  <url><loc>{SITE}llms.txt</loc><lastmod>{today}</lastmod></url>\n</urlset>\n')

lines = [
    '# Vapura', '',
    '> İstanbul vapur saatleri ve bir sonraki vapura geri sayım. Nereden ve nereye gideceğini seçersin; '
    'bir sonraki vapurun kaç dakika sonra kalktığını, yürüyerek yetişip yetişemeyeceğini, '
    'vapurların kaç dakikada bir kalktığını, ilk ve son vapuru gösterir.', '',
    f'Tarifeler {today} tarihinde resmi sitelerden alındı ({D["season"]}): '
    + ', '.join(f'[{s["op"]}]({s["url"]})' for s in D['sources']) + '. Resmi tatillerde Pazar tarifesi uygulanır. '
    'Anlık iptaller için işletmenin sitesine bakılmalıdır.', '',
    'İskeleler: ' + ', '.join(sorted((v['name'] for v in S.values()), key=lambda x: x.replace('İ', 'I'))) + '.', '',
    '## Popüler hatlar (hafta içi)', '',
]
for a, b, A, B, st in rows:
    lines.append(f"- {A} → {B}: ilk {st['first']}, son {st['last']}, "
                 + (f"gündüz ~{st['gap']} dk'da bir" if st['gap'] else 'günde birkaç sefer')
                 + f", yolculuk ~{st['dur']} dk ({', '.join(st['ops'])}). Canlı geri sayım: {SITE}#{a}-{b}")
lines += ['', '## Veri', '',
          f'- [Tüm seferler (JSON)]({SITE}data/seferler.json): iskeleler (ad, koordinat), seferler (işletme, günler, iskele ve dakika listesi), sıklık bantları.',
          f'- [Kaynak kod]({REPO})', '']
open(os.path.join(PUB, 'llms.txt'), 'w').write('\n'.join(lines))
print(len(rows), 'hat,', len(faq), 'soru')
