// Fonlarım formu: seçilen bilgiye göre alanları göster/gizle
function modSec(form){
  const m = form.querySelector('input[name=mod]:checked').value;
  const show = {maliyet_kz:['maliyet','kz'], adet_kz:['adet','kz'], adet_maliyet:['adet','maliyet']}[m];
  ['adet','maliyet','kz'].forEach(k=>{
    const box = form.querySelector('.f-'+k); if(!box) return;
    const on = show.includes(k); box.style.display = on ? '' : 'none';
    box.querySelector('input').required = on;
  });
  const hint = form.querySelector('.f-hint');
  if(hint) hint.textContent = {
    maliyet_kz:'Adet = (maliyet + kâr/zarar) ÷ güncel fiyat olarak hesaplanır.',
    adet_kz:'Maliyet = adet × güncel fiyat − kâr/zarar olarak hesaplanır.',
    adet_maliyet:'Kâr/zarar = adet × güncel fiyat − maliyet olarak hesaplanır.'}[m];
}
document.addEventListener('DOMContentLoaded',()=>document.querySelectorAll('form.holding').forEach(modSec));

// Fon kodu yazılınca güncel fiyatı TEFAS'tan getir
async function fiyatGetir(form, code){
  const box = form.querySelector('.f-price-text'); if(!box) return;
  code = (code||'').trim().toUpperCase();
  if(code.length < 3){ return; }
  box.textContent = 'TEFAS\'tan alınıyor…';
  try{
    const r = await fetch('/api/fiyat/' + encodeURIComponent(code)); const x = await r.json();
    if(x.ok && x.tasfiye){ box.textContent = '₺0 (TEFAS, ' + x.date + ') · ' + x.msg; box.style.color='#9a6a00';
           const m = form.querySelector('input[name=mod][value=maliyet_kz]'); if(m){ m.checked = true; modSec(form); } }
    else if(x.ok){ box.textContent = '₺' + x.text + ' (TEFAS, ' + x.date + ')' + (x.title ? ' · ' + x.title : ''); box.style.color=''; }
    else { box.textContent = x.msg; box.style.color = '#a33c45';
           const f = form.querySelector('.f-fiyat'); if(f) f.style.display=''; }
  }catch(e){ box.textContent = 'Fiyat alınamadı; gerekirse kendin yaz.'; box.style.color='#a33c45'; }
}
document.addEventListener('DOMContentLoaded',()=>{
  document.querySelectorAll('form.holding').forEach(form=>{
    const kod = form.querySelector('input[name=kod]');
    if(kod){ let tm; kod.addEventListener('input', ()=>{ clearTimeout(tm); tm = setTimeout(()=>fiyatGetir(form, kod.value), 600); }); }
    else if(form.dataset.kod){ fiyatGetir(form, form.dataset.kod); }
  });
});
