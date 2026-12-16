(() => {
  'use strict';

  const TZ = 'Europe/Istanbul';
  const WALK_M_PER_MIN = 78;   // ~4.7 km/sa
  const DETOUR = 1.3;          // kuş uçuşu → sokak mesafesi
  const DEFAULT = ['karakoy', 'kadikoy'];

  const $ = (id) => document.getElementById(id);
  const el = { from: $('from'), to: $('to'), swap: $('swap'), locate: $('locate'), locateLabel: $('locateLabel'),
    kicker: $('kicker'), count: $('count'), meta: $('meta'), walk: $('walk'), facts: $('facts'),
    list: $('list'), more: $('more'), ops: $('ops'), source: $('source'), bar: $('bar'), barWrap: $('barWrap') };
  let entered = false;

  let DATA, STOPS, ENTRIES_BY_ORIGIN;
  const state = { from: null, to: null, pos: null, offOps: new Set(), showAll: false };

  // ------------------------------------------------------------ zaman
  const fmtParts = new Intl.DateTimeFormat('en-CA', { timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' });

  function now() {
    const p = Object.fromEntries(fmtParts.formatToParts(new Date()).map((x) => [x.type, x.value]));
    const date = `${p.year}-${p.month}-${p.day}`;
    return { date, sec: (+p.hour) * 3600 + (+p.minute) * 60 + (+p.second) };
  }
  function addDays(date, n) {
    const [y, m, d] = date.split('-').map(Number);
    const t = new Date(Date.UTC(y, m - 1, d + n));
    return t.toISOString().slice(0, 10);
  }
  function cats(date) {
    const [y, m, d] = date.split('-').map(Number);
    const wd = new Date(Date.UTC(y, m - 1, d)).getUTCDay();
    if (DATA.holidays.includes(date) || wd === 0) return ['sun'];
    if (wd === 6) return ['sat'];
    return wd === 5 ? ['wd', 'fri'] : ['wd'];
  }
  const hhmm = (min) => {
    const m = ((Math.round(min) % 1440) + 1440) % 1440;
    return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
  };

  // ------------------------------------------------------------ veri
  function index() {
    STOPS = DATA.stops;
    ENTRIES_BY_ORIGIN = {};
    const push = (a, e) => (ENTRIES_BY_ORIGIN[a] ||= []).push(e);
    for (const t of DATA.trips) {
      const S = t.stops;
      for (let i = 0; i < S.length - 1; i++) {
        const [a, dep] = S[i];
        const seen = new Set();
        for (let j = i + 1; j < S.length; j++) {
          const [b, arr] = S[j];
          if (b === a || seen.has(b) || arr <= dep) continue;
          seen.add(b);
          push(a, { to: b, dep, arr, op: t.op, line: t.line, days: t.days, note: t.note, approx: !!t.approx });
        }
      }
    }
    for (const f of DATA.freq) {
      for (const [day, bands] of Object.entries(f.bands)) {
        for (const [s, e, h] of bands) {
          for (let m = s; m <= e; m += h) {
            push(f.from, { to: f.to, dep: m, arr: m + f.dur, op: f.op, line: f.line, days: [day],
              note: f.note, approx: true, every: h });
          }
        }
      }
    }
  }

  function reachable(a) {
    return [...new Set((ENTRIES_BY_ORIGIN[a] || []).map((e) => e.to))];
  }

  // seçili güzergâh için, belirli servis günlerindeki kalkışlar (dakika, bugünün 00:00'ına göre)
  function departures(a, b, baseDate, fromOffset, toOffset) {
    const list = (ENTRIES_BY_ORIGIN[a] || []).filter((e) => e.to === b && !state.offOps.has(e.op));
    const out = [];
    const key = new Set();
    for (let k = fromOffset; k <= toOffset; k++) {
      const date = addDays(baseDate, k);
      const c = cats(date);
      for (const e of list) {
        if (!e.days.some((d) => c.includes(d))) continue;
        const abs = k * 1440 + e.dep;
        const id = `${abs}|${e.op}|${e.arr - e.dep}`;
        if (key.has(id)) continue;
        key.add(id);
        out.push({ ...e, abs, absArr: k * 1440 + e.arr, serviceDay: k });
      }
    }
    // aynı dakikada aynı işletmenin iki kaydı (farklı varış) varsa en hızlısını tut
    out.sort((x, y) => x.abs - y.abs || (x.arr - x.dep) - (y.arr - y.dep));
    return out.filter((e, i) => !(i && out[i - 1].abs === e.abs && out[i - 1].op === e.op));
  }

  // ------------------------------------------------------------ konum
  function distM(lat1, lon1, lat2, lon2) {
    const R = 6371000, r = Math.PI / 180;
    const dLat = (lat2 - lat1) * r, dLon = (lon2 - lon1) * r;
    const h = Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * r) * Math.cos(lat2 * r) * Math.sin(dLon / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(h));
  }
  function walkTo(stopId) {
    if (!state.pos) return null;
    const s = STOPS[stopId];
    const m = distM(state.pos.lat, state.pos.lon, s.lat, s.lon) * DETOUR;
    return { m, min: Math.max(1, Math.ceil(m / WALK_M_PER_MIN)) };
  }
  function nearestStop() {
    let best = null;
    for (const id of Object.keys(ENTRIES_BY_ORIGIN)) {
      const s = STOPS[id];
      const d = distM(state.pos.lat, state.pos.lon, s.lat, s.lon);
      if (!best || d < best.d) best = { id, d };
    }
    return best.id;
  }
  const fmtMin = (m) => (m < 60 ? `${m} dk` : `${Math.floor(m / 60)} sa ${m % 60} dk`);
  const fmtDist = (m) => (m < 1000 ? `${Math.round(m / 10) * 10} m` : `${(m / 1000).toFixed(1).replace('.', ',')} km`);

  function locate(silent) {
    if (!navigator.geolocation) { if (!silent) el.locateLabel.textContent = 'Konum desteklenmiyor'; return; }
    el.locate.classList.add('busy');
    el.locateLabel.textContent = 'Konum alınıyor…';
    let first = true;
    navigator.geolocation.watchPosition((p) => {
      el.locate.classList.remove('busy');
      el.locate.classList.add('on');
      el.locateLabel.textContent = 'Konum açık';
      state.pos = { lat: p.coords.latitude, lon: p.coords.longitude };
      if (first) {
        first = false;
        const near = nearestStop();
        if (near !== state.from) setRoute(near, state.to);
      }
      render(true);
    }, () => {
      el.locate.classList.remove('busy');
      el.locateLabel.textContent = silent ? 'Konumumu kullan' : 'Konum izni yok';
    }, { enableHighAccuracy: true, maximumAge: 30000, timeout: 15000 });
  }

  // ------------------------------------------------------------ güzergâh
  const byName = (a, b) => STOPS[a].name.localeCompare(STOPS[b].name, 'tr');

  // ------------------------------------------------------------ iskele kutusu (yaz ya da seç)
  const FOLD = { 'ç': 'c', 'ğ': 'g', 'ı': 'i', 'ö': 'o', 'ş': 's', 'ü': 'u', 'â': 'a', 'î': 'i', 'û': 'u' };
  const fold = (t) => t.toLocaleLowerCase('tr').replace(/[çğıöşüâîû]/g, (ch) => FOLD[ch]);
  const SIDE = { avrupa: 'Avrupa', anadolu: 'Anadolu', adalar: 'Adalar' };

  function combo(input, getOptions, onPick) {
    const list = document.getElementById(input.getAttribute('aria-controls'));
    let items = [];
    let active = -1;
    const nameOf = (id) => STOPS[id].name;

    function matches(q) {
      const all = getOptions();
      const f = fold(q.trim());
      if (!f) return { res: all, f };
      const starts = all.filter((id) => fold(nameOf(id)).split(/\s+/).some((w) => w.startsWith(f)));
      const inside = all.filter((id) => !starts.includes(id) && fold(nameOf(id)).includes(f));
      return { res: [...starts, ...inside], f };
    }
    function label(id, f) {
      const n = nameOf(id);
      const i = f ? fold(n).indexOf(f) : -1;
      const txt = i < 0 ? esc(n) : `${esc(n.slice(0, i))}<mark>${esc(n.slice(i, i + f.length))}</mark>${esc(n.slice(i + f.length))}`;
      return `<span>${txt}</span><small>${SIDE[STOPS[id].side] || ''}</small>`;
    }
    function paint() {
      list.querySelectorAll('li[data-id]').forEach((li, i) => li.setAttribute('aria-selected', String(i === active)));
      const cur = items[active];
      if (cur) {
        input.setAttribute('aria-activedescendant', `${input.id}-o-${cur}`);
        document.getElementById(`${input.id}-o-${cur}`)?.scrollIntoView({ block: 'nearest' });
      } else input.removeAttribute('aria-activedescendant');
    }
    function show(q) {
      const { res, f } = matches(q);
      items = res;
      active = f ? (res.length ? 0 : -1) : res.indexOf(input.dataset.value);
      list.innerHTML = res.length
        ? res.map((id) => `<li role="option" id="${input.id}-o-${id}" data-id="${id}"${id === input.dataset.value ? ' class="current"' : ''}>${label(id, f)}</li>`).join('')
        : '<li class="none" role="option" aria-disabled="true">Bu adda iskele yok</li>';
      list.hidden = false;
      input.setAttribute('aria-expanded', 'true');
      paint();
    }
    function close() {
      list.hidden = true;
      input.setAttribute('aria-expanded', 'false');
      input.removeAttribute('aria-activedescendant');
    }
    function restore() { input.value = input.dataset.value ? nameOf(input.dataset.value) : ''; }
    function pick(id) {
      close();
      if (!id) { restore(); return; }
      input.value = nameOf(id);
      if (id !== input.dataset.value) onPick(id);
      input.blur();
    }

    input.addEventListener('focus', () => { input.select(); show(''); });
    input.addEventListener('input', () => show(input.value));
    input.addEventListener('keydown', (ev) => {
      if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
        ev.preventDefault();
        if (list.hidden) { show(''); return; }
        if (!items.length) return;
        active = ev.key === 'ArrowDown' ? (active + 1) % items.length : (active - 1 + items.length) % items.length;
        paint();
      } else if (ev.key === 'Enter') {
        ev.preventDefault();
        pick(items[active] ?? items[0]);
      } else if (ev.key === 'Escape') {
        if (!list.hidden) { ev.preventDefault(); close(); restore(); input.select(); }
      } else if (ev.key === 'Tab' && !list.hidden && input.value !== nameOf(input.dataset.value || '') && items.length) {
        pick(items[active] ?? items[0]);
      }
    });
    list.addEventListener('pointerdown', (ev) => ev.preventDefault());  // odak kutuda kalsın
    list.addEventListener('click', (ev) => {
      const li = ev.target.closest('li[data-id]');
      if (li) pick(li.dataset.id);
    });
    input.addEventListener('blur', () => {
      if (list.hidden) return;
      const typed = input.value.trim();
      if (typed && typed !== nameOf(input.dataset.value || '') && items.length === 1) pick(items[0]);
      else { close(); restore(); }
    });
    return {
      set(id) { input.dataset.value = id; if (document.activeElement !== input) input.value = nameOf(id); },
    };
  }

  let fromBox, toBox;
  function fillSelects() {
    if (!fromBox) {
      fromBox = combo(el.from, () => Object.keys(ENTRIES_BY_ORIGIN).sort(byName), (id) => setRoute(id, state.to));
      toBox = combo(el.to, () => reachable(state.from).sort(byName), (id) => setRoute(state.from, id));
    }
    fromBox.set(state.from);
    toBox.set(state.to);
  }

  function setRoute(a, b) {
    if (!ENTRIES_BY_ORIGIN[a]) a = DEFAULT[0];
    const dests = reachable(a);
    if (!dests.includes(b)) b = dests.includes(state.from) ? state.from : dests.sort(byName)[0];
    state.from = a; state.to = b; state.showAll = false;
    fillSelects();
    const hash = `#${a}-${b}`;
    if (location.hash !== hash) history.replaceState(null, '', hash);
    try { localStorage.setItem('vapura.route', `${a}-${b}`); } catch (_) {}
    render(true);
  }

  // ------------------------------------------------------------ çizim
  function countdownHTML(sec) {
    const s = Math.max(0, Math.floor(sec));
    const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), ss = s % 60;
    if (h > 0) return `${h}<small>sa</small>${m}<small>dk</small>`;
    if (m > 0) return `${m}<small>dk</small>${String(ss).padStart(2, '0')}<small>sn</small>`;
    return `${ss}<small>sn</small>`;
  }
  const dayWord = (k) => (k <= 0 ? '' : k === 1 ? 'yarın ' : 'öbür gün ');
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  function opLabel(e) {
    let s = esc(e.op);
    if (e.every) s += ` <span class="tag">~${e.every} dk'da bir</span>`;
    if (e.note) s += ` <span class="tag">${esc(e.note)}</span>`;
    return s;
  }

  let cache = null;

  function compute() {
    const n = now();
    const all = departures(state.from, state.to, n.date, -1, 2);
    const nowMin = n.sec / 60;
    const upcoming = all.filter((e) => e.abs * 60 > n.sec);
    // bugünün servis günü (gece 03:00'a kadar dünün gece seferleri de "bugün" sayılır)
    const today = all.filter((e) => e.serviceDay === 0);
    const tomorrow = all.filter((e) => e.serviceDay === 1);
    return { n, nowMin, all, upcoming, today, tomorrow };
  }

  function render(full) {
    if (!DATA) return;
    if (full || !cache || cache.n.date !== now().date) cache = compute();
    const c = cache;
    const n = now();
    // listede kalkmış olanları ayıkla
    c.upcoming = c.upcoming.filter((e) => e.abs * 60 > n.sec);
    const next = c.upcoming[0];
    const walk = walkTo(state.from);

    // geri sayım
    if (!next) {
      el.kicker.textContent = 'Bu güzergâhta yakında sefer yok';
      el.count.className = 'count done';
      el.count.textContent = 'Sefer yok';
      el.meta.textContent = 'Önümüzdeki iki günde tarifede bu yöne vapur görünmüyor.';
      el.barWrap.hidden = true;
    } else {
      const left = next.abs * 60 - n.sec;
      const catchable = !walk || left >= walk.min * 60;
      el.kicker.textContent = c.today.length && !c.today.some((e) => e.abs * 60 > n.sec) && next.serviceDay > 0
        ? 'Bugünlük bitti · yarının ilk vapuru'
        : walk && !catchable ? 'Bir sonraki vapur · buna yetişemezsin'
          : !c.all.some((e) => e.serviceDay === next.serviceDay && e.abs < next.abs) && next.abs - c.nowMin > 60
            ? 'Gece seferi yok · günün ilk vapuru' : 'Bir sonraki vapur';
      el.count.className = 'count';
      el.count.innerHTML = countdownHTML(left);
      // kalkışa kalan süre çubuğu: bir önceki kalkıştan bu kalkışa (en çok 60 dk'lık pencere)
      const prev = c.all.filter((e) => e.abs < next.abs).pop();
      const span = prev && next.abs - prev.abs <= 60 ? (next.abs - prev.abs) * 60 : 3600;
      el.bar.style.transform = `scaleX(${Math.min(1, Math.max(0, 1 - left / span)).toFixed(4)})`;
      el.barWrap.hidden = false;
      const dur = Math.round(next.arr - next.dep);
      el.meta.innerHTML = `Kalkış <b>${dayWord(Math.floor(next.abs / 1440))}${hhmm(next.abs)}</b> · varış ${next.approx ? '~' : ''}<b>${hhmm(next.absArr)}</b> `
        + `<span class="op">· ${dur} dk yol · ${opLabel(next)}</span>`;
    }

    // yürüme
    if (walk && next) {
      const catchFirst = c.upcoming.find((e) => e.abs * 60 - n.sec >= walk.min * 60);
      const late = catchFirst !== next;
      el.walk.hidden = false;
      el.walk.className = `walk${late ? ' late' : ''}`;
      const from = STOPS[state.from].name;
      let html = `<p>${esc(from)} iskelesi yürüyerek <b>${walk.min} dk</b> <span>(${fmtDist(walk.m)})</span>`;
      if (!catchFirst) {
        html += '</p><p>Önümüzdeki seferlerin hiçbirine yürüyerek yetişemiyorsun.</p>';
      } else if (!late) {
        const slack = Math.floor((catchFirst.abs * 60 - n.sec) / 60) - walk.min;
        html += ` · <b>yetişirsin</b></p><p>${slack <= 1 ? 'Hemen çık.' : `En geç çıkış: ${hhmm(catchFirst.abs - walk.min)} · ${fmtMin(slack)} payın var.`}</p>`;
      } else {
        const inMin = Math.ceil((catchFirst.abs * 60 - n.sec) / 60);
        html += ` · <b>buna yetişemezsin</b></p><p>Yetişebileceğin ilk vapur ${dayWord(Math.floor(catchFirst.abs / 1440))}${hhmm(catchFirst.abs)} (${inMin} dk sonra). En geç çıkış: ${hhmm(catchFirst.abs - walk.min)}.</p>`;
      }
      el.walk.innerHTML = html;
    } else {
      el.walk.hidden = true;
    }

    if (full) renderStatic(c, walk);
    if (!entered) {
      entered = true;
      for (const x of [el.count, el.meta, el.barWrap, el.facts]) x.classList.add('enter');
    }
    else tickList(n);
  }

  function median(xs) {
    if (!xs.length) return null;
    const s = [...xs].sort((a, b) => a - b);
    return s[Math.floor(s.length / 2)];
  }

  function renderStatic(c, walk) {
    const n = c.n;
    // sıklık: önümüzdeki 3 saat, yoksa bugünün tamamı
    const gapsOf = (arr) => arr.slice(1).map((e, i) => e.abs - arr[i].abs).filter((g) => g > 0);
    const soon = c.upcoming.filter((e) => e.abs - c.nowMin <= 180);
    let gap = median(gapsOf(soon.length >= 3 ? soon : c.today));
    const freqOnly = c.upcoming[0] && c.upcoming[0].every;
    if (freqOnly) gap = c.upcoming[0].every;
    const todayLeft = c.today.filter((e) => e.abs * 60 > n.sec);
    const firstToday = c.today.find((e) => e.dep >= 300) || c.today[0];  // gece ringleri ilk vapur sayılmaz
    const lastToday = c.today[c.today.length - 1];
    const firstTomorrow = c.tomorrow.find((e) => e.dep >= 300) || c.tomorrow[0];
    const facts = [];
    facts.push(['Kaç dk’da bir', gap ? `${Math.round(gap)} dk` : '—']);
    if (todayLeft.length) {
      facts.push(['İlk vapur', firstToday ? hhmm(firstToday.abs) : '—']);
      facts.push(['Son vapur', lastToday ? hhmm(lastToday.abs) : '—']);
    } else {
      facts.push(['Bugün', 'bitti']);
      facts.push(['Yarın ilk', firstTomorrow ? hhmm(firstTomorrow.abs) : '—']);
    }
    el.facts.innerHTML = facts.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('');

    // liste
    const items = state.showAll ? c.upcoming.filter((e) => e.serviceDay <= 1) : c.upcoming.slice(0, 8);
    let html = '';
    let lastDay = Math.floor(c.nowMin / 1440);
    if (!items.length) html = '<li class="empty">Sefer bulunamadı.</li>';
    items.forEach((e, i) => {
      const d = Math.floor(e.abs / 1440);
      if (d !== lastDay) { html += `<li class="day">${d === 1 ? 'Yarın' : 'Sonraki gün'}</li>`; lastDay = d; }
      const miss = walk && e.abs * 60 - n.sec < walk.min * 60;
      const dur = Math.round(e.arr - e.dep);
      html += `<li data-abs="${e.abs}" class="${i === 0 ? 'first' : ''}${miss ? ' miss' : ''}">`
        + `<span class="t">${hhmm(e.abs)}</span>`
        + `<span class="d">${e.approx ? '~' : ''}${hhmm(e.absArr)} varış · ${dur} dk<em>${opLabel(e)}</em></span>`
        + `<span class="in"></span></li>`;
    });
    el.list.innerHTML = html;
    el.more.hidden = c.upcoming.filter((e) => e.serviceDay <= 1).length <= 8;
    el.more.textContent = state.showAll ? 'Daha az göster' : 'Bugünün tamamını göster';
    el.more.setAttribute('aria-expanded', String(state.showAll));
    tickList(n);

    // işletmeler
    const ops = [...new Set((ENTRIES_BY_ORIGIN[state.from] || []).filter((e) => e.to === state.to).map((e) => e.op))];
    el.ops.innerHTML = ops.length > 1
      ? ops.map((o) => `<button class="btn btn--secondary chip" type="button" data-op="${esc(o)}" aria-pressed="${!state.offOps.has(o)}">${esc(o)}</button>`).join('')
      : ops.map((o) => `<span class="chip" aria-pressed="true">${esc(o)}</span>`).join('');
  }

  function tickList(n) {
    for (const li of el.list.querySelectorAll('li[data-abs]')) {
      const left = Math.ceil((+li.dataset.abs * 60 - n.sec) / 60);
      li.querySelector('.in').textContent = left <= 0 ? 'kalktı' : fmtMin(left);
    }
  }

  // ------------------------------------------------------------ olaylar
  el.swap.addEventListener('click', () => setRoute(state.to, state.from));
  el.locate.addEventListener('click', () => locate(false));
  el.more.addEventListener('click', () => {
    state.showAll = !state.showAll;
    render(true);
    if (!state.showAll) el.list.scrollIntoView({ block: 'nearest' });
  });
  el.ops.addEventListener('click', (ev) => {
    const b = ev.target.closest('button[data-op]');
    if (!b) return;
    const o = b.dataset.op;
    const all = [...el.ops.querySelectorAll('button[data-op]')].map((x) => x.dataset.op);
    if (state.offOps.has(o)) state.offOps.delete(o);
    else if (all.filter((x) => !state.offOps.has(x)).length > 1) state.offOps.add(o);
    render(true);
  });
  window.addEventListener('hashchange', () => {
    const [a, b] = location.hash.slice(1).split('-');
    if (a && b && (a !== state.from || b !== state.to)) setRoute(a, b);
  });
  document.addEventListener('visibilitychange', () => { if (!document.hidden) render(true); });

  // ------------------------------------------------------------ başlat
  fetch('data/seferler.json')
    .then((r) => r.json())
    .then((d) => {
      DATA = d;
      index();
      let route = location.hash.slice(1).split('-');
      if (route.length !== 2) {
        try { route = (localStorage.getItem('vapura.route') || '').split('-'); } catch (_) { route = []; }
      }
      if (route.length !== 2 || !STOPS[route[0]]) route = DEFAULT;
      state.from = route[0]; state.to = route[1];
      setRoute(route[0], route[1]);
      el.source.innerHTML = `Tarifeler ${d.generated.split('-').reverse().join('.')} tarihinde `
        + d.sources.map((s) => `<a href="${s.url}" target="_blank" rel="noopener">${esc(s.op)}</a>`).join(', ')
        + ` sitelerinden alındı (${esc(d.season)}). "~" işaretli saatler tahminidir.`;
      let lastMin = -1;
      setInterval(() => {
        const m = Math.floor(now().sec / 60);
        render(m !== lastMin && lastMin !== -1 ? true : false);
        lastMin = m;
      }, 1000);
      if (navigator.permissions) {
        navigator.permissions.query({ name: 'geolocation' }).then((p) => { if (p.state === 'granted') locate(true); }).catch(() => {});
      }
    })
    .catch(() => { el.count.className = 'count done'; el.count.textContent = 'Tarife yüklenemedi'; });
})();
