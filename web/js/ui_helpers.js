// Общие UI-утилиты: экранирование HTML, бейджи, буфер обмена и промпт по узлу.

import { LABELS } from "./labels.js";

let toastTimer = null;

export function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function renderStatusBadge(status) {
  const info = Object.hasOwn(LABELS.status, status)
    ? LABELS.status[status]
    : { text: status || "—", cls: "b-scope-r1" };
  return `<span class="badge ${info.cls}">${esc(info.text)}</span>`;
}

export function renderScopeBadge(scope) {
  const info = Object.hasOwn(LABELS.scope, scope)
    ? LABELS.scope[scope]
    : { text: scope || "new_bolid", cls: "b-scope-r1" };
  return `<span class="badge ${info.cls}">${esc(info.text)}</span>`;
}

export function renderAvailBadge(avail) {
  const info = Object.hasOwn(LABELS.availability, avail)
    ? LABELS.availability[avail]
    : LABELS.availability.yellow;
  return `<span class="badge ${info.cls}">${esc(info.text)}</span>`;
}

export function renderSources(sources) {
  if (!Array.isArray(sources) || sources.length === 0) return "";
  return `<div class="src-list">${sources
    .map((s) => `<span class="src-tag">${esc(s)}</span>`)
    .join("")}</div>`;
}

export function renderHardwareTable(rows, emptyText) {
  if (!rows || rows.length === 0) {
    return `<p class="muted">${esc(emptyText)}</p>`;
  }
  return `
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Узел / Деталь</th>
            <th>Модель / донор</th>
            <th>Параметры</th>
            <th>Статус</th>
            <th>Заметки и источники</th>
          </tr>
        </thead>
        <tbody>
          ${rows
            .map(
              (r) => `
            <tr>
              <td><strong>${esc(r.name)}</strong></td>
              <td>${esc(r.model)}</td>
              <td>${esc(r.specs)}</td>
              <td>${renderStatusBadge(r.status)}${r.status_note ? `<div class="muted small">${esc(r.status_note)}</div>` : ""}</td>
              <td>
                <div>${esc(r.notes)}</div>
                ${renderSources(r.sources)}
              </td>
            </tr>`
            )
            .join("")}
        </tbody>
      </table>
    </div>
  `;
}

export function formatNumber(val, suffix = "") {
  if (val === null || val === undefined || val === "") return "—";
  const num = Number(val);
  if (!Number.isFinite(num)) return esc(val);
  return `${num.toLocaleString("ru-RU")}${suffix}`;
}

export function showToast(message) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = message;
  el.classList.add("show");
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 2200);
}

export async function copyText(text, successMsg = LABELS.actions.copied) {
  try {
    await navigator.clipboard.writeText(text);
    showToast(successMsg);
  } catch {
    const area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    document.execCommand("copy");
    area.remove();
    showToast(successMsg);
  }
}

export function buildSubsystemAiPrompt(subsystem, meta = {}) {
  const lines = [
    `# Контекст узла: ${subsystem.title} (${subsystem.id})`,
    `Проект: ${meta.project || "bolid-kb"} (v${meta.version || "0.1.0"}, ${meta.updated_at || ""})`,
    `Описание узла: ${subsystem.scope || ""}`,
    "",
    "## Подтверждённый канон",
  ];
  for (const fact of subsystem.canon || []) {
    lines.push(`- [${fact.status} | ${fact.scope}] ${fact.fact}`);
  }
  lines.push("", "## Открытые вопросы");
  for (const q of subsystem.open_questions || []) {
    lines.push(`- ${q.question}`);
    if (q.context) lines.push(`  Контекст: ${q.context}`);
  }
  if ((subsystem.variants || []).length > 0) {
    lines.push("", "## Текущие варианты в Матрице Игоря");
    for (const v of subsystem.variants) {
      lines.push(
        `- ${v.title} (сложность ${v.complexity_1_5}/5, эффект ${v.effect_1_5}/5, ${v.availability})`
      );
    }
  }
  lines.push(
    "",
    "## Задача для ИИ",
    "Предложи 1–3 реалистичных инженерных варианта для открытых вопросов узла. Не нарушай факты [НЕЛЬЗЯ], не выдумывай цены/массы/наличие. Верни ответ в JSON-формате Матрицы Игоря."
  );
  return lines.join("\n");
}
