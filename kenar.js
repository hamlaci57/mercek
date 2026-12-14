// MERCEK · Radarım kenar paneli
// Sabitlenen fonlar ve panelin açık/kapalı durumu yalnızca bu tarayıcıda (localStorage) saklanır; sunucuya yazılmaz.
(function () {
  const KEY = 'mercek_kenar';
  const rail = document.getElementById('rail');
  if (!rail) return;
  const els = {
    tab: document.getElementById('railtab'), close: document.getElementById('railclose'),
    items: document.getElementById('railitems'), chips: document.getElementById('railchips'),
    q: document.getElementById('railq'), res: document.getElementById('railres')
  };
  let st = { open: window.innerWidth >= 1280, codes: null, colors: {} };
  const CLR = { yesil: 'Yeşil', mor: 'Mor', turuncu: 'Turuncu' };
  try { const x = JSON.parse(localStorage.getItem(KEY) || 'null'); if (x) st = Object.assign(st, x); } catch (e) { }
  st.colors = st.colors || {};
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) { } };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const tl = (x, d) => Number(x).toLocaleString('tr-TR', { minimumFractionDigits: d, maximumFractionDigits: d });
  const pct = x => x == null ? '—' : (x >= 0 ? '+' : '') + tl(x, 2).replace('-', '−') + '%';

  function setOpen(o) {
    st.open = o; save();
    rail.classList.toggle('open', o);
    document.body.classList.toggle('rail-open', o);
  }
  setOpen(!!st.open);
  els.tab.onclick = () => setOpen(!st.open);
  els.close.onclick = () => setOpen(false);

  function riskDots(r) {
    if (!r) return '<span class="rk none">risk —</span>';
    let h = '<span class="rk" title="Risk değeri ' + r + '/7">';
    for (let i = 1; i <= 7; i++) h += '<i class="r' + i + (i === r ? ' on' : '') + '"></i>';
    return h + '<em>' + r + '/7</em></span>';
  }

  function render(data) {
    const items = data.items || [];
    if (!items.length) {
      els.items.innerHTML = '<div class="railempty">Henüz sabitlenmiş fon yok.<br>Yukarıdan ara ya da aşağıdaki radar fonlarından birine dokun.</div>';
    } else {
      els.items.innerHTML = items.map(f => {
        const dir = f.change == null ? '' : (f.change >= 0 ? 'up' : 'down');
        const cc = st.colors[f.code] ? ' cc-' + st.colors[f.code] : '';
        const dots = '<span class="rclr" title="Kartın rengini seç">' + Object.keys(CLR).map(k =>
          '<button type="button" class="d-' + k + (st.colors[f.code] === k ? ' on' : '') + '" data-clr="' + k + '" data-code="' + esc(f.code) + '" title="' + CLR[k] + '"></button>').join('') + '</span>';
        return '<div class="rcard ' + dir + ' ' + esc(f.symc) + cc + '">' +
          '<button class="rx" title="Panelden kaldır" data-rm="' + esc(f.code) + '">×</button>' +
          '<a href="' + esc(f.url) + '"><div class="rtop"><span class="rsym">' + esc(f.sym) + '</span><b>' + esc(f.code) + '</b>' +
          '<span class="rchg">' + pct(f.change) + '</span></div>' +
          '<div class="rname">' + esc(f.title) + '</div>' +
          '<div class="rprice">' + (f.price ? '₺' + tl(f.price, 6) : 'fiyat yok') + '<span>' + esc(f.date || '') + '</span></div>' +
          '<div class="rmeta">' + riskDots(f.risk) + '<span class="rval" title="Alım / satım valörü">T+' + f.bv + ' / T+' + f.sv + '</span></div>' +
          '</a><div class="rfoot">' + (f.m1 != null ? '<span class="rm1">1 ay: <b class="' + (f.m1 >= 0 ? 'up' : 'down') + '">' + pct(f.m1) + '</b></span>' : '<span></span>') +
          dots + '</div></div>';
      }).join('');
    }
    const cmp = document.getElementById('railcmp');
    if (cmp) { const cs = items.map(f => f.code).slice(0, 3); cmp.style.display = cs.length >= 2 ? '' : 'none';
      cmp.href = '/karsilastir?k=' + encodeURIComponent(cs.join(',')); cmp.textContent = '⇄ ' + cs.join(' · ') + ' karşılaştır'; }
    const pinned = new Set(st.codes || []);
    const radar = (data.radar || []).filter(r => !pinned.has(r.code));
    els.chips.innerHTML = radar.length ? radar.map(r => '<button type="button" data-add="' + esc(r.code) + '" title="' + esc(r.title) + '">+ ' + esc(r.code) + '</button>').join('')
      : '<span class="mini">Takip listendeki fonların hepsi panelde.</span>';
  }

  async function load() {
    try {
      const r = await fetch('/api/kenar?k=' + encodeURIComponent((st.codes || []).join(',')));
      const data = await r.json();
      if (st.codes === null) { // ilk açılış: radarın ilk üç fonu
        st.codes = (data.radar || []).slice(0, 3).map(x => x.code); save();
        if (st.codes.length) return load();
      }
      render(data);
    } catch (e) { els.items.innerHTML = '<div class="railempty">Bilgiler alınamadı.</div>'; }
  }

  function add(code) {
    code = String(code || '').toUpperCase();
    st.codes = st.codes || [];
    if (code && !st.codes.includes(code)) { st.codes.unshift(code); st.codes = st.codes.slice(0, 12); save(); }
    els.q.value = ''; els.res.innerHTML = ''; load();
  }
  rail.addEventListener('click', e => {
    const a = e.target.closest('[data-add]'); if (a) { e.preventDefault(); add(a.dataset.add); return; }
    const cl = e.target.closest('[data-clr]');
    if (cl) { e.preventDefault(); const c = cl.dataset.code;
      if (st.colors[c] === cl.dataset.clr) delete st.colors[c]; else st.colors[c] = cl.dataset.clr;
      save(); load(); return; }
    const rm = e.target.closest('[data-rm]');
    if (rm) { e.preventDefault(); st.codes = (st.codes || []).filter(c => c !== rm.dataset.rm); save(); load(); }
  });

  let tm;
  els.q.addEventListener('input', () => {
    clearTimeout(tm);
    const q = els.q.value.trim();
    if (q.length < 2) { els.res.innerHTML = ''; return; }
    tm = setTimeout(async () => {
      try {
        const r = await fetch('/api/kenar/ara?q=' + encodeURIComponent(q)); const d = await r.json();
        els.res.innerHTML = (d.items || []).length ? d.items.map(x => '<button type="button" data-add="' + esc(x.code) + '"><b>' + esc(x.code) + '</b><span>' + esc(x.title) + '</span></button>').join('')
          : '<div class="mini" style="padding:8px">Sonuç yok.</div>';
      } catch (e) { els.res.innerHTML = ''; }
    }, 300);
  });
  els.q.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); const b = els.res.querySelector('[data-add]'); add(b ? b.dataset.add : els.q.value.trim()); } });

  load();
})();
