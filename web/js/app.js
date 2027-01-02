// Тонкий клей фронтенда: загрузка /api/portal, маршрутизация по хэшу и localStorage.

import { initAiModal } from "./ai_modal.js";
import { initContributeModal } from "./contribute_guide.js";
import { applyPortalCopy, LABELS } from "./labels.js";
import { buildVariantJson } from "./matrix_core.js";
import { renderArchiveR1Tab } from "./tab_archive_r1.js";
import { renderBriefingTab } from "./tab_briefing.js";
import { bindVariantModal, renderMatrixTab } from "./tab_matrix.js";
import { renderSubsystemsTab } from "./tab_subsystems.js";
import { esc, showToast } from "./ui_helpers.js";

const DRAFTS_STORAGE_KEY = "bolid_kb_draft_variants_v1";

function loadDrafts() {
  try {
    const raw = localStorage.getItem(DRAFTS_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((item) => item && typeof item === "object" && !Array.isArray(item) && typeof item.subsystem_id === "string")
      .map((item) => {
        const clean = buildVariantJson(item);
        clean.subsystem_id = item.subsystem_id.trim();
        return clean;
      })
      .filter((item) => item.subsystem_id && item.title);
  } catch {
    return [];
  }
}

function saveDrafts(drafts) {
  try {
    localStorage.setItem(DRAFTS_STORAGE_KEY, JSON.stringify(drafts));
  } catch {
    showToast("Не удалось сохранить черновик в localStorage");
  }
}

function parseHash() {
  const raw = window.location.hash.replace(/^#/, "");
  const [rawTab, subId] = raw.split("/");
  const tab = rawTab === "archive-r1" ? "archive_r1" : rawTab;
  if (tab === "subsystems" || tab === "matrix" || tab === "briefing" || tab === "archive_r1") {
    return { tab, subId: subId || "" };
  }
  return { tab: "briefing", subId: "" };
}

function writeHash(tab, subId = "") {
  const next = subId && subId !== "all" ? `#${tab}/${subId}` : `#${tab}`;
  if (window.location.hash !== next) {
    window.location.hash = next;
  }
}

function bindModalClosers() {
  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById(btn.dataset.closeModal)?.close();
    });
  });
}

async function start() {
  const main = document.getElementById("app-main");
  const headerMeta = document.getElementById("header-meta");
  bindModalClosers();
  initAiModal();

  let portalData;
  try {
    const resp = await fetch("/api/portal");
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    portalData = await resp.json();
    applyPortalCopy(portalData.portal_copy);
  } catch (err) {
    main.innerHTML = `<div class="panel">Ошибка загрузки <code>/api/portal</code>: ${esc(err.message)}</div>`;
    return;
  }

  const stats = portalData.stats || {};
  const meta = portalData.meta || {};
  if (headerMeta) {
    headerMeta.textContent =
      `v${meta.version || "0.1.0"} · ${meta.updated_at || ""} · ` +
      `${stats.canon_count ?? 0} canon · ${stats.open_questions_count ?? 0} вопросов · ${stats.unique_sources_count ?? 0} ссылок`;
  }

  const initial = parseHash();
  const state = {
    activeTab: initial.tab,
    briefingSearch: "",
    briefingHwStatus: "all",
    archiveSearch: "",
    archiveHwStatus: "all",
    archiveSubFilter: "all",
    selectedSubsystemId: initial.tab === "subsystems" && initial.subId
      ? initial.subId
      : (portalData.subsystems?.[0]?.id || ""),
    subSearch: "",
    subStatusFilter: "all",
    subScopeFilter: "all",
    matrixSubsystemId: initial.tab === "matrix" && initial.subId ? initial.subId : "all",
    matrixAvailFilter: "all",
    matrixSort: "score",
    highlightedVariantId: null,
    draftVariants: loadDrafts(),
  };

  const variantModal = bindVariantModal(portalData.subsystems, (draft) => {
    state.draftVariants.push(draft);
    saveDrafts(state.draftVariants);
    state.highlightedVariantId = draft.id;
    state.matrixSubsystemId = draft.subsystem_id;
    showToast(LABELS.actions.draftSaved);
    render();
  });

  const actions = {
    rerender: render,
    openTab(tab, subId = "") {
      const normalized = tab === "archive-r1" ? "archive_r1" : tab;
      state.activeTab = normalized;
      if (normalized === "subsystems" && subId) state.selectedSubsystemId = subId;
      if (normalized === "matrix" && subId) state.matrixSubsystemId = subId;
      const hashSub = subId || (normalized === "subsystems" ? state.selectedSubsystemId : normalized === "matrix" ? state.matrixSubsystemId : "");
      writeHash(normalized, hashSub);
      render();
    },
    selectSubsystem(id) {
      state.activeTab = "subsystems";
      state.selectedSubsystemId = id;
      writeHash("subsystems", id);
      render();
    },
    openMatrixForSubsystem(id) {
      state.activeTab = "matrix";
      state.matrixSubsystemId = id;
      state.highlightedVariantId = null;
      writeHash("matrix", id);
      render();
    },
    openVariantModal(defaultSubId) {
      variantModal.open(defaultSubId);
    },
    deleteDraft(draftId) {
      state.draftVariants = state.draftVariants.filter((d) => d.id !== draftId);
      saveDrafts(state.draftVariants);
      if (state.highlightedVariantId === draftId) state.highlightedVariantId = null;
      showToast(LABELS.actions.draftDeleted);
      render();
    },
  };

  function render() {
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.tab === state.activeTab);
    });
    if (state.activeTab === "briefing") {
      renderBriefingTab(main, portalData, state, actions);
    } else if (state.activeTab === "archive_r1") {
      renderArchiveR1Tab(main, portalData, state, actions);
    } else if (state.activeTab === "subsystems") {
      renderSubsystemsTab(main, portalData, state, actions);
    } else {
      renderMatrixTab(main, portalData, state, actions);
    }
  }

  initContributeModal(actions);

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeTab = btn.dataset.tab;
      const subId = state.activeTab === "subsystems"
        ? state.selectedSubsystemId
        : state.activeTab === "matrix"
          ? state.matrixSubsystemId
          : "";
      writeHash(state.activeTab, subId);
      render();
    });
  });

  window.addEventListener("hashchange", () => {
    const parsed = parseHash();
    state.activeTab = parsed.tab;
    if (parsed.tab === "subsystems" && parsed.subId) state.selectedSubsystemId = parsed.subId;
    if (parsed.tab === "matrix" && parsed.subId) state.matrixSubsystemId = parsed.subId;
    render();
  });

  render();
}

start();
