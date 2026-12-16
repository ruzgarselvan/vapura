import re, html, json, sys, os, glob

def txt(s):
    s = re.sub(r'<br\s*/?>', ' ', s)
    s = re.sub(r'<[^>]+>', ' ', s)
    return re.sub(r'\s+', ' ', html.unescape(s)).strip()

out = []
for f in sorted(glob.glob(sys.argv[1] + '/*.html')):
    s = open(f, encoding='utf-8').read()
    title = txt(re.search(r'<title>(.*?)</title>', s, re.S).group(1))
    s = re.sub(r'<!--.*?-->', '', s, flags=re.S)
    tables = re.findall(r'<table.*?</table>', s, re.S)
    line = {'slug': os.path.basename(f)[:-5], 'title': title, 'tables': []}
    for t in tables:
        rows = re.findall(r'<tr[^>]*>.*?</tr>', t, re.S)
        cur = None
        for r in rows:
            cls = re.search(r'<tr([^>]*)>', r).group(1)
            cells = [txt(c) for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', r, re.S)]
            if re.search(r'class="table-head[ "]', r) and 'table-head-text' not in cls:
                paras = [txt(p) for p in re.findall(r'<p[^>]*>(.*?)</p>', r, re.S)] or cells
                cur = {'head': [p for p in paras if p], 'stops': [], 'kinds': [], 'rows': []}
                line['tables'].append(cur)
            elif 'table-head-text' in cls:
                if cur is None or cur['stops']:
                    cur = {'head': [], 'stops': [], 'kinds': [], 'rows': []}
                    line['tables'].append(cur)
                cur['stops'] = cells
            elif 'voyage-off' in cls:
                cur['kinds'] = cells
            elif 'hours-tr' in cls or re.search(r'\d\d[:.]\d\d', ' '.join(cells)):
                if cur is None:
                    cur = {'head': [], 'stops': [], 'kinds': [], 'rows': []}
                    line['tables'].append(cur)
                cur['rows'].append(cells)
            else:
                if cur is not None and any(cells):
                    cur.setdefault('extra', []).append(cells)
    out.append(line)
json.dump(out, open(sys.argv[2], 'w'), ensure_ascii=False, indent=1)
for l in out:
    print(l['slug'], '|', len(l['tables']), 'tables')
    for t in l['tables']:
        print('   ', t['head'][:1], t['stops'], len(t['rows']), 'rows', 'extra' if t.get('extra') else '')
