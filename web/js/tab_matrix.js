// Вкладка «Матрица Игоря»: 2D SVG-график, фильтры, карточки вариантов и модалка черновика.

import { LABELS } from "./labels.js";
import {
  buildVariantJson,
  computeMatrixPoints,
  filterAndSortVariants,
  mergeVariants,
} from "./matrix_core.js";
import {
  copyText,
  esc,
  formatNumber,
  renderAvailBadge,
  renderSources,
} from "./ui_helpers.js";

function renderMatrixSvg(items, highlightedId) {
  const width = 420;
  const height = 320;
  const pad = 42;
  const innerW = width - pad * 2;
  const innerH = height - pad * 2;
  const points = computeMatrixPoints(items, width, height, pad);

  const gridLines = [];
  for (let i = 1; i <= 5; i++) {
    const x = pad + ((i - 1) / 4) * innerW;
    const y = pad + ((5 - i) / 4) * innerH;
    gridLines.push(`<line x1="${x}" y1="${pad}" x2="${x}" y2="${height - pad}" stroke="#273142" stroke-dasharray="3 3" />`);
    gridLines.push(`<line x1="${pad}" y1="${y}" x2="${width - pad}" y2="${y}" stroke="#273142" stroke-dasharray="3 3" />`);
    gridLines.push(`<text x="${x}" y="${height - pad + 18}" fill="#8fa0b8" font-size="11" text-anchor="middle">${i}</text>`);
    gridLines.push(`<text x="${pad - 12}" y="${y + 4}" fill="#8fa0b8" font-size="11" text-anchor="end">${i}</text>`);
  }

  const circles = points
    .map(({ item, x, y }, idx) => {
      const availInfo = Object.hasOwn(LABELS.availability, item.availability)
        ? LABELS.availability[item.availability]
        : LABELS.availability.yellow;
      const isActive = item.id === highlightedId;
      const stroke = isActive ? "#ff6b2b" : item.is_draft ? "#fde68a" : "#0c0f14";
      const radius = isActive ? 10 : 8;
      return `
        <g class="matrix-point" data-point-id="${esc(item.id)}">
          <title>${esc(item.title)} (${esc(item.complexity_1_5)}/5 × ${esc(item.effect_1_5)}/5)</title>
          <circle cx="${x}" cy="${y}" r="${radius}" fill="${availInfo.color}" stroke="${stroke}" stroke-width="${isActive ? 2.5 : 1.5}" />
          <text x="${x}" y="${y + 3.5}" fill="#0c0f14" font-size="9" font-weight="700" text-anchor="middle">${idx + 1}</text>
        </g>`;
    })
    .join("");

  return `
    <div class="matrix-svg-wrap">
      <svg class="matrix-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="Матрица Сложность и Эффект">
        <rect x="${pad}" y="${pad}" width="${innerW / 2}" height="${innerH / 2}" fill="rgba(34,197,94,0.08)" rx="4" />
        <text x="${pad + 8}" y="${pad + 16}" fill="#86efac" font-size="10.5" font-weight="600">Золотая зона</text>
        ${gridLines.join("")}
        <text x="${width / 2}" y="${height - 8}" fill="#cbd5e1" font-size="11.5" text-anchor="middle">Сложность изготовления (1 — просто, 5 — тяжело)</text>
        <text x="14" y="${height / 2}" fill="#cbd5e1" font-size="11.5" text-anchor="middle" transform="rotate(-90 14 ${height / 2})">Эффект (1 — мин., 5 — макс.)</text>
        ${circles}
      </svg>
      <div class="small muted" style="margin-top:6px;">
        Нажмите на точку, чтобы подсветить карточку. Цвет: зелёный — в наличии, жёлтый — под заказ, красный — дефицит/кастом.
      </div>
    </div>
  `;
}

export function renderMatrixTab(container, portalData, state, actions) {
  const subsystems = portalData.subsystems || [];
  const selectedSub = state.matrixSubsystemId || "all";
  const availFilter = state.matrixAvailFilter || "all";
  const sortBy = state.matrixSort || "score";

  const merged = mergeVariants(subsystems, state.draftVariants, selectedSub);
  const items = filterAndSortVariants(merged, { availability: availFilter, sortBy });
  const schemaFields = (portalData.matrix_schema && portalData.matrix_schema.fields) || {};

  container.innerHTML = `
    <section class="panel">
      <div class="panel-head">
        <div>
          <h2>Матрица Игоря — сравнение решений</h2>
          <p class="muted small">Оценки сложности/эффекта в базовых карточках предварительные (по досье). Пруфы наличия действуют 14 дней.</p>
        </div>
        <button type="button" class="btn btn-accent btn-sm" id="btn-open-variant-modal">${LABELS.actions.addDraft}</button>
      </div>

      <div class="toolbar">
        <select id="matrix-sub-filter">
          <option value="all"${selectedSub === "all" ? " selected" : ""}>Все узлы с вариантами</option>
          ${subsystems
            .map(
              (s) => `<option value="${esc(s.id)}"${selectedSub === s.id ? " selected" : ""}>${esc(s.title)} (${(s.variants || []).length})</option>`
            )
            .join("")}
        </select>
        <select id="matrix-avail-filter">
          <option value="all"${availFilter === "all" ? " selected" : ""}>Любая доступность</option>
          <option value="green"${availFilter === "green" ? " selected" : ""}>В наличии (green)</option>
          <option value="yellow"${availFilter === "yellow" ? " selected" : ""}>Под заказ (yellow)</option>
          <option value="red"${availFilter === "red" ? " selected" : ""}>Дефицит / кастом (red)</option>
        </select>
        <select id="matrix-sort">
          <option value="score"${sortBy === "score" ? " selected" : ""}>Сортировка: лучший баланс</option>
          <option value="effect_desc"${sortBy === "effect_desc" ? " selected" : ""}>Сортировка: макс. эффект</option>
          <option value="complexity_asc"${sortBy === "complexity_asc" ? " selected" : ""}>Сортировка: мин. сложность</option>
          <option value="mass_asc"${sortBy === "mass_asc" ? " selected" : ""}>Сортировка: мин. масса</option>
          <option value="budget_asc"${sortBy === "budget_asc" ? " selected" : ""}>Сортировка: мин. бюджет</option>
        </select>
      </div>

      ${
        items.length === 0
          ? `<p class="muted">${LABELS.empty.noVariants}</p>`
          : `
        <div class="matrix-layout">
          ${renderMatrixSvg(items, state.highlightedVariantId)}
          <div class="card-list">
            ${items
              .map(
                (item, idx) => `
              <div class="item-card${item.id === state.highlightedVariantId ? " highlight" : ""}" data-card-id="${esc(item.id)}">
                <div class="card-badges">
                  <span class="badge b-scope-r1">#${idx + 1}</span>
                  ${renderAvailBadge(item.availability)}
                  ${item.status_label ? `<span class="badge b-idea">${esc(item.status_label)}</span>` : ""}
                  ${item.is_draft ? `<span class="badge b-draft">ЧЕРНОВИК</span>` : ""}
                  <span class="muted small">${esc(item.subsystem_title || "")}</span>
                </div>
                <div><strong>${esc(item.title)}</strong></div>
                <div class="meta-row">
                  <span>Сложность: <strong>${esc(item.complexity_1_5)}/5</strong></span>
                  <span>Эффект: <strong>${esc(item.effect_1_5)}/5</strong></span>
                  <span>Масса: <strong>${formatNumber(item.mass_kg, " кг")}</strong></span>
                  <span>Бюджет: <strong>${formatNumber(item.budget_rub, " ₽")}</strong></span>
                  <span>Пруфы: <strong>${(item.proofs || []).length}</strong></span>
                </div>
                ${item.notes ? `<p class="muted small" style="margin-top:6px;">${esc(item.notes)}</p>` : ""}
                ${renderSources(item.sources)}
                <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px;">
                  <button type="button" class="btn btn-sm" data-copy-variant="${esc(item.id)}">${LABELS.actions.copyJson}</button>
                  ${
                    item.is_draft
                      ? `<button type="button" class="btn btn-danger btn-sm" data-delete-draft="${esc(item.id)}">${LABELS.actions.deleteDraft}</button>`
                      : ""
                  }
                </div>
              </div>`
              )
              .join("")}
          </div>
        </div>`
      }
    </section>

    <details class="panel">
      <summary>Схема полей «Матрицы Игоря» (matrix_schema)</summary>
      <div class="card-list">
        ${Object.entries(schemaFields)
          .map(
            ([k, desc]) => `<div class="item-card"><code>${esc(k)}</code> — ${esc(desc)}</div>`
          )
          .join("")}
      </div>
    </details>
  `;

  container.querySelector("#matrix-sub-filter")?.addEventListener("change", (e) => {
    state.matrixSubsystemId = e.target.value;
    state.highlightedVariantId = null;
    actions.rerender();
  });
  container.querySelector("#matrix-avail-filter")?.addEventListener("change", (e) => {
    state.matrixAvailFilter = e.target.value;
    actions.rerender();
  });
  container.querySelector("#matrix-sort")?.addEventListener("change", (e) => {
    state.matrixSort = e.target.value;
    actions.rerender();
  });
  container.querySelector("#btn-open-variant-modal")?.addEventListener("click", () => {
    actions.openVariantModal(selectedSub === "all" ? (subsystems[0]?.id || "") : selectedSub);
  });

  container.querySelectorAll("[data-point-id]").forEach((pt) => {
    pt.addEventListener("click", () => {
      state.highlightedVariantId = pt.dataset.pointId;
      actions.rerender();
      const card = container.querySelector(`[data-card-id="${CSS.escape(pt.dataset.pointId)}"]`);
      card?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    });
  });

  container.querySelectorAll("[data-copy-variant]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const found = items.find((i) => i.id === btn.dataset.copyVariant);
      if (!found) return;
      const clean = buildVariantJson(found);
      copyText(JSON.stringify(clean, null, 2), "JSON варианта скопирован");
    });
  });

  container.querySelectorAll("[data-delete-draft]").forEach((btn) => {
    btn.addEventListener("click", () => {
      actions.deleteDraft(btn.dataset.deleteDraft);
    });
  });
}

export function bindVariantModal(subsystems, onSaveDraft) {
  const modal = document.getElementById("variant-modal");
  const form = document.getElementById("variant-form");
  const subSelect = document.getElementById("vf-subsystem");
  if (!modal || !form || !subSelect) return { open: () => {} };

  subSelect.innerHTML = (subsystems || [])
    .map((s) => `<option value="${esc(s.id)}">${esc(s.title)}</option>`)
    .join("");

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const fd = new FormData(form);
    const payload = buildVariantJson({
      id: `draft_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
      title: fd.get("title"),
      complexity_1_5: fd.get("complexity_1_5"),
      effect_1_5: fd.get("effect_1_5"),
      mass_kg: fd.get("mass_kg"),
      budget_rub: fd.get("budget_rub"),
      availability: fd.get("availability"),
      status_label: fd.get("status_label"),
      notes: fd.get("notes"),
      sources: fd.get("sources"),
    });
    payload.subsystem_id = String(fd.get("subsystem_id") || subsystems[0]?.id || "");
    onSaveDraft(payload);
    form.reset();
    modal.close();
  });

  return {
    open(defaultSubsystemId) {
      if (defaultSubsystemId) subSelect.value = defaultSubsystemId;
      modal.showModal();
    },
  };
}
