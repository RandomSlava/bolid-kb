// Вкладка «Архив R1»: железо, замеры, уроки r1_lesson и вопросы старого болида R1.

import { LABELS } from "./labels.js";
import {
  esc,
  renderHardwareTable,
  renderScopeBadge,
  renderSources,
  renderStatusBadge,
} from "./ui_helpers.js";

const R1_QUESTION_RE = /(^|[^A-Za-z0-9])R1(?![0-9A-Za-z])/i;

export function isR1Question(oq) {
  if (!oq || typeof oq !== "object") return false;
  if (typeof oq.scope === "string" && oq.scope.length > 0) {
    return oq.scope === "r1_lesson";
  }
  return R1_QUESTION_RE.test(String(oq.question || ""));
}

export function renderArchiveR1Tab(container, portalData, state, actions) {
  const L = LABELS.archiveR1;
  const dossier = portalData.dossier || {};
  const subsystems = portalData.subsystems || [];
  const hwR1 = dossier.hardware_r1 || [];
  const r1Specs = dossier.r1_specs || [];

  const allLessons = [];
  const allQuestions = [];
  for (const sub of subsystems) {
    for (const fact of sub.canon || []) {
      if (fact.scope === "r1_lesson") {
        allLessons.push({
          ...fact,
          subsystem_id: sub.id,
          subsystem_title: sub.title,
        });
      }
    }
    for (const oq of sub.open_questions || []) {
      if (isR1Question(oq)) {
        allQuestions.push({
          ...oq,
          subsystem_id: sub.id,
          subsystem_title: sub.title,
        });
      }
    }
  }

  const q = (state.archiveSearch || "").trim().toLowerCase();
  const hwStatus = state.archiveHwStatus || "all";
  const subFilter = state.archiveSubFilter || "all";

  const filteredHw = hwR1.filter((r) => {
    if (hwStatus !== "all" && r.status !== hwStatus) return false;
    if (!q) return true;
    const hay = `${r.name} ${r.model} ${r.specs} ${r.status_note || ""} ${r.notes}`.toLowerCase();
    return hay.includes(q);
  });

  const filteredLessons = allLessons.filter((item) => {
    if (subFilter !== "all" && item.subsystem_id !== subFilter) return false;
    if (!q) return true;
    const hay = `${item.subsystem_title} ${item.fact} ${item.chronology_note || ""} ${(item.sources || []).join(" ")}`.toLowerCase();
    return hay.includes(q);
  });

  const filteredQuestions = allQuestions.filter((item) => {
    if (subFilter !== "all" && item.subsystem_id !== subFilter) return false;
    if (!q) return true;
    const hay = `${item.subsystem_title} ${item.question} ${item.context || ""} ${(item.sources || []).join(" ")}`.toLowerCase();
    return hay.includes(q);
  });

  const relevantSubs = subsystems.filter(
    (s) =>
      allLessons.some((l) => l.subsystem_id === s.id) ||
      allQuestions.some((qq) => qq.subsystem_id === s.id)
  );

  container.innerHTML = `
    <section class="panel archive-banner">
      <h2>${esc(L.bannerTitle)}</h2>
      <p class="muted small">${esc(L.bannerText)}</p>
    </section>

    <section class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">${esc(L.kpiHw)}</div>
        <div class="kpi-val">${esc(hwR1.length)}</div>
        <div class="kpi-note">референс и ремонт</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">${esc(L.kpiLessons)}</div>
        <div class="kpi-val accent">${esc(allLessons.length)}</div>
        <div class="kpi-note">в ${esc(relevantSubs.length)} узлах</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">${esc(L.kpiSpecs)}</div>
        <div class="kpi-val">${esc(r1Specs.length)}</div>
        <div class="kpi-note">масса, темп, T° ОЖ</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">${esc(L.kpiQuestions)}</div>
        <div class="kpi-val">${esc(allQuestions.length)}</div>
        <div class="kpi-note">открытые задачи R1</div>
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>${esc(L.specsTitle)}</h2>
        <span class="muted small">${r1Specs.length}</span>
      </div>
      <div class="specs-grid">
        ${r1Specs
          .map(
            (spec) => `
          <div class="item-card">
            ${spec.title ? `<div><strong>${esc(spec.title)}</strong></div>` : ""}
            <div class="small" style="margin-top:4px;">${esc(spec.text)}</div>
            ${renderSources(spec.sources)}
          </div>`
          )
          .join("")}
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>${esc(L.hwTitle)}</h2>
        <span class="muted small">Показано ${filteredHw.length} из ${hwR1.length}</span>
      </div>
      <div class="toolbar">
        <input type="search" id="archive-search" placeholder="Поиск по железу, замерам, урокам и вопросам R1…" value="${esc(state.archiveSearch)}">
        <select id="archive-hw-status">
          <option value="all"${hwStatus === "all" ? " selected" : ""}>Все статусы</option>
          ${Object.keys(LABELS.status)
            .map((st) => `<option value="${esc(st)}"${hwStatus === st ? " selected" : ""}>${esc(st)}</option>`)
            .join("")}
        </select>
        <select id="archive-sub-filter">
          <option value="all"${subFilter === "all" ? " selected" : ""}>Все узлы (уроки/вопросы)</option>
          ${relevantSubs
            .map((s) => `<option value="${esc(s.id)}"${subFilter === s.id ? " selected" : ""}>${esc(s.title)}</option>`)
            .join("")}
        </select>
      </div>
      ${renderHardwareTable(filteredHw, L.noHw)}
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>${esc(L.lessonsTitle)}</h2>
        <span class="muted small">Показано ${filteredLessons.length} из ${allLessons.length}</span>
      </div>
      ${
        filteredLessons.length
          ? `<div class="card-list">
              ${filteredLessons
                .map(
                  (item) => `
                <div class="item-card">
                  <div class="card-badges">
                    ${renderStatusBadge(item.status)}
                    ${renderScopeBadge("r1_lesson")}
                    <button type="button" class="btn btn-ghost btn-sm route-link" data-jump-sub="${esc(item.subsystem_id)}">
                      ${esc(L.jumpToNode)}: ${esc(item.subsystem_title)}
                    </button>
                  </div>
                  <div>${esc(item.fact)}</div>
                  ${item.chronology_note ? `<div class="chrono-note">Хронология: ${esc(item.chronology_note)}</div>` : ""}
                  ${renderSources(item.sources)}
                </div>`
                )
                .join("")}
            </div>`
          : `<p class="muted">${esc(L.noLessons)}</p>`
      }
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>${esc(L.questionsTitle)}</h2>
        <span class="muted small">Показано ${filteredQuestions.length} из ${allQuestions.length}</span>
      </div>
      ${
        filteredQuestions.length
          ? `<div class="card-list">
              ${filteredQuestions
                .map(
                  (item) => `
                <div class="item-card question-card">
                  <div class="card-badges">
                    ${renderScopeBadge("r1_lesson")}
                    <button type="button" class="btn btn-ghost btn-sm route-link" data-jump-sub="${esc(item.subsystem_id)}">
                      ${esc(L.jumpToNode)}: ${esc(item.subsystem_title)}
                    </button>
                  </div>
                  <div><strong>${esc(item.question)}</strong></div>
                  ${item.context ? `<div class="muted small" style="margin-top:4px;">${esc(item.context)}</div>` : ""}
                  ${renderSources(item.sources)}
                </div>`
                )
                .join("")}
            </div>`
          : `<p class="muted">${esc(L.noQuestions)}</p>`
      }
    </section>
  `;

  const searchInput = container.querySelector("#archive-search");
  if (searchInput) {
    searchInput.addEventListener("input", (e) => {
      state.archiveSearch = e.target.value;
      const cursor = e.target.selectionStart;
      actions.rerender();
      const restored = container.querySelector("#archive-search");
      if (restored) {
        restored.focus();
        try { restored.setSelectionRange(cursor, cursor); } catch {}
      }
    });
  }

  container.querySelector("#archive-hw-status")?.addEventListener("change", (e) => {
    state.archiveHwStatus = e.target.value;
    actions.rerender();
  });

  container.querySelector("#archive-sub-filter")?.addEventListener("change", (e) => {
    state.archiveSubFilter = e.target.value;
    actions.rerender();
  });

  container.querySelectorAll("[data-jump-sub]").forEach((btn) => {
    btn.addEventListener("click", () => {
      actions.selectSubsystem(btn.dataset.jumpSub);
    });
  });
}
