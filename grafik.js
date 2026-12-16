// MERCEK · basit çizgi grafik (bağımlılık yok). data: [{date:'YYYY-MM-DD', v:number}]
function cizgiGrafik(svg, data, o) {
  o = o || {};
  if (!svg || data.length < 2) return;
  const W = svg.clientWidth, H = svg.clientHeight, P = {l: 62, r: 12, t: 14, b: 26};
  const vals = data.map(d => d.v).concat(o.ref != null ? [o.ref] : []);
  const mn = Math.min(...vals), mx = Math.max(...vals), pad = (mx - mn) * .08 || mx * .01 || 1;
  const x = i => P.l + i * (W - P.l - P.r) / (data.length - 1);
  const y = v => P.t + (1 - (v - (mn - pad)) / ((mx + pad) - (mn - pad))) * (H - P.t - P.b);
  const last = data[data.length - 1].v, base = o.ref != null ? o.ref : data[0].v;
  const col = last >= base ? '#11845b' : '#c0392b';
  const fmt = o.fmt || (v => v.toLocaleString('tr-TR', {maximumFractionDigits: 0}));
  let g = '';
  for (let i = 0; i <= 4; i++) { const v = (mn - pad) + i * ((mx + pad) - (mn - pad)) / 4;
    g += `<line x1="${P.l}" x2="${W - P.r}" y1="${y(v)}" y2="${y(v)}" class="gl"/><text x="${P.l - 6}" y="${y(v) + 4}" font-size="11" text-anchor="end" class="gt">${fmt(v)}</text>`; }
  if (o.ref != null) g += `<line x1="${P.l}" x2="${W - P.r}" y1="${y(o.ref)}" y2="${y(o.ref)}" stroke="#9aa5b1" stroke-dasharray="4 4"/>` +
    `<text x="${W - P.r}" y="${y(o.ref) - 5}" font-size="11" text-anchor="end" class="gt">${o.refLabel || ''}</text>`;
  if (o.bands) o.bands.forEach(b => {
    const x0 = x(b.i0), x1 = x(b.i1), w = Math.max(2, x1 - x0);
    g += `<rect class="eb ${b.yon}" x="${x0}" y="${P.t}" width="${w}" height="${H - P.t - P.b}"/>`;
    if (w > 16) g += `<g class="ebl" data-no="${b.no}" style="cursor:pointer"><circle cx="${x0 + w / 2}" cy="${P.t + 12}" r="10" class="ebc ${b.yon}"/>` +
      `<text x="${x0 + w / 2}" y="${P.t + 16}" font-size="11" font-weight="700" text-anchor="middle" fill="#fff">${b.no}</text></g>`;
  });
  const idx = data.length > 2 ? [0, Math.floor(data.length / 2), data.length - 1] : [0, data.length - 1];
  idx.forEach(i => { g += `<text x="${x(i)}" y="${H - 6}" font-size="11" text-anchor="middle" class="gt">${data[i].date.slice(5).split('-').reverse().join('.')}</text>`; });
  const path = data.map((d, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ',' + y(d.v).toFixed(1)).join('');
  g += `<path d="${path}L${x(data.length - 1)},${H - P.b}L${x(0)},${H - P.b}Z" fill="${col}" opacity=".08"/><path d="${path}" fill="none" stroke="${col}" stroke-width="2.2"/>`;
  g += `<line class="hl" y1="${P.t}" y2="${H - P.b}" stroke="#9aa5b1" stroke-dasharray="3 3" visibility="hidden"/><circle class="hc" r="4" fill="${col}" visibility="hidden"/><text class="ht" font-size="12" font-weight="700"></text>`;
  svg.innerHTML = g;
  svg.onmousemove = e => { const r = svg.getBoundingClientRect();
    let i = Math.round((e.clientX - r.left - P.l) / ((W - P.l - P.r) / (data.length - 1))); i = Math.max(0, Math.min(data.length - 1, i));
    const hl = svg.querySelector('.hl'), hc = svg.querySelector('.hc'), ht = svg.querySelector('.ht');
    hl.setAttribute('x1', x(i)); hl.setAttribute('x2', x(i)); hl.setAttribute('visibility', 'visible');
    hc.setAttribute('cx', x(i)); hc.setAttribute('cy', y(data[i].v)); hc.setAttribute('visibility', 'visible');
    ht.textContent = data[i].date.split('-').reverse().join('.') + '  ' + (o.tip ? o.tip(data[i].v) : fmt(data[i].v));
    ht.setAttribute('x', Math.min(x(i) + 8, W - 170)); ht.setAttribute('y', P.t + (o.bands ? 36 : 12)); };
  if (o.bands) svg.onclick = e => { const r = svg.getBoundingClientRect();
    let i = Math.round((e.clientX - r.left - P.l) / ((W - P.l - P.r) / (data.length - 1)));
    const b = o.bands.find(b => i >= b.i0 && i <= b.i1); if (!b) return;
    const el = document.getElementById('evre-' + b.no); if (!el) return;
    el.open = true; el.scrollIntoView({behavior: 'smooth', block: 'start'}); };
}

// Portföy evreleri grafiği (_evreler.html): veri sayfadaki #evredata içinde
(function evreCiz(){
  const d = document.getElementById('evredata'), svg = document.getElementById('evrechart');
  if (!d || !svg) return;
  const E = JSON.parse(d.textContent);
  const bands = E.bands.map((i0, k) => ({i0, i1: E.ends[k], yon: E.yon[k], no: k + 1}));
  const tl = v => '₺' + v.toLocaleString('tr-TR', {minimumFractionDigits: 2, maximumFractionDigits: 2});
  if (E.tur === 'deger') cizgiGrafik(svg, E.seri, {ref: 100000, refLabel: 'başlangıç', bands, tip: tl});
  else cizgiGrafik(svg, E.seri, {ref: 0, refLabel: 'kâr / zarar sıfır', bands,
    tip: v => (v >= 0 ? '+' : '−') + tl(Math.abs(v)), fmt: v => (v >= 0 ? '' : '−') + Math.abs(v).toLocaleString('tr-TR', {maximumFractionDigits: 0})});
})();
