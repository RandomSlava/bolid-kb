// Вкладка «Вводные от Игоря»: KPI, купленные якоря, запреты, хронология, цитаты и источники.

import { bindContributeLinks, renderContributeGuideHtml } from "./contribute_guide.js";
import { CONTRIBUTE_CONFIG, LABELS, START_HERE_CONFIG } from "./labels.js";
import { esc, renderHardwareTable, renderSources, renderStatusBadge } from "./ui_helpers.js";

export function renderBriefingTab(container, portalData, state, actions) {
  const stats = portalData.stats || {};
  const dossier = portalData.dossier || {};
  const hwNew = dossier.hardware_new || [];
  const rejections = portalData.hard_rejections || [];
  const chronology = dossier.chronology || [];
  const quotes = dossier.quotes || [];
  const registry = dossier.sources_registry || [];
  const researchDocs = portalData.research_docs || [];

  const q = (state.briefingSearch || "").trim().toLowerCase();
  const statusFilter = state.briefingHwStatus || "all";

  const filteredHw = hwNew.filter((r) => {
    if (statusFilter !== "all" && r.status !== statusFilter) return false;
    if (!q) return true;
    const hay = `${r.name} ${r.model} ${r.specs} ${r.status_note || ""} ${r.notes}`.toLowerCase();
    return hay.includes(q);
  });

  container.innerHTML = `
    <section class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">${LABELS.kpi.facts}</div>
        <div class="kpi-val accent">${esc(stats.canon_count ?? 0)}</div>
        <div class="kpi-note">${esc(stats.subsystems_count ?? 0)} узлов</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">${LABELS.kpi.questions}</div>
        <div class="kpi-val">${esc(stats.open_questions_count ?? 0)}</div>
        <div class="kpi-note">${esc(stats.variants_count ?? 0)} вариантов матрицы</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">${LABELS.kpi.sources}</div>
        <div class="kpi-val">${esc(stats.unique_sources_count ?? 0)}</div>
        <div class="kpi-note">${esc(portalData.meta?.source_period || "")}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">${LABELS.kpi.dims}</div>
        <div class="kpi-val">~5 × 2 м</div>
        <div class="kpi-note">база ~3000 мм, 2 места</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">${LABELS.kpi.power}</div>
        <div class="kpi-val">600–700 л.с.</div>
        <div class="kpi-note">мин. 550, 330+ км/ч</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">${LABELS.kpi.mass}</div>
        <div class="kpi-val">800–900 кг</div>
        <div class="kpi-note">мечта ~700 кг</div>
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <div>
          <h2>${esc(START_HERE_CONFIG.title)}</h2>
          <p class="muted small">${esc(START_HERE_CONFIG.subtitle)}</p>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" class="btn btn-sm route-link" data-open-tab="archive_r1">${esc(START_HERE_CONFIG.r1Btn)}</button>
          <a class="btn btn-accent btn-sm" href="${esc(START_HERE_CONFIG.primaryUrl)}" target="_blank" rel="noopener">${esc(START_HERE_CONFIG.primaryBtn)}</a>
        </div>
      </div>
      <div class="contribute-grid">
        ${START_HERE_CONFIG.todo
          .map(
            (item) => `
          <div class="item-card">
            <div><strong>${esc(item.title)}</strong></div>
            <div class="small muted" style="margin-top:4px;">${esc(item.text)}</div>
          </div>`
          )
          .join("")}
      </div>
      <p class="muted small" style="margin-top:10px;">${esc(START_HERE_CONFIG.have)}</p>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>Железо нового болида («якоря» и проработки)</h2>
        <span class="muted small">Показано ${filteredHw.length} из ${hwNew.length}</span>
      </div>
      <div class="toolbar">
        <input type="search" id="briefing-search" placeholder="Поиск по узлу, модели, параметрам…" value="${esc(state.briefingSearch)}">
        <select id="briefing-hw-status">
          <option value="all"${statusFilter === "all" ? " selected" : ""}>Все статусы</option>
          ${Object.keys(LABELS.status)
            .map((st) => `<option value="${esc(st)}"${statusFilter === st ? " selected" : ""}>${esc(st)}</option>`)
            .join("")}
        </select>
      </div>
      ${renderHardwareTable(filteredHw, LABELS.empty.noMatches)}
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>Категорические запреты (${rejections.length})</h2>
        <span class="muted small">Не предлагать повторно в разборах и ИИ-чатах</span>
      </div>
      <div class="rejection-grid">
        ${rejections
          .map(
            (item) => `
          <div class="item-card rejection-card">
            <div class="card-badges">
              ${renderStatusBadge("НЕЛЬЗЯ")}
              <span class="muted small">${esc(item.subsystem_title)}</span>
            </div>
            <div>${esc(item.fact)}</div>
            ${renderSources(item.sources)}
          </div>`
          )
          .join("")}
      </div>
    </section>

    <details class="panel">
      <summary>Хронология изменений решений (${chronology.length})</summary>
      <div class="card-list">
        ${chronology
          .map(
            (c) => `
          <div class="item-card">
            ${c.title ? `<strong>${esc(c.title)}:</strong> ` : ""}${esc(c.text)}
          </div>`
          )
          .join("")}
      </div>
    </details>

    <details class="panel">
      <summary>Ключевые дословные цитаты Игоря (${quotes.length})</summary>
      <div class="card-list">
        ${quotes
          .map(
            (qt) => `
          <div class="quote-item">
            <div>«${esc(qt.text)}»</div>
            <div class="src-list"><span class="src-tag">${esc(qt.source)}</span></div>
          </div>`
          )
          .join("")}
      </div>
    </details>

    <details class="panel">
      <summary>Инженерные справки и расчёты (${researchDocs.length}) — внешние файлы, не грузят ИИ-контекст</summary>
      <div class="card-list">
        ${researchDocs
          .map(
            (doc) => `
          <div class="item-card">
            <div><strong>${esc(doc.title)}</strong></div>
            <div class="small muted" style="margin:4px 0 8px;"><code>${esc(doc.filename)}</code> · ${esc(doc.size_kb)} КБ</div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <a class="btn btn-accent btn-sm" href="${esc(doc.url)}">Читать на сайте</a>
              <a class="btn btn-sm" href="${esc(doc.raw_url)}">.md</a>
              <a class="btn btn-sm" href="${esc(doc.github_url)}" target="_blank" rel="noopener">GitHub</a>
            </div>
          </div>`
          )
          .join("")}
      </div>
    </details>

    <details class="panel">
      <summary>Реестр источников (${registry.length})</summary>
      <div class="table-wrap">
        <table>
          <thead>
            <tr><th>ID</th><th>Тип</th><th>Период</th><th>Файл</th><th>Записей</th><th>Статус</th></tr>
          </thead>
          <tbody>
            ${registry
              .map(
                (row) => `
              <tr>
                <td><strong>${esc(row.id)}</strong></td>
                <td>${esc(row.type)}</td>
                <td>${esc(row.period)}</td>
                <td>${esc(row.source)}</td>
                <td>${esc(row.count)}</td>
                <td>${esc(row.status)}</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>
    </details>

    <details class="panel">
      <summary>${esc(CONTRIBUTE_CONFIG.title)}</summary>
      ${renderContributeGuideHtml(CONTRIBUTE_CONFIG)}
    </details>
  `;

  bindContributeLinks(container, actions);

  const searchInput = container.querySelector("#briefing-search");
  const statusSelect = container.querySelector("#briefing-hw-status");
  if (searchInput) {
    searchInput.addEventListener("input", (e) => {
      state.briefingSearch = e.target.value;
      const cursor = e.target.selectionStart;
      actions.rerender();
      const restored = container.querySelector("#briefing-search");
      if (restored) {
        restored.focus();
        try { restored.setSelectionRange(cursor, cursor); } catch {}
      }
    });
  }
  if (statusSelect) {
    statusSelect.addEventListener("change", (e) => {
      state.briefingHwStatus = e.target.value;
      actions.rerender();
    });
  }
}
