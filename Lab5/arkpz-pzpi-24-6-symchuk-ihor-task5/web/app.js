const state = { token: localStorage.getItem("ecopulse_token"), buildings: [] };

const el = (id) => document.getElementById(id);

function authHeaders() {
  return { "Content-Type": "application/json", Authorization: `Bearer ${state.token}` };
}

async function api(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { ...authHeaders(), ...(options.headers || {}) } });
  if (response.status === 401) {
    logout();
    throw new Error("Потрібна повторна авторизація");
  }
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `HTTP ${response.status}`);
  }
  return response.status === 204 ? null : response.json();
}

function setStatus(text, ok) {
  const node = el("status");
  node.textContent = text;
  node.classList.toggle("ok", Boolean(ok));
}

function logout() {
  state.token = null;
  localStorage.removeItem("ecopulse_token");
  el("login-card").classList.remove("hidden");
  el("dashboard").classList.add("hidden");
  setStatus("Не авторизовано", false);
}

async function login(event) {
  event.preventDefault();
  const response = await fetch("/api/auth/token", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: el("email").value, password: el("password").value }),
  });
  if (!response.ok) {
    el("login-hint").textContent = "Невірна пошта або пароль";
    return;
  }
  const data = await response.json();
  state.token = data.access_token;
  localStorage.setItem("ecopulse_token", state.token);
  el("login-card").classList.add("hidden");
  el("dashboard").classList.remove("hidden");
  setStatus("Авторизовано", true);
  await refreshAll();
}

async function refreshAll() {
  state.buildings = await api("/api/buildings");
  renderBuildings();
  renderBuildingSelects();
  await refreshDevices();
  await refreshAlerts();
  if (state.buildings.length) {
    await renderChart(state.buildings[0].id);
  }
}

function renderBuildings() {
  const list = el("building-list");
  list.innerHTML = "";
  state.buildings.forEach((building) => {
    const item = document.createElement("li");
    item.innerHTML = `<div><strong>${building.name}</strong><div class="meta">${building.address}, ${building.city}</div></div><span class="meta">${building.area_m2} м²</span>`;
    list.appendChild(item);
  });
}

function renderBuildingSelects() {
  [el("device-building"), el("chart-building")].forEach((select) => {
    select.innerHTML = "";
    state.buildings.forEach((building) => {
      const option = document.createElement("option");
      option.value = building.id;
      option.textContent = building.name;
      select.appendChild(option);
    });
  });
}

async function refreshDevices() {
  const devices = await api("/api/devices");
  const list = el("device-list");
  list.innerHTML = "";
  devices.forEach((device) => {
    const item = document.createElement("li");
    const building = state.buildings.find((b) => b.id === device.building_id);
    item.innerHTML = `<div><strong>${device.serial_number}</strong><div class="meta">${building ? building.name : "без будівлі"} · ${device.device_type}</div></div><span class="meta">${device.status}</span>`;
    list.appendChild(item);
  });
}

async function refreshAlerts() {
  const alerts = await api("/api/alerts?only_open=true");
  const list = el("alert-list");
  list.innerHTML = "";
  if (!alerts.length) {
    list.innerHTML = `<li><span class="meta">Відкритих оповіщень немає</span></li>`;
    return;
  }
  alerts.forEach((alert) => {
    const item = document.createElement("li");
    item.innerHTML = `<div><strong>${alert.rule_type}</strong><div class="meta">${alert.message}</div></div><span class="meta">${alert.severity}</span>`;
    list.appendChild(item);
  });
}

function drawChart(points) {
  const canvas = el("chart");
  const ctx = canvas.getContext("2d");
  const width = canvas.clientWidth;
  const height = 260;
  canvas.width = width * devicePixelRatio;
  canvas.height = height * devicePixelRatio;
  ctx.scale(devicePixelRatio, devicePixelRatio);
  ctx.clearRect(0, 0, width, height);

  if (!points.length) {
    el("chart-hint").textContent = "Даних за обраний період немає.";
    return;
  }
  el("chart-hint").textContent = `Точок: ${points.length}`;

  const pad = 32;
  const max = Math.max(...points.map((p) => p.total_kwh), 1);
  const step = (width - pad * 2) / Math.max(points.length - 1, 1);

  ctx.strokeStyle = "#dbe4ef";
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i += 1) {
    const y = pad + ((height - pad * 2) / 4) * i;
    ctx.beginPath();
    ctx.moveTo(pad, y);
    ctx.lineTo(width - pad, y);
    ctx.stroke();
  }

  ctx.beginPath();
  points.forEach((point, index) => {
    const x = pad + step * index;
    const y = height - pad - (point.total_kwh / max) * (height - pad * 2);
    if (index === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.strokeStyle = "#0f766e";
  ctx.lineWidth = 2.5;
  ctx.stroke();

  ctx.fillStyle = "#0f766e";
  points.forEach((point, index) => {
    const x = pad + step * index;
    const y = height - pad - (point.total_kwh / max) * (height - pad * 2);
    ctx.beginPath();
    ctx.arc(x, y, 3, 0, Math.PI * 2);
    ctx.fill();
  });
}

async function renderChart(buildingId) {
  const report = await api(`/api/analytics/consumption?building_id=${buildingId}`);
  drawChart(report.points);
}

async function addBuilding(event) {
  event.preventDefault();
  await api("/api/buildings", {
    method: "POST",
    body: JSON.stringify({
      name: el("building-name").value,
      address: el("building-address").value,
      city: "Харків",
      area_m2: 0,
    }),
  });
  el("building-name").value = "";
  el("building-address").value = "";
  await refreshAll();
}

async function addDevice(event) {
  event.preventDefault();
  await api("/api/devices", {
    method: "POST",
    body: JSON.stringify({
      building_id: Number(el("device-building").value),
      serial_number: el("device-serial").value,
      device_type: "meter",
      unit: "kWh",
    }),
  });
  el("device-serial").value = "";
  await refreshDevices();
}

el("login-form").addEventListener("submit", login);
el("building-form").addEventListener("submit", addBuilding);
el("device-form").addEventListener("submit", addDevice);
el("chart-building").addEventListener("change", (event) => renderChart(event.target.value));

if (state.token) {
  el("login-card").classList.add("hidden");
  el("dashboard").classList.remove("hidden");
  setStatus("Авторизовано", true);
  refreshAll().catch(() => logout());
}
