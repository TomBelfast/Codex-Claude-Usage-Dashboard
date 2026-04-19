import re

with open("dashboard.orig.html", "r", encoding="utf-8") as f:
    orig = f.read()

# 1. Update the CSS Themes
css_themes = """
  [data-theme="neo-matrix"] {
    --base: #0a0e12;
    --card: #0d1218;
    --card-h: #11171f;
    --border: rgba(255,255,255,0.03);
    --border-s: rgba(0,0,0,0.5);
    /* Neumorphic soft shadows */
    --b-shadow: 4px 4px 10px rgba(0,0,0,0.8), -3px -3px 8px rgba(255,255,255,0.02);
    --b-shadow-inner: inset 3px 3px 6px rgba(0,0,0,0.7), inset -2px -2px 5px rgba(255,255,255,0.03);
  }
  [data-theme="holo-glass"] {
    --base: #0f111a;
    --card: rgba(255,255,255,0.02);
    --card-h: rgba(255,255,255,0.04);
    --border: rgba(255,255,255,0.1);
    --border-s: rgba(255,255,255,0.05);
    /* Glassmorphism */
    --backdrop-blur: blur(16px);
    --b-shadow: 0 8px 32px 0 rgba(0,0,0,0.5);
  }
  [data-theme="cyber-depth"] {
    --base: #080a0c;
    --card: #10141a;
    --card-h: #141920;
    --border: rgba(6,182,212,0.3);
    --border-s: rgba(168,85,247,0.3);
    /* Sharp isometric 3D */
    --b-shadow: 6px 6px 0px rgba(6,182,212,0.1);
    --hover-translate: translate(-4px, -4px);
    --hover-shadow: 10px 10px 0px rgba(6,182,212,0.2);
  }

  /* Theme Switcher */
  .theme-select {
    background: var(--card);
    color: var(--t2);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 6px 12px;
    font-family: var(--mono);
    font-size: 11px;
    cursor: pointer;
    outline: none;
    transition: all 0.2s;
  }
  .theme-select:hover {
    border-color: var(--t3);
  }
"""

orig = orig.replace("  --body: 'DM Sans','Helvetica Neue',sans-serif;\n}", "  --body: 'DM Sans','Helvetica Neue',sans-serif;\n}\n" + css_themes)

orig = orig.replace(
    ".s-card{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:18px 20px;\n  transition:background .2s;min-width:0}",
    ".s-card{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:18px 20px;\n  transition:all .3s ease;min-width:0;box-shadow:var(--b-shadow, none);backdrop-filter:var(--backdrop-blur, none);}"
)

orig = orig.replace(
    ".a-card{background:var(--card);border:1px solid var(--border);border-radius:12px;overflow:hidden;\n  min-width:0;transition:all .2s}",
    ".a-card{background:var(--card);border:1px solid var(--border);border-radius:12px;overflow:hidden;\n  min-width:0;transition:all .3s ease;box-shadow:var(--b-shadow, none);backdrop-filter:var(--backdrop-blur, none);}"
)

# Apply cyber depth transformation on hover properly
orig = orig.replace(
    ".a-card:hover{background:var(--card-h)}",
    ".a-card:hover{background:var(--card-h);transform:var(--hover-translate, none);box-shadow:var(--hover-shadow, var(--b-shadow, none));}"
)

header_right_old = """    <div class="hdr-right">
      <div class="status-dots" id="statusDots"></div>
      <div style="display:flex;align-items:center;gap:10px">
        <span class="last-ts" id="lastTs"></span>
        <button class="refresh-btn" id="refreshBtn" onclick="manualRefresh()">
          <span class="icon">&#x21BB;</span>
        </button>
      </div>
    </div>"""

header_right_new = """    <div class="hdr-right">
      <div class="status-dots" id="statusDots"></div>
      <div style="display:flex;align-items:center;gap:10px">
        <select id="themeSelector" onchange="changeTheme(this.value)" class="theme-select">
          <option value="classic">Classic Theme</option>
          <option value="neo-matrix">Neo-Matrix</option>
          <option value="holo-glass">Holo-Glass</option>
          <option value="cyber-depth">Cyber-Depth</option>
        </select>
        <span class="last-ts" id="lastTs"></span>
        <button class="refresh-btn" id="refreshBtn" onclick="manualRefresh()">
          <span class="icon">&#x21BB;</span>
        </button>
      </div>
    </div>"""

orig = orig.replace(header_right_old, header_right_new)

js_theme_logic = """
// Setup theme
function changeTheme(theme) {
  document.documentElement.setAttribute('data-theme', theme);
  localStorage.setItem('dashboard-theme', theme);
}
const savedTheme = localStorage.getItem('dashboard-theme') || 'classic';
setTimeout(() => {
  document.getElementById('themeSelector').value = savedTheme;
  changeTheme(savedTheme);
}, 100);

"""

orig = orig.replace("let state = null;", js_theme_logic + "let state = null;")

orig = re.sub(r'const AGENTS = \[.*?\];', '', orig)

# Change rendering logic to use state.accounts array
render_old = """function render() {
  if (!state) return;

  // Check if any agent has data
  const agents = AGENTS.map(id => state[id]).filter(Boolean);
  const hasAny = agents.some(a => a.status === 'ok' || a.status === 'stale');

  // Status dots in header
  document.getElementById('statusDots').innerHTML = AGENTS.map(id => {
    const a = state[id];
    if (!a) return '';
    return `<div class="status-dot">${dotHtml(id, a.status, 'sm')}<span>${NAMES[id]}</span></div>`;
  }).join('');

  // Last refresh timestamp
  document.getElementById('lastTs').textContent = fmtTime(state.last_fetch);

  // Footer
  document.getElementById('footerInfo').textContent =
    `Agent Stats v0.1 \\u00B7 ${new Date().toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'})}`;
  const okCount = agents.filter(a => a.status === 'ok').length;
  document.getElementById('footerStatus').textContent = okCount > 0 ? `\\u25CF ${okCount}/${AGENTS.length} connected` : '\\u25CB disconnected';
  document.getElementById('footerStatus').style.color = okCount > 0 ? '#22c55e' : '#6b7280';

  // Compute summary values
  const sessionVals = [], weeklyVals = [];
  AGENTS.forEach(id => {
    const a = state[id];
    if (!a || a.status === 'offline' || a.status === 'error') return;
    if (a.session) sessionVals.push(a.session.usage_pct || 0);
    if (a.weekly) weeklyVals.push(a.weekly.usage_pct || 0);
  });
  const avg = arr => arr.length ? Math.round(arr.reduce((s, v) => s + v, 0) / arr.length) : 0;
  const sessionAvg = avg(sessionVals);
  const weeklyAvg = avg(weeklyVals);
  const health = 100 - weeklyAvg;
  const activeCount = agents.filter(a => a.status !== 'offline' && a.status !== 'error').length;

  let html = '';

  // Setup banner when no agents connected
  if (!hasAny) {
    html += renderSetup();
  }

  const anim = firstRender ? 'fade-in' : '';

  // Summary cards (always shown)
  html += `<div class="summary-grid ${anim} d2">`;
  html += summaryCard('Session Avg', sessionAvg, '%', 'Across all agents', statusFromPct(sessionAvg));
  html += summaryCard('Weekly Avg', weeklyAvg, '%', '7-day rolling', statusFromPct(weeklyAvg));
  html += summaryCard('Health', health, '%', 'System headroom', statusFromPct(100 - health));
  html += summaryCard('Active', activeCount, `/ ${AGENTS.length}`, 'Agents connected', null);
  html += `</div>`;

  // Agent cards (always shown)
  html += `<div class="agents-grid ${anim} d4">`;
  AGENTS.forEach(id => { html += agentCard(id, state[id] || {status:'offline',error:'No data yet'}); });
  html += `</div>`;

  // Chart (Codex daily breakdown)
  const codex = state.codex;
  if (codex && codex.daily_breakdown && codex.daily_breakdown.length > 0) {
    html += `<div class="${anim} d5">${renderChart(codex.daily_breakdown)}</div>`;
  }

  document.getElementById('content').innerHTML = html;
  bindChartEvents();
  firstRender = false;
}"""

render_new = """function render() {
  if (!state) return;

  const accounts = state.accounts || [];
  const hasAny = accounts.some(a => a.status === 'ok' || a.status === 'stale');

  // Status dots in header
  document.getElementById('statusDots').innerHTML = accounts.map(a => 
      `<div class="status-dot">${dotHtml(a.provider || a.id, a.status, 'sm')}<span>${a.label.toUpperCase()}</span></div>`
  ).join('');

  // Last refresh timestamp
  document.getElementById('lastTs').textContent = fmtTime(state.last_fetch);

  // Footer
  document.getElementById('footerInfo').textContent =
    `Agent Stats v0.1 \\u00B7 ${new Date().toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'})}`;
  const okCount = accounts.filter(a => a.status === 'ok').length;
  document.getElementById('footerStatus').textContent = okCount > 0 ? `\\u25CF ${okCount}/${accounts.length} connected` : '\\u25CB disconnected';
  document.getElementById('footerStatus').style.color = okCount > 0 ? '#22c55e' : '#6b7280';

  // Compute summary values
  const sessionVals = [], weeklyVals = [];
  accounts.forEach(a => {
    if (a.status === 'offline' || a.status === 'error') return;
    if (a.session && a.session.usage_pct != null) sessionVals.push(a.session.usage_pct);
    if (a.weekly && a.weekly.usage_pct != null) weeklyVals.push(a.weekly.usage_pct);
  });
  const avg = arr => arr.length ? Math.round(arr.reduce((s, v) => s + v, 0) / arr.length) : 0;
  const sessionAvg = avg(sessionVals);
  const weeklyAvg = avg(weeklyVals);
  const health = 100 - weeklyAvg;
  const activeCount = accounts.filter(a => a.status !== 'offline' && a.status !== 'error').length;

  let html = '';

  // Setup banner when no agents connected
  if (!hasAny) {
    html += renderSetup();
  }

  const anim = firstRender ? 'fade-in' : '';

  // Summary cards (always shown)
  html += `<div class="summary-grid ${anim} d2">`;
  html += summaryCard('Session Avg', sessionAvg, '%', 'Across all agents', statusFromPct(sessionAvg));
  html += summaryCard('Weekly Avg', weeklyAvg, '%', '7-day rolling', statusFromPct(weeklyAvg));
  html += summaryCard('Health', health, '%', 'System headroom', statusFromPct(100 - health));
  html += summaryCard('Active', activeCount, `/ ${accounts.length}`, 'Agents connected', null);
  html += `</div>`;

  // Agent cards Section (replaces old agents-grid, now dynamic)
  html += `<div class="agents-grid ${anim} d4">`;
  accounts.forEach(a => { html += agentCard(a); });
  html += `</div>`;

  // Upcoming Recovery Cycles Section
  const nextResets = accounts
      .filter(a => a.session && (a.session.reset_at || a.session.remaining_seconds != null))
      .map(a => ({ 
          label: a.label, 
          sec: remainingSec(a.session)
      }))
      .sort((a,b) => (a.sec || 0) - (b.sec || 0));
  
  if (nextResets.length > 0) {
      html += `<div class="${anim} d5" style="margin-bottom:20px;background:var(--card);border:1px solid var(--border);border-radius:12px;padding:20px 24px;">`;
      html += `<div style="font-weight:600;font-size:14px;border-bottom:1px solid var(--border-s);padding-bottom:12px;margin-bottom:12px;color:var(--t2);">⏰ NEXT RESETS</div>`;
      html += `<div style="display:grid;grid-template-columns:repeat(auto-fit, minmax(200px, 1fr));gap:12px;">`;
      nextResets.forEach(r => {
          const isReady = !r.sec || r.sec <= 0;
          const statusClr = isReady ? 'var(--ok)' : 'var(--warn)';
          const timeText = isReady ? 'Ready' : fmtReset(r.sec);
          html += `<div style="display:flex;justify-content:space-between;font-family:var(--mono);font-size:12px;">
                      <span style="color:var(--t1)">${esc(r.label).toUpperCase()}</span>
                      <span style="color:${statusClr}">${esc(timeText)}</span>
                   </div>`;
      });
      html += `</div></div>`;
  }

  // Chart
  const codex = accounts.find(a => a.provider === 'codex' || a.id === 'codex');
  if (codex && codex.extra && codex.extra.daily_breakdown && codex.extra.daily_breakdown.length > 0) {
    html += `<div class="${anim} d6">${renderChart(codex.extra.daily_breakdown)}</div>`;
  }

  document.getElementById('content').innerHTML = html;
  bindChartEvents();
  firstRender = false;
}"""

orig = orig.replace(render_old, render_new)

# Modify agentCard definition
agent_old = """function agentCard(id, data) {
  if (!data) return '';
  const c = COLORS[id];
  const isErr = data.status === 'error' || data.status === 'offline';
  const isStale = data.status === 'stale';"""

agent_new = """function agentCard(a) {
  if (!a) return '';
  const id = a.provider || a.id || 'codex';
  const c = COLORS[id] || COLORS['codex'];
  const isErr = a.status === 'error' || a.status === 'offline';
  const isStale = a.status === 'stale';
  
  const displayName = (a.label || NAMES[id]).toUpperCase() + ' TEAM';
"""
orig = orig.replace(agent_old, agent_new)

# Substrings to replace inside agentCard:
orig = orig.replace("const cls = isErr ? ' offline' : '';", "const cls = isErr ? ' offline' : '';\n  const data = a;")

header_render_old = """      <div class="a-header">
        <div class="a-name">
          ${dotHtml(id, data.status, 'md')}
          <span class="a-name-text">${NAMES[id]}</span>
          <span style="font-family:var(--mono);font-size:12px;color:${statusClr}">${statusIcon}</span>
        </div>
        <span class="a-badge" style="color:${c.solid};background:${c.muted}">${plan}</span>
      </div>"""

header_render_new = """      <div class="a-header" style="padding: 12px 16px 8px;">
        <div class="a-name">
          ${dotHtml(id, data.status, 'md')}
          <span class="a-name-text" style="font-size: 14px;">${displayName}</span>
          <span style="font-family:var(--mono);font-size:12px;color:${statusClr}">${statusIcon}</span>
        </div>
        <span class="a-badge" style="color:${c.solid};background:${c.muted}">${plan}</span>
      </div>"""
orig = orig.replace(header_render_old, header_render_new)

orig = orig.replace(".a-body{padding:0 20px 8px}", ".a-body{padding:0 16px 8px}")
orig = orig.replace(".a-footer{padding:10px 20px 14px;border-top:1px solid var(--border-s)", ".a-footer{padding:8px 16px 10px;border-top:1px solid var(--border-s)")

with open("dashboard.html", "w", encoding="utf-8") as f:
    f.write(orig)
