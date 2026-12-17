const API = location.origin;
let layer = null, onlySuitable = true, META = null, ALL = null;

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
    w.push(`Не подтверждено входных чисел: ${META.unverified_inputs.length}. Суммы предварительные.`);
  if (w.length) document.getElementById('warn').innerHTML = `<div class="card warn">${w.join('<br>')}</div>`;
  load();
}

async function load() {
  // Сервер отдаёт 2000 лучших крыш, все они уже подходят (60+), поэтому кнопка оставляет самые лучшие.
  if (!ALL) ALL = await (await fetch(`${API}/api/buildings`)).json();
  const gj = {...ALL, features: ALL.features.filter(f => !onlySuitable || f.properties.score >= 80)};
  if (layer) map.removeLayer(layer);
  selected = null;
  layer = L.geoJSON(gj, {
    style: f => ({color: '#2d3b34', weight: .7, fillColor: color(f.properties.score), fillOpacity: .78}),
    onEachFeature: (f, l) => {
      l.bindTooltip(`${kindName(f.properties.kind)} · ${fmt(f.properties.kwp)} кВт · балл ${Math.round(f.properties.score)}`, {sticky: true});
      l.on('click', () => openBuilding(f.id));
    }
  }).addTo(map);
  // Масштаб подбираем один раз, чтобы кнопка не сбивала место на карте.
  
}

const KINDS = {commercial: 'Бизнес-центр', retail: 'Торговое здание', office: 'Офисное здание',
  apartments: 'Жилой дом', school: 'Школа', industrial: 'Промышленное здание',
  warehouse: 'Склад', house: 'Частный дом'};
const kindName = k => KINDS[k] || 'Здание';
const band = s => s >= 80 ? 'балл 80+' : s >= 60 ? 'балл 60–80' : s >= 40 ? 'балл 40–60' : 'балл ниже 40';
// Названия зданий приходят из OSM, их пишет кто угодно, поэтому экранируем.
const esc = t => String(t ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);

const NORMAL = {color: '#2d3b34', weight: .7};
let selected = null;

function select(id) {
  if (selected) selected.setStyle(NORMAL);
  selected = null;
  if (id != null && layer) layer.eachLayer(l => { if (l.feature.id === id) selected = l; });
  if (selected) { selected.setStyle({color: '#0b2b1f', weight: 3}); selected.bringToFront(); }
}

const HOMES = ['apartments', 'house', 'residential', 'detached', 'dormitory', 'semidetached_house', 'terrace'];
const som = n => n >= 1e6 ? `${(n / 1e6).toLocaleString('ru-RU', {maximumFractionDigits: 1})} млн сом`
  : `${fmt(Math.round(n / 1000))} тыс. сом`;

// Пока не все входные числа подтверждены, показываем диапазон и пишем, что это оценка.
function moneyBlock(b) {
  const hint = t => `<div class="ss" style="margin-top:8px">${t}</div>`;
  if (HOMES.includes(b.kind)) {
    const p = '<span class="pill warnpill">нужен замер</span>';
    return {badge: '', save: p, capex: p, payback: p,
      hint: hint('Для жилых домов тариф другой, поэтому здесь сумм не показываем.')};
  }
  if (!b.needs_measurement)
    return {badge: '', save: som(b.annual_kgs), capex: som(b.capex_kgs), payback: `${b.payback_years} лет`, hint: ''};
  const cap = (META.unverified_inputs || []).find(u => u.name === 'CAPEX_KGS_PER_KWP');
  const k = cap && cap.high ? cap.high / cap.value : 1;
  const lo = b.capex_kgs, hi = b.capex_kgs * k;
  const yr = c => Math.round(c / b.annual_kgs);
  const selfPct = Math.round(b.self_kwh / b.annual_kwh * 100);
  return {
    badge: '<span class="pill warnpill">предварительно</span>',
    save: `≈ ${som(b.annual_kgs)}`,
    capex: k === 1 ? `≈ ${som(lo)}` : hi >= 1e7 ? `≈ ${Math.round(lo / 1e6)}–${Math.round(hi / 1e6)} млн сом` : `${som(lo)} – ${som(hi)}`,
    payback: yr(lo) === yr(hi) ? `≈ ${yr(lo)} лет` : `≈ ${yr(lo)}–${yr(hi)} лет`,
    hint: hint(`Оценка по тарифу для бизнеса, если здание само потребляет ${selfPct}% выработки. Точную смету даёт установщик.`
      + (['yes', 'other'].includes(b.kind) ? ' Тип здания на карте не уточнён: если это жилой дом, тариф будет другой.' : '')),
  };
}

// Пример кредита: программа «Зелёное и устойчивое финансирование» (Всемирный банк),
// 8% годовых, до 5 лет, до 50 млн сомов для средних предприятий. Источник: 24.kg, декабрь 2026.
// Подробный расчёт с теми же числами на странице metrics.html.
const LOAN = {rate: 0.08, years: 5, max: 50e6};

function loanBlock(b) {
  if (HOMES.includes(b.kind) || !b.annual_kgs) return '';
  const cap = (META.unverified_inputs || []).find(u => u.name === 'CAPEX_KGS_PER_KWP');
  const k = cap && cap.high ? cap.high / cap.value : 1;
  const lo = b.capex_kgs, hi = lo * k;
  const row = (a, v) => `<div class="row"><span class="k">${a}</span><span class="v">${v}</span></div>`;
  const head = '<h3>Кредит <span class="pill warnpill">пример</span></h3>';
  const more = `metrics.html?b=${encodeURIComponent(b.id)}#credit`;
  if (hi > LOAN.max)
    return `${head}<div class="ss">Стоимость может быть больше лимита льготной программы, 50 млн сом.
      <a href="${more}">Подробно: как мы считаем</a></div>`;
  const m = LOAN.rate / 12, n = LOAN.years * 12;
  const pay = x => x * m / (1 - Math.pow(1 + m, -n));       // равный платёж в месяц
  const save = b.annual_kgs / 12;
  const rng = (x, y, f) => k > 1 ? `≈ ${f(x)}–${f(y)}` : `≈ ${f(x)}`;
  const th = x => fmt(x / 1000);
  return `${head}
    ${row('8% годовых, 5 лет', `${rng(pay(lo), pay(hi), th)} тыс. сом/мес`)}
    <div class="ss" style="margin-top:8px">Экономия закроет примерно
      ${Math.round(save / pay(hi) * 100)}–${Math.round(save / pay(lo) * 100)}% платежа.
      <a href="${more}">Подробно: как мы считаем</a></div>`;
}

async function openBuilding(id) {
  select(id);
  const b = await (await fetch(`${API}/api/buildings/${id}`)).json();
  const roof = b.roof_type === 'flat' ? 'Плоская' : 'Скатная';
  const src = b.roof_source === 'model' ? 'модель' : 'правило';
  const num = String(b.id).split('/').pop();
  const score = Math.round(b.score);
  const selfPct = b.annual_kwh ? Math.round(b.self_kwh / b.annual_kwh * 100) : 0;
  const shadePct = Math.round(b.shading * 100);
  const row = (k, v) => `<div class="row"><span class="k">${k}</span><span class="v">${v}</span></div>`;
  const m = moneyBlock(b);

  document.getElementById('panelBody').innerHTML = `
    <h2>${esc(b.name || kindName(b.kind))} <span class="num">№${esc(num)}</span></h2>
    <div class="scorebox">
      <div class="ring" style="--p:${score};--c:${color(b.score)}"><b>${score}</b></div>
      <div>
        <div class="st">Пригодность под панели</div>
        <div class="ss">${score} из 100 баллов</div>
        <span class="pill" style="background:${color(b.score)};color:${b.score >= 60 ? '#fff' : '#17241f'}">${band(b.score)}</span>
      </div>
    </div>
    <div class="tiles">
      <div class="tile"><span>Мощность, которая встанет</span><b>${fmt(b.kwp)} <small>кВт</small></b></div>
      <div class="tile"><span>Выработка в год</span><b>${fmt(b.annual_kwh)} <small>кВт·ч</small></b></div>
    </div>
    <h3>Куда пойдёт выработка</h3>
    <div class="meter"><i style="width:${selfPct}%;background:#5ea47f"></i></div>
    <div class="split">
      <div><i style="background:#5ea47f"></i>съест само здание<b>${fmt(b.self_kwh)} кВт·ч</b></div>
      <div><i style="background:#dfe5df"></i>уйдёт в сеть<b>${fmt(b.surplus_kwh)} кВт·ч</b></div>
    </div>
    <h3>Деньги ${m.badge}</h3>
    ${row('Экономия в год', m.save)}
    ${row('Стоимость установки', m.capex)}
    ${row('Окупаемость', m.payback)}
    ${m.hint}
    ${loanBlock(b)}
    <h3>Крыша и здание</h3>
    ${row('Тип кровли', `${roof}, p=${b.roof_prob} (${src})`)}
    ${row('Площадь кровли', `${fmt(b.area_m2)} м²`)}
    ${row('Застройка вокруг', `${shadePct}% — риск затенения`)}
    <div class="meter thin"><i style="width:${shadePct}%;background:#d9a400"></i></div>
    <div class="note">
      <b>Как читать результат</b><br>
      Почему такой балл: ${esc(b.why)}.<br><br>
      Затенение считается грубо, по плотности соседних зданий.
      Выдержит ли кровля вес панелей, по снимку определить нельзя — это проверяет инженер.
    </div>`;
  document.getElementById('panel').classList.add('open');
}

function closePanel() {
  document.getElementById('panel').classList.remove('open');
  select(null);
}

document.getElementById('filter').textContent = 'Только 80+ баллов';
document.getElementById('filter').onclick = e => {
  onlySuitable = !onlySuitable;
  e.target.classList.toggle('on', onlySuitable);
  load();
};

boot();
