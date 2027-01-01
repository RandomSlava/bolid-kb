// Вкладка «Дерево узлов»: master-detail для 9 подсистем, фильтры, вопросы и ИИ-промпт узла.

import { LABELS } from "./labels.js";
import {
  buildSubsystemAiPrompt,
  copyText,
  esc,
  renderScopeBadge,
  renderSources,
  renderStatusBadge,
} from "./ui_helpers.js";

export function renderSubsystemsTab(container, portalData, state, actions) {
  const subsystems = portalData.subsystems || [];
  if (subsystems.length === 0) {
    container.innerHTML = `<div class="panel muted">Подсистемы не найдены.</div>`;
    return;
  }

  let selected = subsystems.find((s) => s.id === state.selectedSubsystemId);
  if (!selected) {
    selected = subsystems[0];
    state.selectedSubsystemId = selected.id;
  }

  const statusFilter = state.subStatusFilter || "all";
  const scopeFilter = state.subScopeFilter || "all";
  const q = (state.subSearch || "").trim().toLowerCase();

  const filteredCanon = (selected.canon || []).filter((fact) => {
    if (statusFilter !== "all" && fact.status !== statusFilter) return false;
    if (scopeFilter !== "all" && fact.scope !== scopeFilter) return false;
    if (!q) return true;
    const hay = `${fact.fact} ${fact.chronology_note || ""} ${(fact.sources || []).join(" ")}`.toLowerCase();
    return hay.includes(q);
  });

  const questions = (selected.open_questions || []).filter((oq) => {
    if (!q) return true;
    const hay = `${oq.question} ${oq.context || ""}`.toLowerCase();
    return hay.includes(q);
  });

  container.innerHTML = `
    <div class="split-grid">
      <aside class="sub-list" aria-label="Список подсистем">
        ${subsystems
          .map(
            (s) => `
          <button type="button" class="sub-item${s.id === selected.id ? " active" : ""}" data-sub-id="${esc(s.id)}">
            <div class="sub-item-title">${esc(s.title)}</div>
            <div class="sub-item-meta">
              канон: ${(s.canon || []).length} · вопросы: ${(s.open_questions || []).length} · матрица: ${(s.variants || []).length}
            </div>
          </button>`
          )
          .join("")}
      </aside>

      <div>
        <section class="panel">
          <div class="panel-head">
            <div>
              <h2>${esc(selected.title)}</h2>
              <p class="muted small">${esc(selected.scope || "")}</p>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button type="button" class="btn btn-sm" id="btn-copy-sub-ai">${LABELS.actions.copyNodePrompt}</button>
              <button type="button" class="btn btn-accent btn-sm" id="btn-open-sub-matrix">${LABELS.actions.openInMatrix}</button>
            </div>
          </div>

          <div class="toolbar">
            <input type="search" id="sub-search" placeholder="Поиск внутри узла…" value="${esc(state.subSearch)}">
            <select id="sub-status-filter">
              <option value="all"${statusFilter === "all" ? " selected" : ""}>Все статусы</option>
              ${Object.keys(LABELS.status)
                .map((st) => `<option value="${esc(st)}"${statusFilter === st ? " selected" : ""}>${esc(st)}</option>`)
                .join("")}
            </select>
            <select id="sub-scope-filter">
              <option value="all"${scopeFilter === "all" ? " selected" : ""}>Новый болид + R1</option>
              <option value="new_bolid"${scopeFilter === "new_bolid" ? " selected" : ""}>Только новый болид</option>
              <option value="r1_lesson"${scopeFilter === "r1_lesson" ? " selected" : ""}>Только уроки R1</option>
            </select>
          </div>

          <div class="panel-head" style="margin-top:8px;">
            <h3>Открытые вопросы (${questions.length})</h3>
          </div>
          ${
            questions.length
              ? `<div class="card-list" style="margin-bottom:14px;">
                  ${questions
                    .map(
                      (oq) => `
                    <div class="item-card question-card">
                      <div><strong>${esc(oq.question)}</strong></div>
                      ${oq.context ? `<div class="muted small" style="margin-top:4px;">${esc(oq.context)}</div>` : ""}
                      ${renderSources(oq.sources)}
                    </div>`
                    )
                    .join("")}
                </div>`
              : `<p class="muted small" style="margin-bottom:14px;">Открытых вопросов по фильтру нет.</p>`
          }

          <div class="panel-head">
            <h3>Подтверждённый канон (${filteredCanon.length} из ${(selected.canon || []).length})</h3>
          </div>
          ${
            filteredCanon.length
              ? `<div class="card-list">
                  ${filteredCanon
                    .map(
                      (fact) => `
                    <div class="item-card">
                      <div class="card-badges">
                        ${renderStatusBadge(fact.status)}
                        ${renderScopeBadge(fact.scope)}
                      </div>
                      <div>${esc(fact.fact)}</div>
                      ${fact.chronology_note ? `<div class="chrono-note">Хронология: ${esc(fact.chronology_note)}</div>` : ""}
                      ${renderSources(fact.sources)}
                    </div>`
                    )
                    .join("")}
                </div>`
              : `<p class="muted">${LABELS.empty.noMatches}</p>`
          }
        </section>
      </div>
    </div>
  `;

  container.querySelectorAll("[data-sub-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      actions.selectSubsystem(btn.dataset.subId);
    });
  });

  const copyBtn = container.querySelector("#btn-copy-sub-ai");
  if (copyBtn) {
    copyBtn.addEventListener("click", () => {
      copyText(buildSubsystemAiPrompt(selected, portalData.meta));
    });
  }

  const openMatrixBtn = container.querySelector("#btn-open-sub-matrix");
  if (openMatrixBtn) {
    openMatrixBtn.addEventListener("click", () => {
      actions.openMatrixForSubsystem(selected.id);
    });
  }

  const searchInput = container.querySelector("#sub-search");
  if (searchInput) {
    searchInput.addEventListener("input", (e) => {
      state.subSearch = e.target.value;
      const cursor = e.target.selectionStart;
      actions.rerender();
      const restored = container.querySelector("#sub-search");
      if (restored) {
        restored.focus();
        try { restored.setSelectionRange(cursor, cursor); } catch {}
      }
    });
  }

  const statusSel = container.querySelector("#sub-status-filter");
  if (statusSel) {
    statusSel.addEventListener("change", (e) => {
      state.subStatusFilter = e.target.value;
      actions.rerender();
    });
  }

  const scopeSel = container.querySelector("#sub-scope-filter");
  if (scopeSel) {
    scopeSel.addEventListener("change", (e) => {
      state.subScopeFilter = e.target.value;
      actions.rerender();
    });
  }
}
