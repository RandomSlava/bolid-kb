// Модалка предпросмотра, копирования и скачивания llms.txt / spec.json / SKILL.md.

import { AI_EXPORTS } from "./labels.js";
import { copyText, showToast } from "./ui_helpers.js";

export function initAiModal() {
  const modal = document.getElementById("ai-modal");
  const openBtn = document.getElementById("open-ai-modal");
  const preview = document.getElementById("ai-preview");
  const copyBtn = document.getElementById("ai-copy-btn");
  const dlBtn = document.getElementById("ai-download-btn");
  const directLink = document.getElementById("ai-direct-link");
  if (!modal || !openBtn || !preview) return;

  const cache = new Map();
  let activeKey = "llms";

  async function loadTab(key) {
    activeKey = key;
    const cfg = AI_EXPORTS[key];
    if (!cfg) return;

    modal.querySelectorAll("[data-ai-tab]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.aiTab === key);
    });
    if (directLink) directLink.href = cfg.url;

    if (cache.has(key)) {
      preview.textContent = cache.get(key);
      return;
    }

    preview.textContent = "Загрузка…";
    try {
      const resp = await fetch(cfg.url);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const text = await resp.text();
      cache.set(key, text);
      if (activeKey === key) preview.textContent = text;
    } catch (err) {
      preview.textContent = `Не удалось загрузить ${cfg.url}: ${err.message}`;
    }
  }

  openBtn.addEventListener("click", () => {
    modal.showModal();
    loadTab(activeKey);
  });

  modal.querySelectorAll("[data-ai-tab]").forEach((btn) => {
    btn.addEventListener("click", () => loadTab(btn.dataset.aiTab));
  });

  copyBtn?.addEventListener("click", () => {
    const content = cache.get(activeKey) || preview.textContent || "";
    copyText(content, `Скопирован ${AI_EXPORTS[activeKey].filename}`);
  });

  dlBtn?.addEventListener("click", () => {
    const cfg = AI_EXPORTS[activeKey];
    const content = cache.get(activeKey) || "";
    if (!content) return;
    const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = cfg.filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast(`Скачан ${cfg.filename}`);
  });
}
