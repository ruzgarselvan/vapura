"""Tarifeden arama motorları ve yapay zekâ için statik sayfalar üretir:
  public/hatlar/index.html        popüler hatlar tablosu
  public/hat/<a>-<b>/index.html   hat başına saatler, sıklık, SSS
  public/sss/index.html           sık sorulan sorular
  public/index.html               yalnızca JSON-LD (WebApplication) güncellenir
  public/robots.txt, sitemap.xml, llms.txt
build_data.py'den sonra çalıştır:  python3 scripts/build_seo.py
"""
import json, os, re, statistics, datetime, html, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(ROOT, 'public')
SITE = 'https://vapura.ruzgarselvan.workers.dev/'
REPO = 'https://github.com/ruzgarselvan/vapura'
V = '11'  # css/js sürümü (önbellek)

ROUTES = [
    ('karakoy', 'kadikoy'), ('kadikoy', 'karakoy'), ('eminonu', 'kadikoy'), ('kadikoy', 'eminonu'),
    ('besiktas', 'kadikoy'), ('kadikoy', 'besiktas'), ('kabatas', 'kadikoy'), ('kadikoy', 'kabatas'),
    ('uskudar', 'eminonu'), ('eminonu', 'uskudar'), ('uskudar', 'karakoy'), ('karakoy', 'uskudar'),
    ('kabatas', 'uskudar'), ('uskudar', 'kabatas'), ('uskudar', 'besiktas'), ('besiktas', 'uskudar'),
    ('ortakoy', 'uskudar'), ('uskudar', 'ortakoy'), ('eminonu', 'ortakoy'), ('ortakoy', 'eminonu'),
    ('eminonu', 'bebek'), ('bebek', 'eminonu'),
    ('kabatas', 'buyukada'), ('buyukada', 'kabatas'), ('bostanci', 'buyukada'), ('buyukada', 'bostanci'),
    ('bostanci', 'heybeliada'), ('heybeliada', 'bostanci'),
]
DAYS = [('wd', 'Hafta içi'), ('sat', 'Cumartesi'), ('sun', 'Pazar ve resmi tatil')]

D = json.load(open(os.path.join(PUB, 'data', 'seferler.json'), encoding='utf-8'))
S = D['stops']
TODAY = datetime.date.today()
e = html.escape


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
                    out.setdefault(m, (m2 - m, t['op'], bool(t.get('approx'))))
                    break
            break
    for f in D['freq']:
        if f['from'] == a and f['to'] == b:
            for s0, en, h in f['bands'].get(day, []):
                for m in range(s0, en + 1, h):
                    out.setdefault(m, (f['dur'], f['op'], True))
    return sorted(out.items())


def hm(m):
    m %= 1440
    return f'{m // 60:02d}:{m % 60:02d}'


def stats(d):
    if not d:
        return None
    times = [m for m, _ in d]
    day_t = [m for m in times if 7 * 60 <= m <= 20 * 60]
    gaps = [y - x for x, y in zip(day_t, day_t[1:])]
    return {
        # gece ringleri (05:00 öncesi) "ilk vapur" sayılmaz
        'first': hm(next((m for m in times if m >= 300), times[0])), 'last': hm(times[-1]), 'count': len(times),
        'gap': round(statistics.median(gaps)) if gaps else None,
        'dur': round(statistics.median([x[0] for _, x in d])),
        'ops': sorted({x[1] for _, x in d}),
    }


def gap_text(st):
    return f"gündüz ortalama {st['gap']} dakikada bir" if st['gap'] else 'günde birkaç kez'


# ---------------------------------------------------------------- veri
routes = []
for a, b in ROUTES:
    per = {day: deps(a, b, day) for day, _ in DAYS}
    if not per['wd'] and not per['sat'] and not per['sun']:
        continue
    st = {day: stats(per[day]) for day, _ in DAYS}
    A, B = S[a]['name'], S[b]['name']
    routes.append({'a': a, 'b': b, 'A': A, 'B': B, 'per': per, 'st': st, 'slug': f'{a}-{b}'})
BY = {(r['a'], r['b']): r for r in routes}


def route_faq(r):
    A, B, st = r['A'], r['B'], r['st']
    out = []
    w = st['wd'] or st['sat'] or st['sun']
    if st['wd']:
        out.append((f'{A} – {B} vapuru kaç dakikada bir kalkar?',
                    f"Hafta içi {A} iskelesinden {B} yönüne vapurlar {gap_text(st['wd'])} kalkar. "
                    f"Yolculuk yaklaşık {st['wd']['dur']} dakika sürer."))
        out.append((f'{A} – {B} ilk ve son vapur saat kaçta?',
                    f"Hafta içi ilk vapur {st['wd']['first']}, son vapur {st['wd']['last']}."
                    + (f" Cumartesi ilk {st['sat']['first']}, son {st['sat']['last']}." if st['sat'] else '')
                    + (f" Pazar ilk {st['sun']['first']}, son {st['sun']['last']}." if st['sun'] else ' Pazar günü sefer yok.')))
    else:
        out.append((f'{A} – {B} vapuru hangi günler var?',
                    'Bu hatta hafta içi sefer yok; ' + ', '.join(
                        f"{n.lower()} ilk {st[d]['first']}, son {st[d]['last']}" for d, n in DAYS if st[d]) + '.'))
    out.append((f'{A} – {B} hattında hangi vapurlar çalışır?',
                f"{', '.join(w['ops'])}. Saatler işletmelerin resmi tarifelerinden alındı."))
    return out


GENERAL_FAQ = [
    ('Vapura yürüyerek yetişir miyim?',
     'Vapura ana sayfasında konum izni verirsen en yakın iskeleyi seçer, yürüme süreni hesaplar ve bir sonraki vapura '
     'yetişip yetişemeyeceğini söyler. Yetişemiyorsan yetişebileceğin ilk vapuru ve en geç kaçta yola çıkman gerektiğini gösterir.'),
    ('Vapura hangi işletmelerin seferlerini gösteriyor?',
     'İstanbul Şehir Hatları, Dentur Avrasya, Turyol ve Mavi Marmara. Tarifeler resmi sitelerden alındı.'),
    ('Resmi tatillerde hangi tarife geçerli?',
     'Resmi tatillerde Pazar tarifesi uygulanır. Bayram ve hava muhalefeti düzenlemeleri için yola çıkmadan işletmenin sitesine bakmak gerekir.'),
    ('Hangi iskeleler var?',
     ', '.join(sorted((v['name'] for v in S.values()), key=lambda x: x.replace('İ', 'I').replace('Ü', 'U'))) + '.'),
    ('"~" işaretli saatler ne demek?',
     'Bu saatler tahmindir. Bazı işletmeler yalnızca kalkış saatini ya da sefer aralığını veriyor; varış saati tipik yolculuk süresinden hesaplanır.'),
]


# ---------------------------------------------------------------- şablon
def ld_tag(objs):
    return '<script type="application/ld+json">\n' + json.dumps(objs, ensure_ascii=False, indent=1) + '\n</script>'


def crumbs_ld(items):
    return {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': SITE + p} for i, (n, p) in enumerate(items)]}


def faq_ld(faq):
    return {'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [
        {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': ans}} for q, ans in faq]}


def faq_html(faq):
    return '<div class="faq">\n' + '\n'.join(
        f'  <div class="qa"><h3>{e(q)}</h3><p>{e(ans)}</p></div>' for q, ans in faq) + '\n</div>'


FOOT_NAV = '''<nav class="foot-nav" aria-label="Site">
    <a href="/">Geri sayım</a>
    <a href="/hatlar/">Vapur hatları</a>
    <a href="/sss/">Sık sorulan sorular</a>
    <a href="https://github.com/ruzgarselvan/vapura" rel="noopener">GitHub</a>
    <a href="mailto:rvzgar@proton.me">İletişim</a>
  </nav>'''


def page(path, title, desc, crumbs, body, lds):
    url = SITE + path
    nav = ' <span aria-hidden="true">/</span> '.join(
        f'<a href="/{p}">{e(n)}</a>' if i < len(crumbs) - 1 else f'<span aria-current="page">{e(n)}</span>'
        for i, (n, p) in enumerate(crumbs))
    return f'''<!DOCTYPE html>
<html lang="tr" data-type="software" data-motion>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:site_name" content="Vapura">
<meta property="og:locale" content="tr_TR">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:image" content="{SITE}share.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0a0d14">
<link rel="icon" href="/icon-180.png">
<link rel="apple-touch-icon" href="/icon-180.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Host+Grotesk:wght@400..700&family=JetBrains+Mono:wght@400..500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/motion/motion.css">
<link rel="stylesheet" href="/style.css?v={V}">
{ld_tag([crumbs_ld(crumbs)] + lds)}
</head>
<body class="doc">
<a class="skip" href="#content">İçeriğe geç</a>
<header class="top wrap">
  <a class="logo" href="/" aria-label="Vapura ana sayfa">vapura</a>
  <a class="btn btn--secondary btn--sm" href="/">Geri sayımı aç</a>
</header>
<main class="wrap page" id="content">
  <nav class="crumbs" aria-label="Konum">{nav}</nav>
{body}
</main>
<footer class="wrap foot">
  {FOOT_NAV}
  <p>Tarifeler {TODAY.strftime('%d.%m.%Y')} tarihinde Şehir Hatları, Dentur Avrasya, Turyol ve Mavi Marmara sitelerinden alındı ({e(D['season'])}). Yola çıkmadan iptalleri işletmenin sitesinden kontrol et.</p>
</footer>
<script type="module" src="/assets/motion/motion.js"></script>
</body>
</html>
'''


def write(path, doc):
    full = os.path.join(PUB, path, 'index.html')
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, 'w', encoding='utf-8').write(doc)


def timetable(d):
    by = {}
    for m, (dur, op, approx) in d:
        by.setdefault((m // 60) % 24 if m < 1440 else 24 + (m - 1440) // 60, []).append((m, op, approx))
    rows = []
    for h in sorted(by):
        cells = ' '.join(
            f'<span title="{e(op)} · {"~" if ap else ""}{hm(m + 0)} kalkış">{m % 60:02d}</span>' for m, op, ap in by[h])
        rows.append(f'<tr><th scope="row">{h % 24:02d}</th><td>{cells}</td></tr>')
    return '<table class="tt"><tbody>' + ''.join(rows) + '</tbody></table>'


# ---------------------------------------------------------------- hat sayfaları
for r in routes:
    A, B, st = r['A'], r['B'], r['st']
    w = st['wd'] or st['sat'] or st['sun']
    wd_label = 'Hafta içi' if st['wd'] else next(n for d, n in DAYS if st[d])
    facts = [('İlk vapur', w['first']), ('Son vapur', w['last']),
             ('Sıklık', f"{w['gap']} dk" if w['gap'] else '—'), ('Yolculuk', f"~{w['dur']} dk")]
    lead = (f"{wd_label} {A} iskelesinden {B} yönüne ilk vapur {w['first']}, son vapur {w['last']}; "
            f"vapurlar {gap_text(w)} kalkar ve yolculuk yaklaşık {w['dur']} dakika sürer. "
            f"İşletmeler: {', '.join(w['ops'])}.")
    sections = []
    for d, n in DAYS:
        if not r['per'][d]:
            sections.append(f'<section class="day-block"><h2>{n}</h2><p class="muted">Bu gün sefer yok.</p></section>')
            continue
        s2 = st[d]
        sections.append(
            f'<section class="day-block"><h2>{n}</h2>'
            f'<p class="muted">{s2["count"]} sefer · ilk {s2["first"]} · son {s2["last"]}'
            + (f' · gündüz ~{s2["gap"]} dk\'da bir' if s2['gap'] else '') + '</p>'
            + timetable(r['per'][d]) + '</section>')
    rev = BY.get((r['b'], r['a']))
    others = [x for x in routes if x is not r and (x['a'] in (r['a'], r['b']) or x['b'] in (r['a'], r['b']))][:8]
    faq = route_faq(r)
    body = f'''  <h1>{e(A)} – {e(B)} vapur saatleri</h1>
  <p class="lead">{e(lead)}</p>
  <div class="actions">
    <a class="btn btn--primary" href="/#{r['slug']}">Canlı geri sayımı aç</a>
    {f'<a class="btn btn--secondary" href="/hat/{rev["slug"]}/">Ters yön: {e(rev["A"])} – {e(rev["B"])}</a>' if rev else ''}
  </div>
  <dl class="facts">{''.join(f'<div><dt>{k}</dt><dd>{v}</dd></div>' for k, v in facts)}</dl>
  <div class="days">
  {''.join(sections)}
  </div>
  <section class="block">
    <h2>{e(A)} – {e(B)} hakkında sorular</h2>
    {faq_html(faq)}
  </section>
  <section class="block">
    <h2>Yakın hatlar</h2>
    <ul class="route-links">{''.join(f'<li><a href="/hat/{x["slug"]}/">{e(x["A"])} – {e(x["B"])}</a></li>' for x in others)}</ul>
  </section>'''
    write(f"hat/{r['slug']}", page(
        f"hat/{r['slug']}/", f"{A} – {B} vapur saatleri: ilk {w['first']}, son {w['last']} | Vapura",
        f"{A} {B} vapuru kaçta? {lead} Hafta içi, cumartesi ve pazar saatleri.",
        [('Vapura', ''), ('Vapur hatları', 'hatlar/'), (f'{A} – {B}', f"hat/{r['slug']}/")],
        body, [faq_ld(faq)]))

# ---------------------------------------------------------------- hatlar
rows = '\n'.join(
    f'      <tr><th scope="row"><a href="/hat/{r["slug"]}/">{e(r["A"])} → {e(r["B"])}</a></th>'
    + ''.join(f'<td>{r["st"]["wd"][k] if r["st"]["wd"] else "—"}</td>' for k in ('first', 'last'))
    + f'<td>{str(r["st"]["wd"]["gap"]) + " dk" if r["st"]["wd"] and r["st"]["wd"]["gap"] else "—"}</td></tr>'
    for r in routes)
body = f'''  <h1>İstanbul vapur hatları: ilk vapur, son vapur, sıklık</h1>
  <p class="lead">Kadıköy, Karaköy, Eminönü, Beşiktaş, Kabataş, Üsküdar, Ortaköy, Bebek, Bostancı ve Adalar arasındaki popüler vapur hatları. Hafta içi tarifesi; bir hatta dokun, cumartesi ve pazar saatleri de orada.</p>
  <div class="table-wrap">
    <table class="routes">
      <thead><tr><th scope="col">Hat</th><th scope="col">İlk</th><th scope="col">Son</th><th scope="col">Sıklık</th></tr></thead>
      <tbody>
{rows}
      </tbody>
    </table>
  </div>'''
write('hatlar', page('hatlar/', 'İstanbul vapur hatları: ilk ve son vapur, sefer sıklığı | Vapura',
                     'Kadıköy, Karaköy, Eminönü, Beşiktaş, Üsküdar ve Adalar vapur hatlarının ilk ve son vapur saatleri ve kaç dakikada bir kalktığı.',
                     [('Vapura', ''), ('Vapur hatları', 'hatlar/')], body,
                     [{'@context': 'https://schema.org', '@type': 'ItemList', 'itemListElement': [
                         {'@type': 'ListItem', 'position': i + 1, 'name': f"{r['A']} – {r['B']} vapur saatleri",
                          'url': f"{SITE}hat/{r['slug']}/"} for i, r in enumerate(routes)]}]))

# ---------------------------------------------------------------- sss
main_faq = []
for r in routes[:12]:
    if r['st']['wd']:
        st = r['st']['wd']
        main_faq.append((f"{r['A']} – {r['B']} vapuru kaç dakikada bir kalkar, ilk ve son vapur kaçta?",
                         f"Hafta içi ilk vapur {st['first']}, son vapur {st['last']}; vapurlar {gap_text(st)} kalkar, "
                         f"yolculuk yaklaşık {st['dur']} dakika sürer ({', '.join(st['ops'])})."))
faq = GENERAL_FAQ + main_faq
body = f'''  <h1>Vapur saatleri hakkında sık sorulan sorular</h1>
  <p class="lead">İstanbul'da vapurların kaç dakikada bir kalktığı, ilk ve son vapur saatleri ve Vapura'nın nasıl çalıştığı.</p>
  {faq_html(faq)}
  <p class="more-link"><a class="link" href="/hatlar/">Tüm hatların saatleri</a></p>'''
write('sss', page('sss/', 'Vapur saatleri hakkında sık sorulan sorular | Vapura',
                  'Karaköy Kadıköy vapuru kaç dakikada bir? İlk ve son vapur kaçta? Vapura yürüyerek yetişir miyim? İstanbul vapurları hakkında sorular ve cevaplar.',
                  [('Vapura', ''), ('Sık sorulan sorular', 'sss/')], body, [faq_ld(faq)]))

# ---------------------------------------------------------------- ana sayfa JSON-LD
home_ld = [{
    '@context': 'https://schema.org', '@type': 'WebApplication', 'name': 'Vapura', 'url': SITE,
    'description': 'İstanbul vapur saatleri ve bir sonraki vapura geri sayım. Yürüme süresi, sefer sıklığı, ilk ve son vapur.',
    'applicationCategory': 'TravelApplication', 'operatingSystem': 'Web', 'inLanguage': 'tr',
    'isAccessibleForFree': True, 'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'TRY'},
    'areaServed': {'@type': 'City', 'name': 'İstanbul'}, 'sameAs': [REPO],
}, {'@context': 'https://schema.org', '@type': 'WebSite', 'name': 'Vapura', 'url': SITE, 'inLanguage': 'tr'}]
p = os.path.join(PUB, 'index.html')
doc = open(p, encoding='utf-8').read()
doc = re.sub(r'<!-- ld:start -->.*?<!-- ld:end -->', '<!-- ld:start -->\n' + ld_tag(home_ld) + '\n<!-- ld:end -->', doc, flags=re.S)
open(p, 'w', encoding='utf-8').write(doc)

# ---------------------------------------------------------------- bot dosyaları
pages = [''] + ['hatlar/', 'sss/'] + [f"hat/{r['slug']}/" for r in routes]
open(os.path.join(PUB, 'robots.txt'), 'w').write(
    'User-agent: *\nAllow: /\n\n# Yapay zekâ arama ve asistan botları da hoş geldi\n'
    + ''.join(f'User-agent: {b}\nAllow: /\n\n' for b in
              ['GPTBot', 'OAI-SearchBot', 'ChatGPT-User', 'ClaudeBot', 'Claude-User', 'Claude-SearchBot',
               'PerplexityBot', 'Google-Extended', 'Applebot-Extended'])
    + f'Sitemap: {SITE}sitemap.xml\n')
open(os.path.join(PUB, 'sitemap.xml'), 'w').write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + ''.join(f'  <url><loc>{SITE}{u}</loc><lastmod>{TODAY.isoformat()}</lastmod></url>\n' for u in pages)
    + '</urlset>\n')

lines = [
    '# Vapura', '',
    '> İstanbul vapur saatleri ve bir sonraki vapura geri sayım. Nereden ve nereye gideceğini seçersin; '
    'bir sonraki vapurun kaç dakika sonra kalktığını, yürüyerek yetişip yetişemeyeceğini, '
    'vapurların kaç dakikada bir kalktığını, ilk ve son vapuru gösterir.', '',
    f'Tarifeler {TODAY.isoformat()} tarihinde resmi sitelerden alındı ({D["season"]}): '
    + ', '.join(f'[{s["op"]}]({s["url"]})' for s in D['sources']) + '. Resmi tatillerde Pazar tarifesi uygulanır. '
    'Anlık iptaller için işletmenin sitesine bakılmalıdır.', '',
    '## Sayfalar', '',
    f'- [Canlı geri sayım]({SITE}): adresin sonuna güzergâh eklenir, örneğin {SITE}#karakoy-kadikoy',
    f'- [Vapur hatları]({SITE}hatlar/): popüler hatların ilk ve son vapuru, sıklığı',
    f'- [Sık sorulan sorular]({SITE}sss/)', '',
    '## Hatlar (hafta içi)', '',
]
for r in routes:
    st = r['st']['wd']
    if st:
        lines.append(f"- [{r['A']} → {r['B']}]({SITE}hat/{r['slug']}/): ilk {st['first']}, son {st['last']}, "
                     + (f"gündüz ~{st['gap']} dk'da bir" if st['gap'] else 'günde birkaç sefer')
                     + f", yolculuk ~{st['dur']} dk ({', '.join(st['ops'])})")
lines += ['', '## Veri', '',
          f'- [Tüm seferler (JSON)]({SITE}data/seferler.json): iskeleler (ad, koordinat), seferler (işletme, günler, iskele ve dakika listesi), sıklık bantları.',
          f'- [Kaynak kod]({REPO})', '']
open(os.path.join(PUB, 'llms.txt'), 'w').write('\n'.join(lines))
print(len(routes), 'hat sayfası,', len(pages), 'sayfa sitemap')
