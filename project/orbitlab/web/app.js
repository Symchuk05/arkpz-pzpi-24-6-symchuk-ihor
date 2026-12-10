const state = {
  token: localStorage.getItem('orbitlab_token') || '',
  me: null,
  mockups: [],
  profiles: [],
  experiments: [],
  selectedMockup: null,
  editingProfile: null,
};

const $ = (id) => document.getElementById(id);

function toast(text, bad) {
  const el = $('toast');
  el.textContent = text;
  el.hidden = false;
  el.className = bad ? 'toast bad' : 'toast';
  clearTimeout(el._t);
  el._t = setTimeout(() => { el.hidden = true; }, 3800);
}

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body && !headers['Content-Type']) headers['Content-Type'] = 'application/json';
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  const response = await fetch(path, { ...options, headers });
  if (response.status === 401) {
    signOut();
    throw new Error('Потрібна повторна автентифікація');
  }
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const data = await response.json();
      detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
    } catch (err) { /* ignore */ }
    throw new Error(detail);
  }
  if (response.status === 204) return null;
  return response.json();
}

function signOut() {
  state.token = '';
  state.me = null;
  localStorage.removeItem('orbitlab_token');
  $('app-view').hidden = true;
  $('login-view').hidden = false;
  $('who').textContent = 'Не авторизовано';
  $('logout').hidden = true;
}

async function signIn(event) {
  event.preventDefault();
  const body = new URLSearchParams({ username: $('email').value, password: $('password').value });
  try {
    const response = await fetch('/api/auth/token', {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body,
    });
    if (!response.ok) throw new Error('Невірна пошта або пароль');
    const data = await response.json();
    state.token = data.access_token;
    localStorage.setItem('orbitlab_token', state.token);
    await boot();
  } catch (error) {
    toast(error.message, true);
  }
}

function fmt(value, digits = 2) {
  return Number(value).toLocaleString('uk-UA', { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

/* ---------- rendering ---------- */

function renderMockups() {
  const list = $('mockups');
  list.innerHTML = '';
  state.mockups.forEach((mockup) => {
    const li = document.createElement('li');
    li.innerHTML = `<span><b>${mockup.name}</b><br><span class="muted small">${mockup.serial_number} · ${mockup.location}</span></span>`;
    const button = document.createElement('button');
    button.textContent = 'Канали';
    button.onclick = () => selectMockup(mockup);
    li.appendChild(button);
    list.appendChild(li);
  });
  const options = state.mockups.map((m) => `<option value="${m.id}">${m.name} (${m.serial_number})</option>`).join('');
  $('exp-mockup').innerHTML = options;
}

async function selectMockup(mockup) {
  state.selectedMockup = mockup;
  const channels = await api(`/api/mockups/${mockup.id}/channels`);
  const list = $('channels');
  list.innerHTML = channels.length ? '' : '<li class="muted">Каналів ще немає</li>';
  channels.forEach((channel) => {
    const li = document.createElement('li');
    const tone = channel.status === 'offline' ? 'bad' : 'ok';
    li.innerHTML = `<span>${channel.code} <span class="muted small">${channel.unit}</span></span>
      <span><span class="badge ${tone}">${channel.status}</span>
      <span class="muted small">${channel.is_synthetic ? 'синтетичний' : 'фізичний'}</span></span>`;
    list.appendChild(li);
  });
}

function renderProfiles() {
  const list = $('profiles');
  list.innerHTML = '';
  state.profiles.forEach((profile) => {
    const li = document.createElement('li');
    li.innerHTML = `<span><b>${profile.name}</b><br><span class="muted small">${profile.source_kind} · ${fmt(profile.peak_power_w, 1)} Вт · ${profile.points.length} точок</span></span>`;
    const button = document.createElement('button');
    button.textContent = 'Редагувати';
    button.onclick = () => openProfileEditor(profile);
    li.appendChild(button);
    list.appendChild(li);
  });
  $('exp-profile').innerHTML = state.profiles.map((p) => `<option value="${p.id}">${p.name}</option>`).join('');
}

function openProfileEditor(profile) {
  state.editingProfile = profile;
  $('profile-editor').hidden = false;
  const body = $('points-body');
  body.innerHTML = '';
  profile.points.forEach((point) => {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td><input type="number" value="${point.minute}" min="0" max="1440"></td>
      <td><input type="number" step="0.1" value="${point.power_w}" min="0" max="1000"></td>`;
    body.appendChild(tr);
  });
}

function renderExperiments() {
  const list = $('experiments');
  list.innerHTML = '';
  state.experiments.forEach((experiment) => {
    const li = document.createElement('li');
    li.innerHTML = `<span><b>${experiment.title}</b><br>
      <span class="muted small">макет ${experiment.mockup_id} · профіль ${experiment.profile_id} · старт: ${experiment.started_at ? experiment.started_at.slice(0, 16).replace('T', ' ') : 'не запущено'}</span></span>
      <span class="badge ${experiment.status === 'running' ? 'ok' : experiment.status === 'finished' ? 'warn' : ''}">${experiment.status}</span>`;
    list.appendChild(li);
  });
  const options = state.experiments.map((e) => `<option value="${e.id}">${e.title}</option>`).join('');
  ['balance-experiment', 'cmp-a', 'cmp-b'].forEach((id) => { $(id).innerHTML = options; });
  if (state.experiments[1]) $('cmp-b').value = state.experiments[1].id;
}

async function renderAlerts() {
  const alerts = await api('/api/alerts');
  const list = $('alerts');
  list.innerHTML = alerts.length ? '' : '<li class="muted">Оповіщень немає</li>';
  alerts.forEach((alert) => {
    const li = document.createElement('li');
    const tone = alert.resolved_at ? 'ok' : alert.severity === 'critical' ? 'bad' : 'warn';
    li.innerHTML = `<span><b>${alert.rule_type}</b><br><span class="muted small">${alert.message}</span></span>
      <span><span class="badge ${tone}">${alert.resolved_at ? 'закрито' : alert.severity}</span></span>`;
    if (!alert.resolved_at) {
      const button = document.createElement('button');
      button.textContent = 'Закрити';
      button.onclick = async () => {
        await api(`/api/alerts/${alert.id}/resolve`, { method: 'POST' });
        await renderAlerts();
      };
      li.querySelector('span:last-child').appendChild(button);
    }
    list.appendChild(li);
  });
}

/* ---------- chart ---------- */

function drawChart(points) {
  const box = $('chart');
  if (!points.length) { box.innerHTML = '<p class="muted">Немає вимірів для цієї серії.</p>'; return; }
  const width = 880, height = 280, pad = { l: 52, r: 16, t: 34, b: 44 };
  const maxY = Math.max(...points.map((p) => Math.max(p.generation_w, p.consumption_w))) * 1.15 || 1;
  const stepX = (width - pad.l - pad.r) / Math.max(points.length - 1, 1);
  const y = (value) => height - pad.b - (value / maxY) * (height - pad.t - pad.b);
  const path = (key) => points.map((p, i) => `${i ? 'L' : 'M'}${(pad.l + i * stepX).toFixed(1)},${y(p[key]).toFixed(1)}`).join(' ');
  const area = `${path('generation_w')} L${(pad.l + (points.length - 1) * stepX).toFixed(1)},${height - pad.b} L${pad.l},${height - pad.b} Z`;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((ratio) => {
    const value = maxY * ratio;
    return `<line x1="${pad.l}" y1="${y(value)}" x2="${width - pad.r}" y2="${y(value)}" stroke="#e3e9f1"/>
      <text x="${pad.l - 8}" y="${y(value) + 4}" text-anchor="end" font-size="11" fill="#5d6b80">${value.toFixed(1)}</text>`;
  }).join('');
  const labels = points.map((p, i) => (i % Math.ceil(points.length / 6) === 0
    ? `<text x="${pad.l + i * stepX}" y="${height - 12}" text-anchor="middle" font-size="11" fill="#5d6b80">${p.period.slice(11)}</text>`
    : '')).join('');
  box.innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Графік енергобалансу">
    ${ticks}
    <path d="${area}" fill="rgba(15,107,92,0.10)"/>
    <path d="${path('generation_w')}" fill="none" stroke="#0f6b5c" stroke-width="2.4"/>
    <path d="${path('consumption_w')}" fill="none" stroke="#a5271d" stroke-width="2.4" stroke-dasharray="6 4"/>
    ${labels}
    <rect x="${pad.l}" y="6" width="11" height="3" fill="#0f6b5c"/>
    <text x="${pad.l + 18}" y="12" font-size="11" fill="#0f6b5c">генерація</text>
    <rect x="${pad.l + 92}" y="6" width="11" height="3" fill="#a5271d"/>
    <text x="${pad.l + 110}" y="12" font-size="11" fill="#a5271d">споживання</text>
  </svg>`;
}

async function loadBalance() {
  const id = $('balance-experiment').value;
  if (!id) { $('chart').innerHTML = '<p class="muted">Спершу створіть серію експериментів.</p>'; return; }
  const period = $('balance-period').value;
  const [report, summary] = await Promise.all([
    api(`/api/analytics/balance?experiment_id=${id}&period=${period}`),
    api(`/api/analytics/summary?experiment_id=${id}`),
  ]);
  drawChart(report.points);
  $('balance-summary').innerHTML = `
    <div><span>Генерація</span><b>${fmt(report.generation_wh, 2)} Вт·год</b></div>
    <div><span>Споживання</span><b>${fmt(report.consumption_wh, 2)} Вт·год</b></div>
    <div><span>Дефіцит</span><b>${fmt(report.deficit_pct, 1)} %</b></div>
    <div><span>Ліміт дефіциту</span><b>${fmt(summary.limits.deficit_pct, 0)} %</b></div>
    <div><span>Середній струм</span><b>${fmt(summary.avg_current_a, 2)} А</b></div>
    <div><span>Макс. температура</span><b>${fmt(summary.max_temp_c, 1)} °C</b></div>`;
}

async function explain() {
  const id = $('balance-experiment').value;
  if (!id) return;
  try {
    const data = await api('/api/analytics/explain', { method: 'POST', body: JSON.stringify({ experiment_id: Number(id) }) });
    const out = $('explain-out');
    out.hidden = false;
    out.innerHTML = `<p class="small muted">Джерело пояснення: ${data.provider === 'llm' ? 'LLM-провайдер' : 'правила системи'}</p>
      <p>${data.summary}</p>
      <ul>${data.factors.map((f) => `<li>${f}</li>`).join('')}</ul>`;
  } catch (error) {
    toast(error.message, true);
  }
}

async function compare() {
  const a = $('cmp-a').value, b = $('cmp-b').value;
  if (!a || !b) return;
  const [ra, rb] = await Promise.all([
    api(`/api/analytics/summary?experiment_id=${a}`),
    api(`/api/analytics/summary?experiment_id=${b}`),
  ]);
  const row = (label, key, digits) => `<tr><td>${label}</td><td class="num">${fmt(ra[key], digits)}</td><td class="num">${fmt(rb[key], digits)}</td></tr>`;
  const bar = (valueA, valueB) => {
    const max = Math.max(valueA, valueB) || 1;
    return `<div class="compare-bars">
      <div class="bar"><span style="width:${(valueA / max) * 100}%"></span></div>
      <div class="bar alt"><span style="width:${(valueB / max) * 100}%"></span></div></div>`;
  };
  $('compare-out').innerHTML = `
    <table><thead><tr><th>Показник</th><th>${ra.title.slice(0, 28)}</th><th>${rb.title.slice(0, 28)}</th></tr></thead>
    <tbody>
      ${row('Споживання, Вт·год', 'energy_wh', 2)}
      ${row('Генерація, Вт·год', 'generation_wh', 2)}
      ${row('Дефіцит, %', 'deficit_pct', 1)}
      ${row('Середній струм, А', 'avg_current_a', 2)}
      ${row('Макс. температура, °C', 'max_temp_c', 1)}
      <tr><td>Споживання</td><td colspan="2">${bar(ra.energy_wh, rb.energy_wh)}</td></tr>
      <tr><td>Дефіцит</td><td colspan="2">${bar(ra.deficit_pct, rb.deficit_pct)}</td></tr>
    </tbody></table>`;
}

/* ---------- actions ---------- */

async function createMockup(event) {
  event.preventDefault();
  try {
    await api('/api/mockups', {
      method: 'POST',
      body: JSON.stringify({ name: $('mockup-name').value, serial_number: $('mockup-serial').value }),
    });
    $('mockup-form').reset();
    await loadAll();
    toast('Макет створено');
  } catch (error) { toast(error.message, true); }
}

async function createProfile(event) {
  event.preventDefault();
  try {
    await api('/api/profiles/generate', {
      method: 'POST',
      body: JSON.stringify({
        name: $('profile-name').value,
        source_kind: $('profile-kind').value,
        peak_power_w: Number($('profile-peak').value),
      }),
    });
    $('profile-form').reset();
    await loadAll();
    toast('Профіль згенеровано');
  } catch (error) { toast(error.message, true); }
}

async function savePoints() {
  const rows = [...$('points-body').querySelectorAll('tr')];
  const points = rows.map((tr) => {
    const [minute, power] = tr.querySelectorAll('input');
    return { minute: Number(minute.value), power_w: Number(power.value) };
  });
  const source = state.editingProfile;
  try {
    await api('/api/profiles', {
      method: 'POST',
      body: JSON.stringify({
        name: `${source.name} (ред.)`,
        source_kind: source.source_kind,
        description: 'Сценарій, відредагований у вебклієнті',
        peak_power_w: Math.max(...points.map((p) => p.power_w), 0.1),
        is_synthetic: true,
        points,
      }),
    });
    await loadAll();
    toast('Профіль збережено');
  } catch (error) { toast(error.message, true); }
}

async function createExperiment(event) {
  event.preventDefault();
  try {
    await api('/api/experiments', {
      method: 'POST',
      body: JSON.stringify({
        mockup_id: Number($('exp-mockup').value),
        profile_id: Number($('exp-profile').value),
        title: $('exp-title').value,
      }),
    });
    $('exp-title').value = '';
    await loadAll();
    toast('Серію створено');
  } catch (error) { toast(error.message, true); }
}

async function runRules() {
  try {
    const created = await api('/api/alerts/run', { method: 'POST' });
    await renderAlerts();
    toast(created.length ? `Нових оповіщень: ${created.length}` : 'Правила перевірено, нових немає');
  } catch (error) { toast(error.message, true); }
}

/* ---------- boot ---------- */

async function loadAll() {
  const [mockups, profiles, experiments] = await Promise.all([
    api('/api/mockups'),
    api('/api/profiles'),
    api('/api/experiments'),
  ]);
  state.mockups = mockups;
  state.profiles = profiles;
  state.experiments = experiments;
  renderMockups();
  renderProfiles();
  renderExperiments();
  if (mockups[0] && !state.selectedMockup) await selectMockup(mockups[0]);
  await renderAlerts();
  await loadBalance();
}

async function boot() {
  if (!state.token) { signOut(); return; }
  try {
    state.me = await api('/api/auth/me');
  } catch (error) {
    signOut();
    return;
  }
  $('login-view').hidden = true;
  $('app-view').hidden = false;
  $('who').textContent = `${state.me.full_name} · ${state.me.role}`;
  $('logout').hidden = false;
  await loadAll();
}

document.addEventListener('DOMContentLoaded', () => {
  $('login-form').addEventListener('submit', signIn);
  $('logout').addEventListener('click', signOut);
  $('mockup-form').addEventListener('submit', createMockup);
  $('profile-form').addEventListener('submit', createProfile);
  $('experiment-form').addEventListener('submit', createExperiment);
  $('save-points').addEventListener('click', savePoints);
  $('balance-experiment').addEventListener('change', loadBalance);
  $('balance-period').addEventListener('change', loadBalance);
  $('explain').addEventListener('click', explain);
  $('compare-btn').addEventListener('click', compare);
  $('run-rules').addEventListener('click', runRules);
  document.querySelectorAll('.tab').forEach((tab) => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.tab').forEach((t) => t.classList.toggle('active', t === tab));
      document.querySelectorAll('.tab-panel').forEach((panel) => {
        panel.hidden = panel.id !== `panel-${tab.dataset.tab}`;
      });
      if (tab.dataset.tab === 'balance') loadBalance();
      if (tab.dataset.tab === 'alerts') renderAlerts();
    });
  });
  boot();
});
