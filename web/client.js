import {month, plot} from './charts.js';

const $ = id => document.getElementById(id);
const show = (id, text) => { $(id).textContent = text; };
const total = counts => counts.reduce((s, v) => s + v, 0);
const format = (v, places = 0) => v.toLocaleString('en-US',
  {minimumFractionDigits:places, maximumFractionDigits:places});
const difference = (v, base) => base ? 100 * (v / base - 1) : null;
const signed = v => v == null ? '—' : (v > 0 ? '+' : '') + format(v, 2) + '%';
const tone = v => v == null || v === 0 ? '' : v < 0 ? 'negative' : 'positive';
const state = {page:'forecast', market:-1, months:12, shift:0, sort:'forecast', direction:-1, expanded:false};
let data, current, prior, latest, target, pending, timer, requestId = 0;
const valueFor = counts => state.market === -1 ? total(counts) : counts[state.market];
const marketName = () => state.market === -1 ? 'All markets' : data.markets[state.market];

async function readJSON(url, signal) {
  const response = await fetch(url, {signal});
  if (!response.ok) throw new Error('Could not retrieve local results.');
  return response.json();
}

function node(tag, text, name) {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (name) el.className = name;
  return el;
}

function addCell(row, content, name) {
  const cell = node('td', null, name);
  if (content instanceof Node) cell.append(content);
  else cell.textContent = content;
  row.append(cell);
  return cell;
}

function bar(percentage) {
  const el = node('span', null, 'bar');
  const fill = node('i');
  fill.style.width = Math.min(100, Math.max(0,percentage)) + '%';
  el.append(fill);
  return el;
}

function drawHistory() {
  if (state.page !== 'forecast') return;
  const dates = data.months.slice(-state.months);
  const values = data.observed.slice(-state.months).map(valueFor);
  // Derive the gap from calendar arithmetic so incomplete months cannot look observed.
  const gap = new Date(latest + '-01T00:00:00Z');
  gap.setUTCMonth(gap.getUTCMonth() + 1);
  const missing = gap.toISOString().slice(0,7);
  dates.push(missing, target);
  const prediction = Array(dates.length).fill(null);
  prediction[dates.length-1] = valueFor(current.forecast);
  plot($('history'), dates, values, prediction, 'Forecast', state.shift ? valueFor(current.latest) : null);
  show('gap',month(missing) + ' has no observation.');
}

function forecastView() {
  const base = valueFor(data.baseline.forecast);
  const estimate = valueFor(current.forecast);
  const yoy = difference(estimate,valueFor(prior));
  show('estimate',format(estimate));
  show('estimateLabel',month(target,'long') + (state.shift ? ' scenario' : ' estimate'));
  show('yearChange',signed(yoy));
  $('yearChange').className = 'change ' + tone(yoy);
  show('reference',marketName() + ' · ' + format(valueFor(prior)) + ' arrivals in ' + month(data.priorDate));
  show('explain','Adjust ' + month(latest,'long') + ' arrivals for ' +
    (state.market < 0 ? 'all markets' : marketName()) + ' to see how the forecast changes.');
  show('latest',format(valueFor(current.latest)));
  if (state.shift) $('latest').prepend(node('span',format(valueFor(data.baseline.latest)) + ' →'));
  show('original',format(base));
  show('delta',signed(difference(estimate,base)));
  $('inputKey').hidden = !state.shift;
  show('rankInfo',(state.shift ? 'Scenario · ' : '') + month(target,'long') +
    ' · Select a market to see its forecast.');
  drawHistory();
  marketTable();
}

function rowsByMarket() {
  const all = total(current.forecast);
  return data.markets.map((name,index) => {
    const forecast = current.forecast[index];
    return {name,index,forecast,previous:prior[index],yoy:difference(forecast,prior[index]),
      share:all ? 100 * forecast / all : 0};
  }).sort((a,b) => {
    const key = state.sort;
    if (a[key] == null || b[key] == null) return Number(a[key]==null)-Number(b[key]==null);
    return state.direction * (key === 'name' ? a.name.localeCompare(b.name) : a[key]-b[key]);
  });
}

function marketTable() {
  const list = rowsByMarket();
  const query = $('search').value.toLowerCase().trim();
  const filtered = list.filter(r => r.name.toLowerCase().includes(query));
  const display = state.expanded ? filtered : filtered.slice(0,6);
  const tbody = $('ranks');
  tbody.replaceChildren();
  for (const r of display) {
    const row = node('tr');
    if (r.index === state.market) row.className = 'selected';
    const link = node('button',r.name,'market-link');
    link.onclick = () => {
      selectMarket(r.index);
      $('markets').focus({preventScroll:true});
      window.scrollTo(0,0);
    };
    addCell(row,link).prepend(node('span',String(list.indexOf(r)+1).padStart(2,'0'),'num'));
    addCell(row,format(r.forecast));
    addCell(row,format(r.previous),'wide');
    addCell(row,signed(r.yoy),tone(r.yoy));
    const share = node('div',null,'share');
    share.append(bar(r.share),node('span',format(r.share,2)+'%'));
    addCell(row,share,'wide');
    tbody.append(row);
  }
  show('count',filtered.length ? 'Showing '+display.length+' of '+filtered.length+' markets' : 'No matching markets');
  $('more').hidden = filtered.length <= 6;
  show('more',state.expanded ? 'Show fewer ↑' : 'Show all '+filtered.length+' ↓');
  document.querySelectorAll('[data-sort]').forEach(btn => {
    if (state.sort === btn.dataset.sort) btn.parentElement.setAttribute('aria-sort', state.direction < 0 ? 'descending' : 'ascending');
    else btn.parentElement.removeAttribute('aria-sort');
  });
}

function exportForecast() {
  // A searchable table is a view. The export always contains all market groups.
  const rows = [['target_month','as_of','market','scenario_market','shift_pct','original_input',
    'scenario_input','baseline_forecast','forecast','same_month_last_year','change_pct','share_pct']];
  for (const r of rowsByMarket()) {
    rows.push([target,latest,r.name,marketName(),state.shift,data.baseline.latest[r.index],
      current.latest[r.index],data.baseline.forecast[r.index],r.forecast,r.previous,r.yoy,r.share]);
  }
  const cell = v => '"' + String(v ?? '').replaceAll('"','""') + '"';
  const content = rows.map(r => r.map(cell).join(',')).join('\r\n')+'\r\n';
  const url = URL.createObjectURL(new Blob([content], {type:'text/csv;charset=utf-8'}));
  const link = node('a');
  link.href = url;
  link.download = 'serendib-'+target+(state.shift?'-scenario':'')+'.csv';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function status(text, error = false) {
  show('status',text);
  $('status').classList.toggle('error',error);
}

function setRange(value) {
  $('shift').value = value;
  $('shift').style.setProperty('--level', ((value+30)/60*100)+'%');
}

function cancelRequest() {
  requestId++;
  clearTimeout(timer);
  pending?.abort();
}

function reset() {
  cancelRequest();
  state.shift = 0;
  current = data.baseline;
  $('pct').value = 0;
  setRange(0);
  $('csv').disabled = false;
  $('pct').removeAttribute('aria-invalid');
  status('Base forecast · Original observations');
  forecastView();
}

function updateScenario() {
  cancelRequest();
  const value = $('pct').valueAsNumber;
  const invalid = !Number.isInteger(value) || value < -30 || value > 30;
  $('pct').setAttribute('aria-invalid',String(invalid));
  $('csv').disabled = true;
  if (invalid) {
    status('Use a whole number from −30 to 30. Values are unchanged.',true);
    return;
  }
  if (value === 0) return reset();
  setRange(value);
  status('Calculating the scenario…');
  const version = requestId;
  timer = setTimeout(async () => {
    pending = new AbortController();
    try {
      const next = await readJSON('/api/forecast?market='+state.market+'&shift='+value,pending.signal);
      if (version !== requestId) return;
      current = next;
      state.shift = value;
      forecastView();
      $('csv').disabled = false;
      status('Scenario only · Recorded arrivals are unchanged');
    } catch (error) {
      if (error.name !== 'AbortError' && version === requestId) {
        $('pct').value = state.shift;
        setRange(state.shift);
        $('csv').disabled = false;
        status('No update. Check the local server and try again.',true);
      }
    }
  }, 110);
}

function selectMarket(index) {
  state.market = index;
  $('markets').value = String(index);
  reset();
  if (state.page === 'results') testView();
}

function testView() {
  const method = $('algorithm').value;
  const dates = data.test.months;
  const obs = dates.map(date => valueFor(data.observed[data.months.indexOf(date)]));
  const est = data.test.estimates[method].map(valueFor);
  const error = est.map((v,i) => v-obs[i]);
  const ae = total(error.map(Math.abs));
  const summary = [
    ['MAE',format(ae/obs.length,2)],
    ['RMSE',format(Math.sqrt(total(error.map(v => v*v))/obs.length),2)],
    ['WAPE',total(obs) ? format(100*ae/total(obs),2)+'%' : '—'],
    ['Bias',format(total(error)/obs.length,2)]
  ];
  show('testTitle',marketName()+' · Actual vs predicted');
  show('testRange',month(dates[0])+' to '+month(dates.at(-1))+' · Two-month forecasts');
  show('methodKey',method);
  plot($('backtest'),dates,obs,est,method);
  $('scores').replaceChildren();
  for (const [label,score] of summary) {
    const box = node('div');
    box.append(node('dt',label),node('dd',score));
    $('scores').append(box);
  }
  show('grain',state.market < 0 ? 'These errors use 11 national totals. Overestimates and underestimates across markets can cancel out.' :
    'These errors cover 11 months for '+marketName()+'. Scenario changes never affect historical scores.');
  for (const row of $('comparison').children) row.classList.toggle('selected',row.dataset.method === method);
}

function comparisonTable() {
  const selected = data.summary.selection.method;
  for (const r of data.metrics) {
    const tr = node('tr');
    tr.dataset.method = r.method;
    const button = node('button',r.method,'model-link');
    button.onclick = () => {
      $('algorithm').value = r.method;
      testView();
      $('algorithm').focus({preventScroll:true});
      window.scrollTo(0,0);
    };
    addCell(tr,button);
    for (const key of ['validation_MAE','MAE','RMSE','WAPE','sMAPE','R2','Bias']) {
      const suffix = key.includes('APE') ? '%' : '';
      addCell(tr,format(Number(r[key]),key === 'R2' ? 4 : 2) + suffix);
    }
    $('comparison').append(tr);
  }
  show('compareNote','All '+data.summary.test_rows+' market-months · Select a method to compare it above.');
  const rmse = data.metrics.reduce((best,r) => Number(r.RMSE) < Number(best.RMSE) ? r : best);
  show('resultNote', selected+' won validation and powers the app. '+data.summary.lowest_test_MAE_method+
    ' had the lowest test MAE. '+rmse.method+' had the lowest test RMSE. Positive bias means overprediction.');
  const highest = Math.max(1,...data.importance.map(r => Number(r.mean_MAE_change)));
  for (const r of data.importance) {
    const line = node('div',null,'row');
    const value = Number(r.mean_MAE_change);
    line.append(node('span',r.group),node('b',format(value,2)));
    $('importance').append(line,bar(100*value/highest));
  }
}

function navigate() {
  const titles = {forecast:'Arrivals forecast', results:'Test results', method:'Data & method'};
  const hash = location.hash.slice(1);
  state.page = Object.hasOwn(titles,hash) ? hash : 'forecast';
  for (const page of Object.keys(titles)) $(page).hidden = page !== state.page;
  for (const link of document.querySelectorAll('nav a')) {
    if (link.hash === '#'+state.page) link.setAttribute('aria-current','page');
    else link.removeAttribute('aria-current');
  }
  show('title',titles[state.page]);
  $('marketBox').hidden = state.page === 'method';
  if (state.page === 'forecast') drawHistory();
  if (state.page === 'results') testView();
  window.scrollTo(0,0);
}

async function start() {
  data = await readJSON('/api/data');
  latest = data.months.at(-1);
  target = data.summary.forecast_month;
  data.priorDate = (Number(target.slice(0,4))-1) + target.slice(4);
  prior = data.observed[data.months.indexOf(data.priorDate)];
  show('priorMonth',month(data.priorDate));
  const latestName = month(latest,'long').split(' ')[0];
  show('changeLabel',latestName+' change');
  show('inputLabel',latestName+' input');
  show('cutoff','Observed through '+month(latest,'long'));
  $('markets').add(new Option('All markets','-1'));
  data.markets.map((name,i) => ({name,i})).sort((a,b) => a.name.localeCompare(b.name))
    .forEach(({name,i}) => $('markets').add(new Option(name,String(i))));
  data.metrics.forEach(r => $('algorithm').add(new Option(r.method,r.method)));
  $('algorithm').value = data.summary.selection.method;
  $('markets').onchange = () => selectMarket(Number($('markets').value));
  $('algorithm').onchange = testView;
  $('reset').onclick = reset;
  $('shift').oninput = () => {
    $('pct').value = $('shift').value;
    updateScenario();
  };
  $('pct').oninput = updateScenario;
  $('pct').onfocus = () => $('pct').select();
  $('pct').onkeydown = e => {
    if (e.key === 'Escape') reset();
    if (e.key === 'Enter') $('pct').blur();
  };
  $('more').onclick = () => { state.expanded = !state.expanded; marketTable(); };
  $('search').oninput = () => { state.expanded = false; marketTable(); };
  $('csv').onclick = exportForecast;
  document.querySelectorAll('[data-sort]').forEach(btn => {
    btn.onclick = () => {
      const field = btn.dataset.sort;
      state.direction = state.sort === field ? -state.direction : (field === 'name' ? 1 : -1);
      state.sort = field;
      marketTable();
    };
  });
  const ranges = document.querySelectorAll('[data-months]');
  ranges.forEach(btn => {
    btn.onclick = () => {
      state.months = Number(btn.dataset.months);
      ranges.forEach(b => b.setAttribute('aria-pressed',String(b === btn)));
      drawHistory();
    };
  });
  comparisonTable();
  $('loading').hidden = true;
  $('app').hidden = $('footer').hidden = false;
  show('engine',data.summary.selection.method+' · Local model');
  $('engine').classList.add('ready');
  reset();
  navigate();
  window.addEventListener('hashchange',navigate);
  for (const link of document.querySelectorAll('header a')) {
    link.addEventListener('click',event => {
      if (link.hash === location.hash) {
        event.preventDefault();
        window.scrollTo(0,0);
      }
    });
  }
  const resize = new ResizeObserver(() => {
    if (state.page === 'results') testView();
    if (state.page === 'forecast') drawHistory();
  });
  resize.observe($('history'));
  resize.observe($('backtest'));
}

start().catch(error => {
  console.error(error);
  $('app').hidden = $('footer').hidden = true;
  $('loading').hidden = false;
  show('engine','Model unavailable');
  show('loading','Start python app.py from your project folder, then refresh this page at the address printed in the terminal.');
});
