/* SVG charts use complete calendar months. A null entry always means missing. */
const ns = 'http://www.w3.org/2000/svg';
const teal = '#087e6a', amber = '#ed8e38', blue = '#5274bc';
const number = new Intl.NumberFormat('en-US', {maximumFractionDigits: 0});

export function month(date, length = 'short') {
  return new Date(date + '-01T00:00:00Z').toLocaleDateString('en-US', {
    timeZone: 'UTC', month: length, year: 'numeric'
  });
}

function draw(parent, type, attrs, text) {
  const el = document.createElementNS(ns, type);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  if (text !== undefined) el.textContent = text;
  parent.append(el);
  return el;
}

function ticks(values) {
  const lo = Math.min(...values), hi = Math.max(...values);
  const step0 = Math.max(1, (hi - lo) / 4);
  const scale = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find(k => k * scale >= step0) * scale;
  const min = Math.max(0, Math.floor(lo / step) * step);
  const max = Math.max(min + step, Math.ceil(hi / step) * step);
  return Array.from({length: Math.round((max - min) / step) + 1}, (_, i) => min + i * step);
}

function label(value) {
  return value >= 1000 ? Number((value / 1000).toFixed(2)) + 'k' : number.format(value);
}

export function plot(box, dates, observed, comparison, method, adjusted = null) {
  const w = box.clientWidth, h = box.clientHeight;
  if (!w || !h) return;
  const future = observed.length < dates.length;
  const n = dates.length, last = observed.length - 1;
  const axis = ticks([...observed, ...comparison, adjusted].filter(v => v != null));
  const left = w < 425 ? 38 : 52, right = w < 425 ? 20 : 29;
  const top = 15, bottom = h - 32;
  const x = i => left + i * (w - left - right) / (n - 1);
  const y = value => bottom - (value - axis[0]) * (bottom - top) / (axis.at(-1) - axis[0]);
  const coords = values => values.map((v,i) =>
    (i ? 'L' : 'M') + x(i) + ',' + y(v)).join(' ');
  const id = 'fade-' + box.id;
  box.replaceChildren();
  const svg = draw(box, 'svg', {class:'chart', viewBox:'0 0 ' + w + ' ' + h, 'aria-hidden':true});
  const gradient = draw(draw(svg, 'defs', {}), 'linearGradient', {id, x1:0, y1:0, x2:0, y2:1});
  draw(gradient, 'stop', {offset:0, 'stop-color':teal, 'stop-opacity':.16});
  draw(gradient, 'stop', {offset:1, 'stop-color':teal, 'stop-opacity':.01});
  for (const value of axis) {
    draw(svg,'line',{x1:left, y1:y(value), x2:w-right, y2:y(value), stroke:'#dce8e1', 'stroke-dasharray':'4 4'});
    draw(svg,'text',{x:left-10, y:y(value)+4, 'text-anchor':'end'},label(value));
  }

  const slots = Math.max(2, Math.min(9, Math.floor((w - left - right) / (w < 440 ? 65 : 77))));
  const labelIds = Array.from({length:slots}, (_,i) => Math.round(i*(n-1)/(slots-1)));
  for (const i of labelIds) {
    const short = month(dates[i]);
    const suffix = dates.length > 14 || i === 0 || i === n-1;
    const value = short.slice(0,3) + (suffix ? ' ’' + dates[i].slice(2,4) : '');
    draw(svg,'text',{x:x(i), y:h-6, 'text-anchor':i === n-1 && w < 425 ? 'end' : 'middle'},value);
  }

  function series(values, color) {
    const line = coords(values);
    if (color === teal) {
      draw(svg,'path',{d:line+' L'+x(last)+','+bottom+' L'+left+','+bottom+' Z', fill:'url(#'+id+')'});
    }
    draw(svg,'path',{d:line,fill:'none', stroke:color,'stroke-width':2.6,
      'stroke-linecap':'round','stroke-linejoin':'round'});
    if (n < 20) values.forEach((v,i) =>
      draw(svg,'circle',{cx:x(i),cy:y(v),r:3.5,fill:color,stroke:'white','stroke-width':1.4}));
  }
  series(observed,teal);
  if (future) {
    const futureY = comparison.at(-1);
    // A guide spans the two-month gap. No December estimate is plotted.
    draw(svg,'line',{x1:x(last),y1:y(adjusted ?? observed[last]),x2:x(n-1),y2:y(futureY),
      stroke:amber,'stroke-width':2.6,'stroke-dasharray':'5 5','stroke-linecap':'round'});
    if (adjusted != null) {
      draw(svg,'rect',{x:-4.5,y:-4.5,width:9,height:9,rx:1,fill:blue,stroke:'white',
        transform:'translate('+x(last)+' '+y(adjusted)+') rotate(45)'});
    }
    draw(svg,'circle',{cx:x(n-1),cy:y(futureY),r:11,fill:'#fce7d4'});
    draw(svg,'circle',{cx:x(n-1),cy:y(futureY),r:6,fill:amber,stroke:'white','stroke-width':2});
  } else {
    series(comparison,amber);
  }

  const guideline = draw(svg,'line',{y1:top,y2:bottom,stroke:'#5e827c','stroke-dasharray':'3 3',visibility:'hidden'});
  const hover = document.createElement('div');
  hover.className = 'hover';
  hover.setAttribute('role','status');
  hover.hidden = true;
  box.append(hover);
  let index = n-1;
  function inspect(i) {
    index = Math.max(0, Math.min(n-1, i));
    const position = x(index);
    guideline.setAttribute('x1',position);
    guideline.setAttribute('x2',position);
    guideline.setAttribute('visibility','visible');
    hover.replaceChildren();
    const heading = document.createElement('b');
    heading.textContent = month(dates[index], 'long');
    hover.append(heading);
    const entries = [];
    if (observed[index] != null) entries.push('Recorded  ' + number.format(observed[index]));
    if (index === last && adjusted != null) entries.push('Scenario  ' + number.format(adjusted));
    if (comparison[index] != null) entries.push(method + '  ' + number.format(comparison[index]));
    if (!entries.length) entries.push('No observation');
    for (const entry of entries) {
      const line = document.createElement('div');
      line.textContent = entry;
      hover.append(line);
    }
    hover.hidden = false;
    hover.style.top = '8px';
    hover.style.left = Math.max(0, position + 14 + hover.offsetWidth > w ?
      position - hover.offsetWidth - 10 : position + 10) + 'px';
  }
  function hide() {
    hover.hidden = true;
    guideline.setAttribute('visibility','hidden');
  }
  box.onpointerdown = box.onpointermove = e => {
    const offset = e.clientX - box.getBoundingClientRect().left;
    inspect(Math.round((offset-left) * (n-1) / (w-left-right)));
  };
  box.onpointerleave = box.onblur = hide;
  box.onkeydown = e => {
    if (e.key === 'Escape') hide();
    if (['ArrowLeft','ArrowRight','Home','End'].includes(e.key)) {
      e.preventDefault();
      inspect({Home:0,End:n-1,ArrowLeft:index-1,ArrowRight:index+1}[e.key]);
    }
  };
}
