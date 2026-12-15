const API = location.origin;
let layer = null, onlySuitable = false, META = null;

const map = L.map('map', {zoomControl: false}).setView([42.8746, 74.5698], 14);
L.control.zoom({position: 'bottomright'}).addTo(map);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
  maxZoom: 19, attribution: '&copy; OpenStreetMap'
}).addTo(map);

const color = s => s >= 80 ? '#1d6b4f' : s >= 60 ? '#5ea47f' : s >= 40 ? '#b9c9bd' : '#d8d8d2';
const fmt = n => n == null ? '—' : Math.round(n).toLocaleString('ru-RU');

async function boot() {
  META = await (await fetch(API + '/api/meta')).json();
  const w = [];
  if (Number(META.n_synthetic) > 0)
    w.push(`Данные синтетические (${META.n_synthetic} зданий). Заменить на выгрузку OSM.`);
  if ((META.unverified_inputs || []).length)
    w.push(`${META.unverified_inputs.length} входных чисел не подтверждены — суммы предварительные.`);
  if (w.length) document.getElementById('warn').innerHTML = `<div class="card warn">${w.join('<br>')}</div>`;
  load();
}

async function load() {
  const r = await fetch(`${API}/api/buildings?suitable_only=${onlySuitable}`);
  const gj = await r.json();
  if (layer) map.removeLayer(layer);
  layer = L.geoJSON(gj, {
    style: f => ({color: '#2d3b34', weight: .7, fillColor: color(f.properties.score), fillOpacity: .78}),
    onEachFeature: (f, l) => {
      l.bindTooltip(`${f.properties.kind} · ${f.properties.kwp} кВт · скор ${f.properties.score}`, {sticky: true});
      l.on('click', () => openBuilding(f.id));
    }
  }).addTo(map);
  if (gj.features.length) map.fitBounds(layer.getBounds(), {padding: [40, 40]});
}

async function openBuilding(id) {
  const b = await (await fetch(`${API}/api/buildings/${id}`)).json();
  const roof = b.roof_type === 'flat' ? 'Плоская' : 'Скатная';
  const src = b.roof_source === 'model' ? 'модель' : 'правило (baseline)';
  const money = b.needs_measurement
    ? `<div class="row"><span class="k">Экономия в год</span><span class="v">нужен замер</span></div>`
    : `<div class="row"><span class="k">Экономия в год</span><span class="v">${fmt(b.annual_kgs)} сом</span></div>`;
  const pay = b.needs_measurement
    ? `<div class="row"><span class="k">Окупаемость</span><span class="v">нужен замер</span></div>`
    : `<div class="row"><span class="k">Окупаемость, оценка</span><span class="v">${b.payback_years} лет</span></div>`;

  document.getElementById('panelBody').innerHTML = `
    <h2>${b.name || b.kind} <span style="color:#8a978f;font-weight:400">${b.id}</span></h2>
    <div class="sub">${b.why}</div>
    <div class="scorebig">${b.score}<span> / 100 пригодность под панели</span></div>
    <div class="rows">
      <div class="row"><span class="k">Мощность, которая встанет</span><span class="v"><b>${b.kwp} кВт</b></span></div>
      <div class="row"><span class="k">Выработка в год</span><span class="v">${fmt(b.annual_kwh)} кВт·ч</span></div>
      <div class="row"><span class="k">— съест само здание</span><span class="v">${fmt(b.self_kwh)} кВт·ч</span></div>
      <div class="row"><span class="k">— уйдёт в сеть</span><span class="v">${fmt(b.surplus_kwh)} кВт·ч</span></div>
      ${money}
      <div class="row"><span class="k">Стоимость установки</span><span class="v">${fmt(b.capex_kgs)} сом</span></div>
      ${pay}
      <div class="row"><span class="k">Тип кровли</span><span class="v">${roof}, p=${b.roof_prob} <small style="color:#8a978f">(${src})</small></span></div>
      <div class="row"><span class="k">Площадь кровли</span><span class="v">${fmt(b.area_m2)} м²</span></div>
      <div class="row"><span class="k">Застройка вокруг</span><span class="v">${Math.round(b.shading * 100)}% — риск затенения</span></div>
    </div>
    <div class="note">
      Затенение считается грубо, по плотности соседних зданий. Точный расчёт
      требует высот и модели горизонта — это следующий шаг.<br><br>
      Выдержит ли кровля вес панелей, по снимку определить нельзя — это проверяет инженер.
      Сервис сужает тысячи зданий до десятка кандидатов, к которым имеет смысл его звать.
    </div>`;
  document.getElementById('panel').classList.add('open');
}

function closePanel() { document.getElementById('panel').classList.remove('open'); }

document.getElementById('filter').onclick = e => {
  onlySuitable = !onlySuitable;
  e.target.classList.toggle('on', onlySuitable);
  load();
};

boot();
