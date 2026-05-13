/* Day 11. Filed - SEC filing readout front-end. */

(() => {
  'use strict';

  const CSRF_COOKIE = 'csrf_token';
  function getCookie(name) {
    return document.cookie.split(';').map(s => s.trim()).find(s => s.startsWith(name + '='))?.slice(name.length + 1);
  }
  function csrfHeaders(extra = {}) {
    return { 'X-CSRF-Token': getCookie(CSRF_COOKIE) || '', ...extra };
  }

  const $ = (id) => document.getElementById(id);

  // ---- Dateline date -----------------------------------------------
  (function setDateline() {
    const el = $('dateline-date');
    if (!el) return;
    const d = new Date();
    el.textContent = d.toLocaleDateString('en-GB', {
      weekday: 'long', day: 'numeric', month: 'long', year: 'numeric',
    });
  })();

  // ---- Submit -------------------------------------------------------
  let lastRunId = null;
  $('run-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const ticker = $('ticker-input').value.trim();
    if (!ticker) { $('run-status').textContent = 'Type a ticker or pick a sample.'; return; }
    submit({ ticker, form: $('form-select').value, skip_ai: $('skip-ai').checked });
  });

  document.querySelectorAll('[data-sample]').forEach(b => {
    b.addEventListener('click', () => {
      submit({ sample_id: b.dataset.sample, skip_ai: $('skip-ai').checked });
    });
  });

  async function submit(args) {
    const fd = new FormData();
    for (const [k, v] of Object.entries(args)) {
      if (v === true) fd.append(k, 'true');
      else if (v) fd.append(k, v);
    }
    const btn = $('run-btn'); btn.disabled = true;
    $('run-status').textContent = 'Reading filing...';
    try {
      const res = await fetch('/api/analyse', { method: 'POST', headers: csrfHeaders(), body: fd });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      lastRunId = data.run_id;
      render(data);
      const ai = (data.risk_brief && data.risk_brief.source) || 'fallback';
      const cost = (data.risk_brief && data.risk_brief.cost_usd) || 0;
      $('run-status').textContent = `Read in ${data.elapsed_ms} ms. AI: ${ai}` + (cost ? `, $${cost.toFixed(6)}` : '');
    } catch (err) {
      $('run-status').textContent = `Error: ${err.message}`;
    } finally {
      btn.disabled = false;
    }
  }

  // ---- Render -------------------------------------------------------
  function render(d) {
    $('empty-state').hidden = true;
    $('result').hidden = false;

    function fmtUSD(v, dp = 0) {
      if (v == null || !Number.isFinite(v)) return '-';
      const sign = v < 0 ? '-' : '';
      const abs = Math.abs(v);
      let s;
      if (abs >= 1e9) s = (abs / 1e9).toFixed(dp >= 1 ? dp : 1) + 'B';
      else if (abs >= 1e6) s = (abs / 1e6).toFixed(0) + 'M';
      else if (abs >= 1e3) s = (abs / 1e3).toFixed(0) + 'k';
      else s = abs.toFixed(dp);
      return sign + '$' + s;
    }
    function fmtUSDFull(v) {
      if (v == null || !Number.isFinite(v)) return '-';
      const sign = v < 0 ? '-' : '';
      return sign + '$' + Math.abs(v).toLocaleString('en-US', { maximumFractionDigits: 0 });
    }
    function fmtPct(v, dp = 1) {
      if (v == null || !Number.isFinite(v)) return '-';
      return (v * 100).toFixed(dp) + '%';
    }
    function fmtNum(v, dp = 2) {
      if (v == null || !Number.isFinite(v)) return '-';
      return v.toFixed(dp);
    }

    const company = d.company_name || d.ticker || 'Filing';
    const fy = d.fiscal_year ? `FY${d.fiscal_year}` : '';
    const filed = d.filing && d.filing.filing_date ? `Filed ${d.filing.filing_date}` : '';
    $('story-eyebrow').textContent = (d.source === 'sample' ? 'Bundled sample' : 'Live from EDGAR') + (d.form ? '. ' + d.form : '');
    $('story-headline').textContent = company;
    $('story-byline').textContent = [fy, filed, d.cik ? 'CIK ' + d.cik : '', d.ticker].filter(Boolean).join(' · ');

    // Hero KPI frieze
    const years = (d.readout && d.readout.history && d.readout.history.years) || [];
    const ratios = (d.readout && d.readout.ratios) || [];
    const yoy = (d.readout && d.readout.yoy_growth) || {};
    const latest = years[0] || {};
    const latestR = ratios[0] || {};
    $('kpi-revenue').textContent = fmtUSD(latest.revenue);
    setYoY('kpi-revenue-yoy', yoy.revenue);
    $('kpi-net-income').textContent = fmtUSD(latest.net_income);
    setYoY('kpi-net-income-yoy', yoy.net_income);
    $('kpi-ocf').textContent = fmtUSD(latest.operating_cash_flow);
    setYoY('kpi-ocf-yoy', yoy.operating_cash_flow);
    const fcf = (latest.operating_cash_flow != null && latest.capex != null)
      ? latest.operating_cash_flow - latest.capex : null;
    $('kpi-fcf').textContent = fmtUSD(fcf);
    $('kpi-fcf-margin').textContent = latestR.fcf_margin != null ? `FCF margin ${fmtPct(latestR.fcf_margin)}` : '';
    $('kpi-net-margin').textContent = fmtPct(latestR.net_margin);
    $('kpi-roe').textContent = latestR.return_on_equity != null ? `ROE ${fmtPct(latestR.return_on_equity)}` : '';
    const risks = (d.risk_brief && d.risk_brief.risks) || [];
    $('kpi-risks').textContent = String(risks.length);
    $('kpi-risk-source').textContent = d.risk_brief && d.risk_brief.source === 'deepseek' ? 'DeepSeek V4' : 'Deterministic';

    function setYoY(id, v) {
      const el = $(id);
      if (v == null || !Number.isFinite(v)) { el.textContent = ''; el.className = 'frieze-sub'; return; }
      const sign = v >= 0 ? '+' : '';
      el.textContent = `${sign}${(v * 100).toFixed(1)}% YoY`;
      el.className = 'frieze-sub ' + (v > 0.001 ? 'up' : v < -0.001 ? 'down' : '');
    }

    // Warnings
    const w = d.warnings || [];
    if (w.length) {
      $('warnings-card').hidden = false;
      $('warnings-list').innerHTML = w.map(x => `<li>${escapeHtml(x)}</li>`).join('');
    } else {
      $('warnings-card').hidden = true;
    }

    // AI risk briefing
    const rb = d.risk_brief || {};
    $('ai-summary').textContent = rb.summary || '';
    $('ai-rankings').innerHTML = (rb.risks || []).map(r => {
      const sev = String(r.severity || 'medium').toLowerCase();
      const rankCls = sev === 'critical' ? 'crit' : sev === 'high' ? 'high' : 'med';
      return `
        <li>
          <div class="risk-rank ${rankCls}">${r.rank || ''}</div>
          <div class="risk-body">
            <h4 class="risk-title">${escapeHtml(r.title || '')}</h4>
            <p class="risk-sub">
              <span>${escapeHtml(sev)}</span>
              <span> &middot; </span>
              <span class="topic">${escapeHtml(String(r.topic || '').replace(/_/g, ' '))}</span>
            </p>
            <p class="risk-summary">${escapeHtml(r.summary || '')}</p>
            <p class="risk-citation">"${escapeHtml(r.citation || '')}"</p>
          </div>
          <div class="risk-meta">
            <div class="risk-bar">
              <span class="risk-bar-lab">Materiality ${r.materiality || 0}</span>
              <span class="risk-bar-track"><span class="risk-bar-fill red" style="width:${(r.materiality || 0)}%"></span></span>
            </div>
            <div class="risk-bar">
              <span class="risk-bar-lab">Specificity ${r.specificity || 0}</span>
              <span class="risk-bar-track"><span class="risk-bar-fill" style="width:${(r.specificity || 0)}%"></span></span>
            </div>
          </div>
        </li>
      `;
    }).join('');
    const meta = [
      rb.source ? `Source ${rb.source}` : '',
      rb.model ? `Model ${rb.model}` : '',
      rb.latency_ms ? `${rb.latency_ms} ms` : '',
      rb.cost_usd != null ? `$${rb.cost_usd.toFixed(6)}` : '',
      rb.citation_match_count != null ? `${rb.citation_match_count}/${(rb.risks || []).length} citations matched in source text` : '',
    ].filter(Boolean).join(' · ');
    $('ai-meta').textContent = meta;

    // Financial tables
    const fyLabels = years.map(y => String(y.fiscal_year || ''));
    fillFyHeader('income-fy-row', fyLabels);
    fillFyHeader('balance-fy-row', fyLabels);
    fillFyHeader('cash-fy-row', fyLabels);
    fillFyHeader('ratios-fy-row', fyLabels);
    $('income-fy-band').textContent = fyLabels.length ? `${fyLabels[fyLabels.length - 1]}-${fyLabels[0]}` : '';
    $('balance-fy-band').textContent = $('income-fy-band').textContent;
    $('cash-fy-band').textContent = $('income-fy-band').textContent;
    $('ratios-fy-band').textContent = $('income-fy-band').textContent;

    const incomeRows = [
      ['Revenue', 'revenue'], ['Cost of revenue', 'cost_of_revenue'],
      ['Gross profit', 'gross_profit'], ['Operating expenses', 'operating_expenses'],
      ['Operating income', 'operating_income'], ['Net income', 'net_income'],
      ['EPS basic', 'eps_basic', 'usd_dec'], ['EPS diluted', 'eps_diluted', 'usd_dec'],
    ];
    fillTable('income-tbody', years, incomeRows, fmtUSDFull);
    const balanceRows = [
      ['Total assets', 'total_assets'], ['Current assets', 'current_assets'],
      ['Cash', 'cash'], ['Total liabilities', 'total_liabilities'],
      ['Current liabilities', 'current_liabilities'], ['Long-term debt', 'long_term_debt'],
      ['Equity', 'equity'],
    ];
    fillTable('balance-tbody', years, balanceRows, fmtUSDFull);
    const cashRows = [
      ['Operating cash flow', 'operating_cash_flow'],
      ['Investing cash flow', 'investing_cash_flow'],
      ['Financing cash flow', 'financing_cash_flow'],
      ['Capital expenditure', 'capex'],
    ];
    fillTable('cash-tbody', years, cashRows, fmtUSDFull);
    // Append computed FCF row
    const fcfTbody = $('cash-tbody');
    const fcfTr = document.createElement('tr');
    const fcfTd = document.createElement('td'); fcfTd.textContent = 'Free cash flow (OCF - CapEx)'; fcfTr.appendChild(fcfTd);
    years.forEach(y => {
      const td = document.createElement('td'); td.className = 'num';
      const v = (y.operating_cash_flow != null && y.capex != null) ? y.operating_cash_flow - y.capex : null;
      td.textContent = fmtUSDFull(v);
      if (v != null && v < 0) td.classList.add('neg');
      fcfTr.appendChild(td);
    });
    fcfTbody.appendChild(fcfTr);

    // Ratios table
    const ratioDefs = [
      ['Gross margin', 'gross_margin', 'pct'],
      ['Operating margin', 'operating_margin', 'pct'],
      ['Net margin', 'net_margin', 'pct'],
      ['Return on equity', 'return_on_equity', 'pct'],
      ['Return on assets', 'return_on_assets', 'pct'],
      ['Current ratio', 'current_ratio', 'num'],
      ['Cash ratio', 'cash_ratio', 'num'],
      ['Debt to equity', 'debt_to_equity', 'num'],
      ['LT debt / total assets', 'long_term_debt_to_assets', 'pct'],
      ['Free cash flow', 'free_cash_flow', 'usd'],
      ['FCF margin', 'fcf_margin', 'pct'],
      ['OCF / net income', 'ocf_to_net_income', 'num'],
    ];
    const ratioTbody = $('ratios-tbody');
    ratioTbody.innerHTML = '';
    ratioDefs.forEach(([label, key, kind]) => {
      const tr = document.createElement('tr');
      const labTd = document.createElement('td'); labTd.textContent = label; tr.appendChild(labTd);
      ratios.forEach(r => {
        const td = document.createElement('td'); td.className = 'num';
        const v = r[key];
        if (v == null || !Number.isFinite(v)) {
          td.textContent = '-';
        } else if (kind === 'pct') {
          td.textContent = fmtPct(v);
        } else if (kind === 'usd') {
          td.textContent = fmtUSDFull(v);
        } else {
          td.textContent = fmtNum(v);
        }
        tr.appendChild(td);
      });
      ratioTbody.appendChild(tr);
    });

    // Verbatim risk paragraphs
    const verb = $('risk-verbatim');
    const paragraphs = (d.risk_factors && d.risk_factors.paragraphs) || [];
    verb.innerHTML = paragraphs.slice(0, 50).map(p => `
      <li><b>${escapeHtml(p.lead_sentence)}</b><span>${escapeHtml(p.body.slice(0, 400))}${p.body.length > 400 ? '...' : ''}</span></li>
    `).join('');
    $('risk-filter').oninput = (e) => {
      const q = e.target.value.toLowerCase().trim();
      Array.from(verb.children).forEach(li => {
        const text = li.textContent.toLowerCase();
        li.classList.toggle('hidden', q && !text.includes(q));
      });
    };

    // Reset download links
    ['dl-xlsx', 'dl-fincsv', 'dl-ratcsv', 'dl-rkscsv'].forEach(id => {
      const a = $(id); a.hidden = true; a.removeAttribute('href');
    });
  }

  function fillFyHeader(id, fyLabels) {
    const tr = $(id);
    tr.innerHTML = '';
    const blank = document.createElement('th'); blank.textContent = ''; tr.appendChild(blank);
    fyLabels.forEach(y => {
      const th = document.createElement('th'); th.className = 'num'; th.textContent = y;
      tr.appendChild(th);
    });
  }

  function fillTable(tbodyId, years, rows, fmt) {
    const tbody = $(tbodyId); tbody.innerHTML = '';
    rows.forEach(([label, key]) => {
      const tr = document.createElement('tr');
      const labTd = document.createElement('td'); labTd.textContent = label; tr.appendChild(labTd);
      years.forEach(y => {
        const td = document.createElement('td'); td.className = 'num';
        const v = y[key];
        td.textContent = fmt(v);
        if (v != null && v < 0) td.classList.add('neg');
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
  }

  // ---- Export -------------------------------------------------------
  $('export-btn').addEventListener('click', async () => {
    if (!lastRunId) { $('run-status').textContent = 'Read a filing first.'; return; }
    const btn = $('export-btn'); btn.disabled = true;
    try {
      const fd = new FormData(); fd.append('run_id', lastRunId);
      const res = await fetch('/api/export', { method: 'POST', headers: csrfHeaders(), body: fd });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      setDl($('dl-xlsx'), data.xlsx, 'Workbook');
      setDl($('dl-fincsv'), data.financials_csv, 'Financials');
      setDl($('dl-ratcsv'), data.ratios_csv, 'Ratios');
      setDl($('dl-rkscsv'), data.risks_csv, 'Risks');
    } catch (err) {
      $('run-status').textContent = `Export error: ${err.message}`;
    } finally {
      btn.disabled = false;
    }
  });
  function setDl(a, fname, label) {
    if (!fname) { a.hidden = true; return; }
    a.hidden = false;
    a.href = `/api/download/${encodeURIComponent(fname)}`;
    a.textContent = label;
    a.download = fname;
  }

  function escapeHtml(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    }[c]));
  }
})();
