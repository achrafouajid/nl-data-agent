/**
 * Unified NL Data Agent - Frontend Controller
 */

document.addEventListener('DOMContentLoaded', () => {
  // ---------------------------------------------------------------------------
  // State & Settings
  // ---------------------------------------------------------------------------
  let apiBaseUrl = localStorage.getItem('nl_agent_base_url') || '';
  let apiKey = localStorage.getItem('nl_agent_api_key') || '';

  const elements = {
    // Status
    apiStatusChip: document.getElementById('api-status-chip'),
    dbStatusChip: document.getElementById('db-status-chip'),
    providerChip: document.getElementById('provider-chip'),
    seedBtn: document.getElementById('seed-btn'),
    settingsBtn: document.getElementById('settings-btn'),

    // Query Form
    askForm: document.getElementById('ask-form'),
    questionInput: document.getElementById('question-input'),
    askSubmitBtn: document.getElementById('ask-submit-btn'),
    promptChips: document.querySelectorAll('.prompt-chip'),

    // Result Card
    resultCard: document.getElementById('result-card'),
    resRouteBadge: document.getElementById('res-route-badge'),
    resValBadge: document.getElementById('res-val-badge'),
    resLatency: document.getElementById('res-latency'),
    resCachedGroup: document.getElementById('res-cached-group'),
    
    // Tabs
    tabBtns: document.querySelectorAll('.tab-btn'),
    tabPanes: document.querySelectorAll('.tab-pane'),
    answerContainer: document.getElementById('answer-container'),
    valErrorBanner: document.getElementById('val-error-banner'),
    sqlCodeWrapper: document.getElementById('sql-code-wrapper'),
    sqlCodeDisplay: document.getElementById('sql-code-display'),
    copySqlBtn: document.getElementById('copy-sql-btn'),
    sqlRowCount: document.getElementById('sql-row-count'),
    sqlDataTableWrapper: document.getElementById('sql-data-table-wrapper'),
    ragArticlesContainer: document.getElementById('rag-articles-container'),
    rawJsonDisplay: document.getElementById('raw-json-display'),

    // Demo Suite
    runDemoBtn: document.getElementById('run-demo-btn'),
    demoResultsGrid: document.getElementById('demo-results-grid'),

    // Audit Log
    auditLimitSelect: document.getElementById('audit-limit-select'),
    refreshAuditBtn: document.getElementById('refresh-audit-btn'),
    auditTableWrapper: document.getElementById('audit-table-wrapper'),

    // Modal
    settingsModal: document.getElementById('settings-modal'),
    apiBaseUrlInput: document.getElementById('api-base-url'),
    apiKeyInput: document.getElementById('api-key-input'),
    saveSettingsBtn: document.getElementById('save-settings-btn'),
    closeModalBtns: document.querySelectorAll('.close-modal-btn'),
  };

  // Set default settings input values
  elements.apiBaseUrlInput.value = apiBaseUrl;
  elements.apiKeyInput.value = apiKey;

  // ---------------------------------------------------------------------------
  // API Fetch Helper
  // ---------------------------------------------------------------------------
  async function fetchAPI(endpoint, options = {}) {
    let baseUrl = apiBaseUrl.trim();
    if (!baseUrl) {
      baseUrl = window.location.origin;
    }
    // Remove trailing slash
    baseUrl = baseUrl.replace(/\/$/, '');

    const url = `${baseUrl}${endpoint}`;

    const headers = {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    };

    if (apiKey.trim()) {
      headers['X-API-Key'] = apiKey.trim();
    }

    const response = await fetch(url, {
      ...options,
      headers,
    });

    if (!response.ok) {
      let errDetail = response.statusText;
      try {
        const errJson = await response.json();
        if (errJson.detail) errDetail = errJson.detail;
      } catch (e) {}
      throw new Error(`API Error [${response.status}]: ${errDetail}`);
    }

    return response.json();
  }

  // ---------------------------------------------------------------------------
  // System Health Checker
  // ---------------------------------------------------------------------------
  async function checkHealth() {
    try {
      const rootData = await fetchAPI('/');
      const healthData = await fetchAPI('/health');

      // Update API status
      elements.apiStatusChip.innerHTML = `
        <span class="dot pulse green"></span>
        <span class="status-text">API Online</span>
      `;

      // Update DB status
      const dbOk = healthData.status === 'healthy' || healthData.database === 'ok';
      elements.dbStatusChip.querySelector('.val').textContent = dbOk ? 'Online' : 'Degraded';
      elements.dbStatusChip.querySelector('.val').style.color = dbOk ? 'var(--status-green)' : 'var(--status-red)';

      // Update Provider
      elements.providerChip.querySelector('.val').textContent = rootData.llm_provider || 'Groq';
    } catch (err) {
      console.warn('Health check failed:', err);
      elements.apiStatusChip.innerHTML = `
        <span class="dot red"></span>
        <span class="status-text">Disconnected</span>
      `;
      elements.dbStatusChip.querySelector('.val').textContent = 'Unreachable';
      elements.dbStatusChip.querySelector('.val').style.color = 'var(--status-red)';
      elements.providerChip.querySelector('.val').textContent = '--';
    }
  }

  // ---------------------------------------------------------------------------
  // Ask Question Handler
  // ---------------------------------------------------------------------------
  elements.askForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const question = elements.questionInput.value.trim();
    if (!question) return;

    // Loading State
    elements.askSubmitBtn.disabled = true;
    elements.askSubmitBtn.querySelector('.btn-text').textContent = 'Analyzing & Executing...';
    
    elements.resultCard.classList.remove('hidden');
    elements.answerContainer.innerHTML = '<div class="loading-spinner">Querying SLM Router and backends...</div>';

    try {
      const startTime = Date.now();
      const res = await fetchAPI('/ask', {
        method: 'POST',
        body: JSON.stringify({ question }),
      });

      renderQueryResult(res);
      fetchAuditLogs(); // Refresh audit table
    } catch (err) {
      elements.answerContainer.innerHTML = `
        <div class="validation-banner error">
          ❌ <strong>Failed to process query:</strong> ${err.message}
        </div>
      `;
    } finally {
      elements.askSubmitBtn.disabled = false;
      elements.askSubmitBtn.querySelector('.btn-text').textContent = 'Execute Query';
    }
  });

  // Render Result Payload
  function renderQueryResult(res) {
    // 1. Meta badges
    elements.resRouteBadge.textContent = res.route_chosen || 'N/A';
    elements.resRouteBadge.className = 'badge route-badge ' + getRouteBadgeClass(res.route_chosen);

    if (res.sql_validation_passed === true) {
      elements.resValBadge.textContent = '✅ AST Validated';
      elements.resValBadge.className = 'badge badge-success';
    } else if (res.sql_validation_passed === false) {
      elements.resValBadge.textContent = '❌ AST Rejected (Blocked)';
      elements.resValBadge.className = 'badge badge-danger';
    } else {
      elements.resValBadge.textContent = 'N/A (RAG Route)';
      elements.resValBadge.className = 'badge badge-info';
    }

    elements.resLatency.textContent = `${res.execution_time_ms} ms`;
    
    if (res.cached) {
      elements.resCachedGroup.classList.remove('hidden');
    } else {
      elements.resCachedGroup.classList.add('hidden');
    }

    // 2. Answer tab
    const answerMarkdown = res.answer || 'No answer generated.';
    elements.answerContainer.innerHTML = typeof marked !== 'undefined' ? marked.parse(answerMarkdown) : answerMarkdown;

    // 3. SQL Tab
    if (res.validation_error) {
      elements.valErrorBanner.classList.remove('hidden');
      elements.valErrorBanner.className = 'validation-banner error';
      elements.valErrorBanner.innerHTML = `🛡️ <strong>Security Guardrail Violation:</strong> ${res.validation_error}`;
    } else {
      elements.valErrorBanner.classList.add('hidden');
    }

    if (res.generated_sql) {
      elements.sqlCodeWrapper.classList.remove('hidden');
      elements.sqlCodeDisplay.textContent = res.generated_sql;
    } else {
      elements.sqlCodeWrapper.classList.add('hidden');
    }

    if (res.sql_results && Array.isArray(res.sql_results) && res.sql_results.length > 0) {
      elements.sqlRowCount.textContent = res.sql_results.length;
      elements.sqlDataTableWrapper.innerHTML = renderTable(res.sql_results);
    } else {
      elements.sqlRowCount.textContent = '0';
      elements.sqlDataTableWrapper.innerHTML = '<p class="empty-msg">No SQL rows returned.</p>';
    }

    // 4. RAG Tab
    if (res.rag_articles && Array.isArray(res.rag_articles) && res.rag_articles.length > 0) {
      elements.ragArticlesContainer.innerHTML = res.rag_articles.map(art => `
        <div class="rag-card">
          <div class="rag-card-header">
            <span class="rag-card-title">${escapeHTML(art.title || art.id || 'KB Article')}</span>
            <span class="badge badge-purple">Score: ${(art.similarity || art.score || 0).toFixed(3)}</span>
          </div>
          <div class="rag-card-body">${escapeHTML(art.content || art.body || art.text || '')}</div>
        </div>
      `).join('');
    } else {
      elements.ragArticlesContainer.innerHTML = '<p class="empty-msg">No RAG articles retrieved for this question.</p>';
    }

    // 5. Raw JSON Tab
    elements.rawJsonDisplay.textContent = JSON.stringify(res, null, 2);
  }

  // Helper for Route Badge CSS
  function getRouteBadgeClass(route) {
    switch (route) {
      case 'structured': return 'badge-info';
      case 'unstructured': return 'badge-purple';
      case 'both': return 'badge-success';
      default: return 'badge-warning';
    }
  }

  // Render Array of Objects as HTML Table
  function renderTable(data) {
    if (!data || data.length === 0) return '<p class="empty-msg">No data available.</p>';
    const keys = Object.keys(data[0]);

    return `
      <table>
        <thead>
          <tr>
            ${keys.map(k => `<th>${escapeHTML(k)}</th>`).join('')}
          </tr>
        </thead>
        <tbody>
          ${data.map(row => `
            <tr>
              ${keys.map(k => `<td>${escapeHTML(String(row[k] ?? ''))}</td>`).join('')}
            </tr>
          `).join('')}
        </tbody>
      </table>
    `;
  }

  // ---------------------------------------------------------------------------
  // Quick Prompt Chips
  // ---------------------------------------------------------------------------
  elements.promptChips.forEach(chip => {
    chip.addEventListener('click', () => {
      const q = chip.getAttribute('data-question');
      elements.questionInput.value = q;
      elements.askForm.dispatchEvent(new Event('submit'));
    });
  });

  // Tab Switcher
  elements.tabBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const tabId = btn.getAttribute('data-tab');
      elements.tabBtns.forEach(b => b.classList.remove('active'));
      elements.tabPanes.forEach(p => p.classList.remove('active'));

      btn.classList.add('active');
      document.getElementById(tabId).classList.add('active');
    });
  });

  // Copy SQL Button
  elements.copySqlBtn.addEventListener('click', () => {
    const code = elements.sqlCodeDisplay.textContent;
    navigator.clipboard.writeText(code);
    elements.copySqlBtn.textContent = 'Copied!';
    setTimeout(() => {
      elements.copySqlBtn.textContent = 'Copy SQL';
    }, 2000);
  });

  // ---------------------------------------------------------------------------
  // Run Acceptance Demo Suite
  // ---------------------------------------------------------------------------
  elements.runDemoBtn.addEventListener('click', async () => {
    elements.runDemoBtn.disabled = true;
    elements.runDemoBtn.textContent = 'Running Demo Suite...';
    elements.demoResultsGrid.classList.remove('hidden');
    elements.demoResultsGrid.innerHTML = '<div class="loading-spinner">Executing 4 Acceptance Criteria Scenarios...</div>';

    try {
      const data = await fetchAPI('/demo');
      const results = data.demo_results || [];

      elements.demoResultsGrid.innerHTML = results.map((item, idx) => {
        const isError = !item.sql_validation_passed && item.validation_error;
        return `
          <div class="demo-card">
            <div class="demo-card-header">
              <span class="demo-q">#${idx + 1}: "${escapeHTML(item.question)}"</span>
              <span class="badge ${getRouteBadgeClass(item.route_chosen)}">${item.route_chosen || 'Error'}</span>
            </div>
            ${item.generated_sql ? `
              <div class="code-block-wrapper">
                <pre><code>${escapeHTML(item.generated_sql)}</code></pre>
              </div>
            ` : ''}
            ${item.validation_error ? `
              <div class="validation-banner error">
                ❌ ${escapeHTML(item.validation_error)}
              </div>
            ` : ''}
            <div class="demo-answer">
              ${escapeHTML(item.answer || item.error || '')}
            </div>
          </div>
        `;
      }).join('');

      fetchAuditLogs();
    } catch (err) {
      elements.demoResultsGrid.innerHTML = `<div class="validation-banner error">Failed to run demo: ${err.message}</div>`;
    } finally {
      elements.runDemoBtn.disabled = false;
      elements.runDemoBtn.innerHTML = `
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <polygon points="5 3 19 12 5 21 5 3"/>
        </svg>
        Run 4 Scenarios Demo
      `;
    }
  });

  // ---------------------------------------------------------------------------
  // Audit Logs
  // ---------------------------------------------------------------------------
  async function fetchAuditLogs() {
    elements.auditTableWrapper.innerHTML = '<div class="loading-spinner">Fetching audit records...</div>';
    const limit = elements.auditLimitSelect.value || 20;

    try {
      const logs = await fetchAPI(`/audit?limit=${limit}`);
      if (!logs || logs.length === 0) {
        elements.auditTableWrapper.innerHTML = '<p class="empty-msg">No audit records found.</p>';
        return;
      }

      elements.auditTableWrapper.innerHTML = `
        <table>
          <thead>
            <tr>
              <th>Timestamp</th>
              <th>Question</th>
              <th>Route</th>
              <th>SQL Validation</th>
              <th>Latency</th>
            </tr>
          </thead>
          <tbody>
            ${logs.map(log => `
              <tr>
                <td style="white-space: nowrap; font-size: 12px; color: var(--text-dim);">${formatTime(log.created_at)}</td>
                <td style="font-weight: 500;">${escapeHTML(log.question)}</td>
                <td><span class="badge ${getRouteBadgeClass(log.route_chosen)}">${log.route_chosen}</span></td>
                <td>
                  ${log.sql_validation_passed === true ? '<span class="badge badge-success">Passed</span>' : ''}
                  ${log.sql_validation_passed === false ? `<span class="badge badge-danger" title="${escapeHTML(log.validation_error || '')}">Rejected</span>` : ''}
                  ${log.sql_validation_passed === null ? '<span class="badge badge-info">N/A</span>' : ''}
                </td>
                <td style="font-family: var(--font-mono); font-size: 13px;">${log.execution_time_ms} ms</td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      `;
    } catch (err) {
      elements.auditTableWrapper.innerHTML = `<p class="empty-msg" style="color: var(--status-red);">Failed to fetch audit log: ${err.message}</p>`;
    }
  }

  elements.refreshAuditBtn.addEventListener('click', fetchAuditLogs);
  elements.auditLimitSelect.addEventListener('change', fetchAuditLogs);

  // ---------------------------------------------------------------------------
  // Database Seeding
  // ---------------------------------------------------------------------------
  elements.seedBtn.addEventListener('click', async () => {
    if (!confirm('Re-seed database with synthetic data?')) return;

    elements.seedBtn.disabled = true;
    try {
      const res = await fetchAPI('/seed', { method: 'POST' });
      alert(res.message || 'Database seeded successfully.');
      checkHealth();
    } catch (err) {
      alert(`Seeding failed: ${err.message}`);
    } finally {
      elements.seedBtn.disabled = false;
    }
  });

  // ---------------------------------------------------------------------------
  // Settings Modal Handlers
  // ---------------------------------------------------------------------------
  elements.settingsBtn.addEventListener('click', () => {
    elements.settingsModal.classList.remove('hidden');
  });

  elements.closeModalBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      elements.settingsModal.classList.add('hidden');
    });
  });

  elements.saveSettingsBtn.addEventListener('click', () => {
    apiBaseUrl = elements.apiBaseUrlInput.value.trim();
    apiKey = elements.apiKeyInput.value.trim();

    localStorage.setItem('nl_agent_base_url', apiBaseUrl);
    localStorage.setItem('nl_agent_api_key', apiKey);

    elements.settingsModal.classList.add('hidden');
    checkHealth();
    fetchAuditLogs();
  });

  // HTML escaping helper
  function escapeHTML(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  function formatTime(isoString) {
    if (!isoString) return '--';
    try {
      const d = new Date(isoString);
      return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    } catch (e) {
      return isoString;
    }
  }

  // ---------------------------------------------------------------------------
  // Init
  // ---------------------------------------------------------------------------
  checkHealth();
  fetchAuditLogs();
});
