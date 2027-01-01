// Памятка «Куда и как присылать вклад»: маршрутизация по вкладкам и настраиваемый канал.

import { CONTRIBUTE_CONFIG } from "./labels.js";
import { esc } from "./ui_helpers.js";

const ALLOWED_URL_RE = /^(https?:\/\/|tg:\/\/|mailto:)/i;

function renderChannelBlock(channel) {
  const ch = channel || {};
  const url = typeof ch.url === "string" ? ch.url.trim() : "";
  const hasSafeUrl = url.length > 0 && ALLOWED_URL_RE.test(url);

  if (hasSafeUrl) {
    return `
      <div class="contribute-channel">
        <div>
          <div class="small muted">${esc(ch.label || "Канал отправки")}</div>
          <div class="small" style="margin-top:4px;">${esc(ch.text || "")}</div>
        </div>
        <a class="btn btn-accent btn-sm" href="${esc(url)}" target="_blank" rel="noopener">
          ${esc(ch.buttonText || "Отправить материал")}
        </a>
      </div>
    `;
  }

  return `
    <div class="contribute-channel">
      <div>
        <div class="card-badges" style="margin-bottom:4px;">
          <span class="badge b-target">${esc(ch.status || "Настраивается")}</span>
          <span class="small muted">${esc(ch.label || "Канал отправки")}</span>
        </div>
        <div class="small">${esc(ch.text || "")}</div>
      </div>
    </div>
  `;
}

export function renderContributeGuideHtml(config = CONTRIBUTE_CONFIG) {
  const routes = Array.isArray(config?.routes) ? config.routes : [];
  const rules = Array.isArray(config?.rules) ? config.rules : [];

  return `
    <p class="muted small" style="margin-bottom:10px;">${esc(config?.subtitle || "")}</p>
    ${renderChannelBlock(config?.channel)}
    <div class="contribute-grid">
      ${routes
        .map(
          (route) => `
        <div class="item-card">
          <div class="card-badges">
            ${
              route.tab
                ? `<button type="button" class="btn btn-ghost btn-sm route-link" data-open-tab="${esc(route.tab)}">${esc(route.title)}</button>`
                : `<strong>${esc(route.title)}</strong>`
            }
          </div>
          <div class="small">${esc(route.what || "")}</div>
          ${route.proofs ? `<div class="muted small" style="margin-top:6px;"><strong>Пруфы:</strong> ${esc(route.proofs)}</div>` : ""}
        </div>`
        )
        .join("")}
    </div>
    ${
      rules.length
        ? `<div class="item-card" style="margin-top:10px;">
            <strong class="small">Минимальные требования</strong>
            <ul class="small muted" style="margin:6px 0 0;padding-left:18px;">
              ${rules.map((r) => `<li>${esc(r)}</li>`).join("")}
            </ul>
          </div>`
        : ""
    }
  `;
}

export function bindContributeLinks(root, actions, onNavigate) {
  if (!root || !actions?.openTab) return;
  root.querySelectorAll("[data-open-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetTab = btn.dataset.openTab;
      if (typeof onNavigate === "function") onNavigate();
      if (targetTab) actions.openTab(targetTab);
    });
  });
}

export function initContributeModal(actions) {
  const modal = document.getElementById("contribute-modal");
  const openBtn = document.getElementById("open-contribute-modal");
  const body = document.getElementById("contribute-modal-body");
  if (!modal || !openBtn || !body) return;

  openBtn.addEventListener("click", () => {
    body.innerHTML = renderContributeGuideHtml(CONTRIBUTE_CONFIG);
    bindContributeLinks(body, actions, () => modal.close());
    modal.showModal();
  });
}
