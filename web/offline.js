// Used only inside the standalone export. The server continues to use Python.
const snapshot = JSON.parse(document.getElementById('snapshot').textContent);

function treePrediction(tree, inputs) {
  let node = tree[0];
  while (node.length > 1) {
    const [feature, threshold, left, right] = node;
    node = tree[inputs[feature] <= threshold ? left : right];
  }
  return node[0];
}

// Mirror features_for in build_features.py. Index zero is the last observed month.
function offlineScenario(model, market, shift) {
  const {data, offset, features, weight, trees, calendar} = model;
  if (!Number.isInteger(market) || market < -1 || market >= data.markets.length ||
      !Number.isInteger(shift) || Math.abs(shift) > 30) {
    throw new RangeError('Invalid market or scenario percentage.');
  }
  const history = data.observed.slice(-15).reverse();
  const latest = history[0].map((count, i) => market === -1 || market === i
    ? Math.floor((count * (100 + shift) + 50) / 100) : count);
  history[0] = latest;
  const sum = xs => xs.reduce((a, b) => a + b, 0);
  const mean = xs => sum(xs) / xs.length;
  const level = v => Math.log(v + offset);
  const change = (a, b) => level(a) - level(b);
  const national = history.map(sum);
  const nRecent = mean(national.slice(0, 3));
  const nPrevious = mean(national.slice(12, 15));

  const forecast = latest.map((count, i) => {
    const x = history.map(month => month[i]);
    const seasonal = x[10];
    const recent = mean(x.slice(0, 3));
    const previous = mean(x.slice(12, 15));
    const annual = mean(x.slice(0, 12));
    const logs = x.slice(0, 12).map(level);
    const centre = mean(logs);
    const row = {
      ...calendar,
      log_latest: level(count), log_recent: level(recent),
      log_year_ago: level(seasonal), log_level: level(annual),
      recent_yoy: change(recent, previous), latest_yoy: change(count, x[12]),
      short_change: change(count, mean(x.slice(1, 4))),
      recent_vs_level: change(recent, annual), year_ago_vs_level: change(seasonal, annual),
      prior_season_step: change(seasonal, previous),
      volatility: Math.sqrt(mean(logs.map(v => (v - centre) ** 2))),
      log_share: change(recent, nRecent), national_yoy: change(nRecent, nPrevious),
      national_short_change: change(national[0], mean(national.slice(1, 4))),
      national_season_step: change(national[10], nPrevious)
    };
    // scikit-learn casts tree inputs to single precision before testing splits.
    const inputs = features.map(name => Math.fround(row[name]));
    if (!inputs.every(Number.isFinite)) throw new Error('Unrecognised model input.');
    const adjustment = mean(trees.map(tree => treePrediction(tree, inputs)));
    const anchor = 0.8 * seasonal + 0.2 * recent;
    return Math.max(0, (anchor + offset) * Math.exp(weight * adjustment) - offset);
  });
  return {latest, forecast};
}

async function readJSON(url, signal) {
  signal?.throwIfAborted();
  if (url === '/api/data') {
    const replay = offlineScenario(snapshot, -1, 0);
    if (!replay.forecast.every((v, i) => Math.abs(v - snapshot.data.baseline.forecast[i]) < 1e-6)) {
      throw new Error('Offline replay does not match the saved forecast.');
    }
    return snapshot.data;
  }
  const [path, query] = url.split('?');
  const params = new URLSearchParams(query);
  if (path !== '/api/forecast' || !params.has('market') || !params.has('shift')) {
    throw new Error('Unknown offline request.');
  }
  return offlineScenario(snapshot, Number(params.get('market')), Number(params.get('shift')));
}
