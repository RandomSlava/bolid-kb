// Чистая логика «Матрицы Игоря» (без DOM и без прямого обращения к localStorage).

export function mergeVariants(subsystems, drafts = [], selectedSubId = "all") {
  const result = [];
  for (const sub of subsystems || []) {
    if (selectedSubId !== "all" && sub.id !== selectedSubId) continue;
    for (const v of sub.variants || []) {
      result.push({
        ...v,
        subsystem_id: sub.id,
        subsystem_title: sub.title,
        is_draft: false,
      });
    }
  }
  for (const d of drafts || []) {
    if (selectedSubId !== "all" && d.subsystem_id !== selectedSubId) continue;
    const sub = (subsystems || []).find((s) => s.id === d.subsystem_id);
    result.push({
      ...d,
      subsystem_title: sub ? sub.title : d.subsystem_id,
      is_draft: true,
    });
  }
  return result;
}

export function filterAndSortVariants(items, { availability = "all", sortBy = "score" } = {}) {
  const filtered = (items || []).filter((item) => {
    if (availability !== "all" && item.availability !== availability) return false;
    return true;
  });

  const numOrInf = (v) => (v === null || v === undefined || v === "" ? Number.POSITIVE_INFINITY : Number(v));

  return filtered.sort((a, b) => {
    if (sortBy === "effect_desc") return (b.effect_1_5 - a.effect_1_5) || (a.complexity_1_5 - b.complexity_1_5);
    if (sortBy === "complexity_asc") return (a.complexity_1_5 - b.complexity_1_5) || (b.effect_1_5 - a.effect_1_5);
    if (sortBy === "mass_asc") return numOrInf(a.mass_kg) - numOrInf(b.mass_kg);
    if (sortBy === "budget_asc") return numOrInf(a.budget_rub) - numOrInf(b.budget_rub);
    // По умолчанию: «золотой коэффициент» (эффект - сложность)
    const scoreA = (a.effect_1_5 ?? 0) - (a.complexity_1_5 ?? 0) * 0.6;
    const scoreB = (b.effect_1_5 ?? 0) - (b.complexity_1_5 ?? 0) * 0.6;
    return (scoreB - scoreA) || (b.effect_1_5 - a.effect_1_5);
  });
}

export function computeMatrixPoints(items, width = 420, height = 320, pad = 42) {
  const innerW = width - pad * 2;
  const innerH = height - pad * 2;
  const buckets = new Map();

  for (const item of items || []) {
    const cx = Math.max(1, Math.min(5, Number(item.complexity_1_5) || 3));
    const ey = Math.max(1, Math.min(5, Number(item.effect_1_5) || 3));
    const key = `${cx}:${ey}`;
    if (!buckets.has(key)) buckets.set(key, []);
    buckets.get(key).push(item);
  }

  const points = [];
  for (const [key, group] of buckets.entries()) {
    const [cx, ey] = key.split(":").map(Number);
    const baseX = pad + ((cx - 1) / 4) * innerW;
    const baseY = pad + ((5 - ey) / 4) * innerH;
    const count = group.length;

    group.forEach((item, idx) => {
      let dx = 0;
      let dy = 0;
      if (count > 1) {
        const angle = (2 * Math.PI * idx) / count - Math.PI / 2;
        const radius = count <= 4 ? 11 : 15;
        dx = Math.round(Math.cos(angle) * radius * 10) / 10;
        dy = Math.round(Math.sin(angle) * radius * 10) / 10;
      }
      points.push({
        item,
        x: Math.round((baseX + dx) * 10) / 10,
        y: Math.round((baseY + dy) * 10) / 10,
      });
    });
  }
  return points;
}

export function buildVariantJson(formValues) {
  const rawTitle = String(formValues.title || "").trim();
  const slug = rawTitle
    .toLowerCase()
    .replace(/[^a-z0-9а-яё]+/gi, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 32) || `variant_${Date.now()}`;

  const toNullableNumber = (v) => {
    if (v === null || v === undefined || String(v).trim() === "") return null;
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  };

  const sources = Array.isArray(formValues.sources)
    ? formValues.sources
    : String(formValues.sources || "")
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);

  return {
    id: String(formValues.id || slug),
    title: rawTitle,
    complexity_1_5: Math.max(1, Math.min(5, Number(formValues.complexity_1_5) || 3)),
    effect_1_5: Math.max(1, Math.min(5, Number(formValues.effect_1_5) || 3)),
    mass_kg: toNullableNumber(formValues.mass_kg),
    budget_rub: toNullableNumber(formValues.budget_rub),
    availability: ["green", "yellow", "red"].includes(formValues.availability)
      ? formValues.availability
      : "yellow",
    status_label: String(formValues.status_label || "Черновик сообщества").trim(),
    notes: String(formValues.notes || "").trim(),
    proofs: Array.isArray(formValues.proofs) ? formValues.proofs : [],
    cad_files: Array.isArray(formValues.cad_files) ? formValues.cad_files : [],
    simulations: Array.isArray(formValues.simulations) ? formValues.simulations : [],
    sources,
  };
}
