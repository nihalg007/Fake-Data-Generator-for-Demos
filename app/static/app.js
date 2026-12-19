/* Fake Data Generator for Demos — Studio Frontend */

const DATA_TYPES = [
  "uuid", "sequence", "integer", "float", "string", "boolean", "date", "timestamp",
  "first_name", "last_name", "full_name", "email", "phone", "company",
  "city", "state", "postal_code", "country", "address", "currency",
  "product_name", "category", "sku", "department", "job_title", "url",
  "sentence", "regex", "formula", "foreign_key",
];

const state = {
  presets: {},
  locales: [],
  dataset: null,
  activeTable: null,
  previewData: null,
  previewStats: null,
  previewTable: null,
  modalColIndex: null,
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

function toast(message, kind = "info") {
  const box = document.createElement("div");
  box.className = `toast ${kind}`;
  box.textContent = message;
  $("#toastContainer").appendChild(box);
  setTimeout(() => box.remove(), 3600);
}

function escapeHtml(val) {
  return String(val ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function fmtNum(n) {
  return new Intl.NumberFormat().format(n);
}

function deepClone(obj) {
  return JSON.parse(JSON.stringify(obj));
}

async function apiJson(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const text = await res.text();
  let json = null;
  try {
    json = text ? JSON.parse(text) : null;
  } catch {
    json = { raw: text };
  }
  if (!res.ok) {
    const detail = json?.detail || json?.raw || `HTTP ${res.status}`;
    throw new Error(detail);
  }
  return json;
}

// ---------------------------------------------------------------------------
// Initialization
// ---------------------------------------------------------------------------

async function init() {
  bindEvents();
  try {
    const [locales, presets] = await Promise.all([
      apiJson("/api/locales"),
      apiJson("/api/presets"),
    ]);
    state.locales = locales;
    state.presets = presets;

    const localeSelect = $("#localeSelect");
    localeSelect.innerHTML = locales
      .map((l) => `<option value="${escapeHtml(l.code)}">${escapeHtml(l.label)}</option>`)
      .join("");

    loadPreset("ecommerce");
    await refreshDbStatus();
    await generatePreview();
    updateCurlPreview();
  } catch (err) {
    toast(`Initialization error: ${err.message}`, "error");
  }
}

function loadPreset(presetKey) {
  const preset = state.presets[presetKey];
  if (!preset) return;
  state.dataset = deepClone(preset.schema);
  state.activeTable = state.dataset.tables[0]?.name || null;
  state.previewTable = state.activeTable;
  syncSidebarControls();
  renderTableList();
  renderSchemaEditor();
  renderERDiagram();
  syncSelectors();
}

function syncSidebarControls() {
  if (!state.dataset) return;
  $("#datasetName").value = state.dataset.name;
  $("#localeSelect").value = state.dataset.locale;
  $("#seedInput").value = state.dataset.seed;
  $("#safeEmailsToggle").checked = Boolean(state.dataset.safe_email_domains);
}

function syncSelectors() {
  const names = state.dataset.tables.map((t) => t.name);
  $("#exportTableSelect").innerHTML =
    `<option value="">All Tables (relational bundle)</option>` +
    names.map((n) => `<option value="${escapeHtml(n)}">${escapeHtml(n)}</option>`).join("");

  const apiTable = $("#apiTable");
  const prev = apiTable.value;
  apiTable.innerHTML = names.map((n) => `<option value="${escapeHtml(n)}">${escapeHtml(n)}</option>`).join("");
  if (names.includes(prev)) apiTable.value = prev;
  updateCurlPreview();
}

function getActiveTableObj() {
  return state.dataset.tables.find((t) => t.name === state.activeTable) || state.dataset.tables[0];
}

// ---------------------------------------------------------------------------
// Rendering: Sidebar & Schema Builder
// ---------------------------------------------------------------------------

function renderTableList() {
  const container = $("#tableList");
  container.innerHTML = state.dataset.tables
    .map((t) => {
      const active = t.name === state.activeTable ? "active" : "";
      return `
        <button class="table-item ${active}" data-table="${escapeHtml(t.name)}">
          <span class="mono">${escapeHtml(t.name)}</span>
          <span class="count-pill">${fmtNum(t.row_count)}</span>
        </button>`;
    })
    .join("");

  container.querySelectorAll(".table-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeTable = btn.dataset.table;
      state.previewTable = btn.dataset.table;
      renderTableList();
      renderSchemaEditor();
      renderPreview();
    });
  });
}

function renderSchemaEditor() {
  const tbl = getActiveTableObj();
  if (!tbl) return;
  $("#editorTableTitle").textContent = `Table: ${tbl.name}`;
  $("#editorTableDesc").textContent = tbl.description || "Customize columns, types, constraints, and relations.";
  $("#editTableName").value = tbl.name;
  $("#editTableRows").value = tbl.row_count;

  const ec = tbl.edge_cases || {};
  $("#edgeToggle").checked = Boolean(ec.inject_edge_cases);
  $("#edgeCount").value = ec.count ?? 3;
  $("#edgeNulls").checked = ec.include_null_records !== false;
  $("#edgeBounds").checked = ec.include_boundary_values !== false;
  $("#edgeUnicode").checked = ec.include_unicode_strings !== false;
  $("#edgeLong").checked = Boolean(ec.include_long_strings);
  $("#edgeZeroNeg").checked = Boolean(ec.include_zero_and_negative);

  const tbody = $("#schemaColumnsBody");
  tbody.innerHTML = tbl.columns
    .map((col, idx) => {
      const badges = [];
      if (col.primary_key) badges.push(`<span class="badge badge-pk">PK</span>`);
      if (col.unique && !col.primary_key) badges.push(`<span class="badge">UQ</span>`);
      if (col.data_type === "foreign_key") {
        badges.push(`<span class="badge badge-fk">FK → ${escapeHtml(col.references_table)}.${escapeHtml(col.references_column)}</span>`);
      }
      if (col.correlation) {
        badges.push(`<span class="badge badge-corr">${escapeHtml(col.correlation.kind)}</span>`);
      }
      if (col.weighted_choices?.length) {
        badges.push(`<span class="badge">Weighted (${col.weighted_choices.length})</span>`);
      }
      if (col.trend && col.trend !== "flat") {
        badges.push(`<span class="badge">Trend: ${escapeHtml(col.trend)}</span>`);
      }
      if (col.constraints?.regex_pattern) {
        badges.push(`<span class="badge mono">${escapeHtml(col.constraints.regex_pattern)}</span>`);
      }

      const typeOptions = DATA_TYPES.map(
        (dt) => `<option value="${dt}" ${col.data_type === dt ? "selected" : ""}>${dt}</option>`
      ).join("");

      return `
        <tr data-idx="${idx}">
          <td><input class="input input-sm mono col-name" value="${escapeHtml(col.name)}" /></td>
          <td><select class="input input-sm mono col-type">${typeOptions}</select></td>
          <td>
            <label class="toggle-chip"><input type="checkbox" class="col-pk" ${col.primary_key ? "checked" : ""} /> PK</label>
            <label class="toggle-chip"><input type="checkbox" class="col-uq" ${col.unique ? "checked" : ""} /> UQ</label>
          </td>
          <td><input class="input input-sm mono col-null" type="number" min="0" max="95" step="1" style="width:68px" value="${col.null_percentage ?? 0}" /></td>
          <td>
            <div style="display:flex;gap:5px;flex-wrap:wrap;align-items:center">
              ${badges.join("") || `<span class="muted small">Default</span>`}
            </div>
          </td>
          <td style="white-space:nowrap">
            <button class="btn btn-ghost btn-xs col-config">Rules</button>
            <button class="btn btn-danger btn-xs col-del">✕</button>
          </td>
        </tr>`;
    })
    .join("");

  tbody.querySelectorAll("tr").forEach((tr) => {
    const idx = Number(tr.dataset.idx);
    const col = tbl.columns[idx];
    tr.querySelector(".col-name").addEventListener("change", (e) => {
      col.name = e.target.value.trim();
      renderERDiagram();
    });
    tr.querySelector(".col-type").addEventListener("change", (e) => {
      col.data_type = e.target.value;
      if (col.data_type === "foreign_key" && !col.references_table) {
        const parent = state.dataset.tables.find((t) => t.name !== tbl.name);
        if (parent) {
          col.references_table = parent.name;
          col.references_column = parent.columns.find((c) => c.primary_key)?.name || parent.columns[0].name;
        }
      }
      renderSchemaEditor();
      renderERDiagram();
    });
    tr.querySelector(".col-pk").addEventListener("change", (e) => {
      col.primary_key = e.target.checked;
      if (col.primary_key) {
        col.null_percentage = 0;
        col.unique = true;
      }
      renderSchemaEditor();
      renderERDiagram();
    });
    tr.querySelector(".col-uq").addEventListener("change", (e) => {
      col.unique = e.target.checked;
    });
    tr.querySelector(".col-null").addEventListener("change", (e) => {
      col.null_percentage = Math.max(0, Math.min(95, Number(e.target.value) || 0));
      col.nullable = col.null_percentage > 0;
    });
    tr.querySelector(".col-config").addEventListener("click", () => openColumnModal(idx));
    tr.querySelector(".col-del").addEventListener("click", () => {
      if (tbl.columns.length <= 1) {
        toast("A table must have at least one column.", "warning");
        return;
      }
      tbl.columns.splice(idx, 1);
      renderSchemaEditor();
      renderERDiagram();
    });
  });
}

// ---------------------------------------------------------------------------
// Column Rules Modal
// ---------------------------------------------------------------------------

function openColumnModal(colIdx) {
  const tbl = getActiveTableObj();
  const col = tbl.columns[colIdx];
  state.modalColIndex = colIdx;
  $("#colModalTitle").textContent = `Rules · ${tbl.name}.${col.name}`;

  const c = col.constraints || {};
  const wcText = (col.weighted_choices || []).map((w) => `${w.value}:${w.weight}`).join("\n");
  const parentOptions = state.dataset.tables
    .filter((t) => t.name !== tbl.name)
    .map((t) => `<option value="${escapeHtml(t.name)}" ${col.references_table === t.name ? "selected" : ""}>${escapeHtml(t.name)}</option>`)
    .join("");

  const corr = col.correlation || { kind: "", source_columns: [], min_offset_days: 1, max_offset_days: 5, multiplier: 1 };

  $("#colModalBody").innerHTML = `
    <div class="grid-2">
      <label class="field"><span>Min Value</span><input id="mMinVal" type="number" step="any" class="input mono" value="${c.min_value ?? ""}" /></label>
      <label class="field"><span>Max Value</span><input id="mMaxVal" type="number" step="any" class="input mono" value="${c.max_value ?? ""}" /></label>
      <label class="field"><span>Date Start</span><input id="mDateStart" type="date" class="input mono" value="${c.date_start ?? ""}" /></label>
      <label class="field"><span>Date End</span><input id="mDateEnd" type="date" class="input mono" value="${c.date_end ?? ""}" /></label>
      <label class="field"><span>Distribution</span>
        <select id="mDist" class="input">
          ${["uniform", "normal", "pareto", "weighted"].map((d) => `<option value="${d}" ${col.distribution === d ? "selected" : ""}>${d}</option>`).join("")}
        </select>
      </label>
      <label class="field"><span>Trend</span>
        <select id="mTrend" class="input">
          ${["flat", "upward", "downward", "seasonal", "spike"].map((t) => `<option value="${t}" ${col.trend === t ? "selected" : ""}>${t}</option>`).join("")}
        </select>
      </label>
    </div>
    <label class="field"><span>Regex Pattern (for <code>regex</code> type)</span>
      <input id="mRegex" type="text" class="input mono" placeholder="ORD-2026-[0-9]{5}" value="${escapeHtml(c.regex_pattern ?? "")}" />
    </label>
    <div class="grid-2">
      <label class="field"><span>Foreign Key Table</span>
        <select id="mFkTable" class="input"><option value="">—</option>${parentOptions}</select>
      </label>
      <label class="field"><span>Foreign Key Column</span>
        <input id="mFkCol" type="text" class="input mono" value="${escapeHtml(col.references_column ?? "")}" placeholder="customer_id" />
      </label>
    </div>
    <label class="field"><span>Weighted Choices (one per line: <code>value:weight</code>)</span>
      <textarea id="mWeighted" class="input code-area" rows="4" placeholder="Completed:70&#10;Pending:20&#10;Cancelled:10">${escapeHtml(wcText)}</textarea>
    </label>
    <div class="grid-2">
      <label class="field"><span>Correlation Rule</span>
        <select id="mCorrKind" class="input">
          <option value="">None</option>
          ${["email_from_names","full_name_from_parts","date_after","status_conditional_date","state_from_city","postal_from_city","multiply","sum","percentage_of","tier_from_amount"].map((k) => `<option value="${k}" ${corr.kind === k ? "selected" : ""}>${k}</option>`).join("")}
        </select>
      </label>
      <label class="field"><span>Source Columns (comma-sep)</span>
        <input id="mCorrSrc" type="text" class="input mono" value="${escapeHtml((corr.source_columns || []).join(", "))}" placeholder="first_name, last_name" />
      </label>
    </div>
  `;
  $("#colModal").classList.remove("hidden");
}

function saveColumnModal() {
  const tbl = getActiveTableObj();
  const col = tbl.columns[state.modalColIndex];
  if (!col) return;
  col.constraints = col.constraints || {};
  const minRaw = $("#mMinVal").value;
  const maxRaw = $("#mMaxVal").value;
  col.constraints.min_value = minRaw === "" ? null : Number(minRaw);
  col.constraints.max_value = maxRaw === "" ? null : Number(maxRaw);
  col.constraints.date_start = $("#mDateStart").value || null;
  col.constraints.date_end = $("#mDateEnd").value || null;
  col.constraints.regex_pattern = $("#mRegex").value.trim() || null;
  col.distribution = $("#mDist").value;
  col.trend = $("#mTrend").value;

  const fkTable = $("#mFkTable").value;
  const fkCol = $("#mFkCol").value.trim();
  if (col.data_type === "foreign_key" || (fkTable && fkCol)) {
    col.references_table = fkTable || null;
    col.references_column = fkCol || null;
  }

  const lines = $("#mWeighted").value.split("\n").map((s) => s.trim()).filter(Boolean);
  col.weighted_choices = lines
    .map((line) => {
      const idx = line.lastIndexOf(":");
      if (idx === -1) return null;
      const valRaw = line.slice(0, idx).trim();
      const weight = Number(line.slice(idx + 1).trim());
      if (!valRaw || Number.isNaN(weight) || weight <= 0) return null;
      let val = valRaw;
      if (valRaw === "true") val = true;
      else if (valRaw === "false") val = false;
      else if (!Number.isNaN(Number(valRaw)) && col.data_type === "integer") val = Number(valRaw);
      return { value: val, weight };
    })
    .filter(Boolean);

  const cKind = $("#mCorrKind").value;
  const cSrc = $("#mCorrSrc").value.split(",").map((s) => s.trim()).filter(Boolean);
  col.correlation = cKind ? { kind: cKind, source_columns: cSrc, min_offset_days: 1, max_offset_days: 5, multiplier: 1 } : null;

  $("#colModal").classList.add("hidden");
  renderSchemaEditor();
  renderERDiagram();
  toast(`Saved rules for ${col.name}`, "success");
}

// ---------------------------------------------------------------------------
// Generation & Preview + Charts
// ---------------------------------------------------------------------------

async function generatePreview(overrideDataset = null) {
  const ds = overrideDataset || state.dataset;
  const limit = Number($("#previewLimit").value) || 50;
  const btn = $("#btnGenerate");
  btn.disabled = true;
  btn.textContent = "Generating...";
  try {
    const res = await apiJson("/api/generate", {
      method: "POST",
      body: JSON.stringify({ dataset: ds, preview_limit: limit }),
    });
    state.previewData = res.tables;
    state.previewStats = res.stats;
    if (!state.previewTable || !res.tables[state.previewTable]) {
      state.previewTable = Object.keys(res.tables)[0];
    }
    renderKPIs();
    renderPreview();
    toast(`Generated ${fmtNum(res.stats.total_rows)} rows in ${res.stats.elapsed_ms} ms`, "success");
  } catch (err) {
    toast(err.message, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "▶ Generate Preview";
  }
}

async function runBenchmark100k() {
  const bench = deepClone(state.dataset);
  bench.tables = [bench.tables[0]];
  bench.tables[0].row_count = 100000;
  toast("Running 100,000-row deterministic benchmark...", "info");
  try {
    const res = await apiJson("/api/generate", {
      method: "POST",
      body: JSON.stringify({ dataset: bench, preview_limit: 50 }),
    });
    state.previewData = res.tables;
    state.previewStats = res.stats;
    state.previewTable = bench.tables[0].name;
    renderKPIs();
    renderPreview();
    toast(`100k benchmark: ${res.stats.elapsed_ms} ms (${fmtNum(res.stats.rows_per_sec)} rows/sec)`, "success");
  } catch (err) {
    toast(err.message, "error");
  }
}

function renderKPIs() {
  const s = state.previewStats;
  if (!s) return;
  $("#kpiTotalRows").textContent = fmtNum(s.total_rows);
  $("#kpiTableSummary").textContent = `Across ${Object.keys(s.tables).length} table(s)`;
  $("#kpiSpeed").textContent = `${fmtNum(s.rows_per_sec)} /s`;
  $("#kpiElapsed").textContent = `Completed in ${s.elapsed_ms} ms`;
  $("#kpiSeed").textContent = s.seed;
  $("#kpiLocale").textContent = s.locale;
  $("#kpiSafety").textContent = s.safe_email_domains ? "RFC 2606 Zero-PII active" : "Demo domain mode";
}

function renderPreview() {
  if (!state.previewData) return;
  const tableNames = Object.keys(state.previewData);
  if (!tableNames.includes(state.previewTable)) state.previewTable = tableNames[0];

  const pills = $("#previewTablePills");
  pills.innerHTML = tableNames
    .map((n) => {
      const total = state.previewStats?.tables?.[n]?.row_count ?? state.previewData[n].length;
      const active = n === state.previewTable ? "active" : "";
      return `<button class="pill-btn ${active}" data-name="${escapeHtml(n)}">${escapeHtml(n)} (${fmtNum(total)})</button>`;
    })
    .join("");
  pills.querySelectorAll(".pill-btn").forEach((b) => {
    b.addEventListener("click", () => {
      state.previewTable = b.dataset.name;
      renderPreview();
    });
  });

  const rows = state.previewData[state.previewTable] || [];
  const query = ($("#previewSearch").value || "").trim().toLowerCase();
  const filtered = query
    ? rows.filter((r) => Object.values(r).some((v) => String(v ?? "").toLowerCase().includes(query)))
    : rows;

  const tschema = state.dataset.tables.find((t) => t.name === state.previewTable);
  const cols = rows.length ? Object.keys(rows[0]) : (tschema?.columns.map((c) => c.name) || []);

  const thead = $("#previewTable thead");
  thead.innerHTML = `<tr>${cols.map((c) => {
    const cdef = tschema?.columns.find((x) => x.name === c);
    const tag = cdef?.primary_key ? ` <span class="badge badge-pk">PK</span>` : cdef?.data_type === "foreign_key" ? ` <span class="badge badge-fk">FK</span>` : "";
    return `<th>${escapeHtml(c)}${tag}</th>`;
  }).join("")}</tr>`;

  const tbody = $("#previewTable tbody");
  tbody.innerHTML = filtered
    .map((r) => `<tr>${cols.map((c) => {
      const v = r[c];
      if (v === null || v === undefined) return `<td><span class="null-chip">NULL</span></td>`;
      const isMono = typeof v === "number" || /^[0-9a-f-]{20,}$/i.test(String(v)) || /^\d{4}-\d{2}-\d{2}/.test(String(v));
      return `<td class="${isMono ? "cell-mono" : ""}" title="${escapeHtml(v)}">${escapeHtml(v)}</td>`;
    }).join("")}</tr>`)
    .join("");

  const totalTableRows = state.previewStats?.tables?.[state.previewTable]?.row_count ?? rows.length;
  $("#previewFooter").textContent = `Showing ${filtered.length} of ${fmtNum(totalTableRows)} total rows in '${state.previewTable}' (seed ${state.previewStats?.seed}).`;

  renderAnalyticsForTable(state.previewTable);
}

function renderAnalyticsForTable(tableName) {
  const tstat = state.previewStats?.tables?.[tableName];
  const chartBox = $("#trendChart");
  const distBox = $("#distributionList");

  if (!tstat) {
    chartBox.innerHTML = `<div class="empty-state">No analytics available.</div>`;
    return;
  }

  // SVG Trend Area Chart
  const series = tstat.trend_series || [];
  if (series.length >= 2) {
    const useSum = series.some((p) => p.value > 0);
    $("#trendMeta").textContent = useSum
      ? `${tstat.trend_date_col} · sum(${tstat.trend_value_col})`
      : `${tstat.trend_date_col} · row volume`;
    const values = series.map((p) => (useSum ? p.value : p.count));
    const maxV = Math.max(...values, 1);
    const w = 520, h = 165, padL = 16, padR = 16, padT = 18, padB = 28;
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;
    const pts = series.map((p, i) => {
      const x = padL + (i / Math.max(1, series.length - 1)) * plotW;
      const y = padT + plotH - ((useSum ? p.value : p.count) / maxV) * plotH;
      return { x, y, label: p.label, v: useSum ? p.value : p.count };
    });
    const linePath = pts.map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const areaPath = `${linePath} L${pts[pts.length - 1].x.toFixed(1)},${(padT + plotH).toFixed(1)} L${pts[0].x.toFixed(1)},${(padT + plotH).toFixed(1)} Z`;

    chartBox.innerHTML = `
      <svg viewBox="0 0 ${w} ${h}" width="100%" height="170" role="img" aria-label="Trend Chart">
        <defs>
          <linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#3b82f6" stop-opacity="0.45"/>
            <stop offset="100%" stop-color="#3b82f6" stop-opacity="0.02"/>
          </linearGradient>
        </defs>
        <path d="${areaPath}" fill="url(#areaGrad)" />
        <path d="${linePath}" fill="none" stroke="#3b82f6" stroke-width="2.5" stroke-linejoin="round" />
        ${pts.map((p) => `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="3.5" fill="#60a5fa"><title>${escapeHtml(p.label)}: ${fmtNum(Math.round(p.v))}</title></circle>`).join("")}
        <text x="${padL}" y="${h - 8}" font-size="10" fill="var(--text-muted)">${escapeHtml(pts[0].label)}</text>
        <text x="${w - padR}" y="${h - 8}" font-size="10" fill="var(--text-muted)" text-anchor="end">${escapeHtml(pts[pts.length - 1].label)}</text>
      </svg>
    `;
  } else {
    $("#trendMeta").textContent = "No date axis";
    chartBox.innerHTML = `<div class="empty-state">Add a <code>date</code> or <code>timestamp</code> column to visualize trend curves.</div>`;
  }

  // Distributions
  const distEntries = Object.entries(tstat.distributions || {});
  if (!distEntries.length) {
    distBox.innerHTML = `<div class="empty-state">No categorical or weighted columns in <strong>${escapeHtml(tableName)}</strong>.</div>`;
  } else {
    distBox.innerHTML = distEntries
      .slice(0, 3)
      .map(([colName, items]) => `
        <div>
          <div class="dist-group-title">${escapeHtml(colName)}</div>
          ${items.map((it) => `
            <div class="dist-row">
              <span title="${escapeHtml(it.label)}" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${escapeHtml(it.label)}</span>
              <div class="dist-track"><div class="dist-fill" style="width:${it.pct}%"></div></div>
              <span class="mono muted" style="text-align:right">${it.pct}%</span>
            </div>`).join("")}
        </div>`)
      .join("");
  }
}

// ---------------------------------------------------------------------------
// Interactive SVG ER Diagram
// ---------------------------------------------------------------------------

function renderERDiagram() {
  const tables = state.dataset.tables;
  const colW = 220, gapX = 70, startX = 24, startY = 28;
  const rowH = 22, hdrH = 32;
  const positions = {};

  tables.forEach((t, i) => {
    const x = startX + (i % 3) * (colW + gapX);
    const y = startY + Math.floor(i / 3) * 320;
    const h = hdrH + t.columns.length * rowH + 10;
    positions[t.name] = { x, y, w: colW, h, cols: t.columns };
  });

  const maxW = Math.max(760, ...Object.values(positions).map((p) => p.x + p.w + 40));
  const maxH = Math.max(340, ...Object.values(positions).map((p) => p.y + p.h + 40));

  const lines = [];
  tables.forEach((t) => {
    const src = positions[t.name];
    t.columns.forEach((c, cIdx) => {
      if (c.data_type === "foreign_key" && c.references_table && positions[c.references_table]) {
        const dst = positions[c.references_table];
        const dstIdx = Math.max(0, dst.cols.findIndex((dc) => dc.name === c.references_column));
        const x1 = src.x;
        const y1 = src.y + hdrH + cIdx * rowH + 11;
        const x2 = dst.x + dst.w;
        const y2 = dst.y + hdrH + dstIdx * rowH + 11;
        const midX = (x1 + x2) / 2;
        lines.push(`<path d="M${x1},${y1} C${midX},${y1} ${midX},${y2} ${x2},${y2}" fill="none" stroke="#8b5cf6" stroke-width="2" stroke-dasharray="5,3" />`);
        lines.push(`<circle cx="${x1}" cy="${y1}" r="3.5" fill="#8b5cf6" />`);
        lines.push(`<circle cx="${x2}" cy="${y2}" r="3.5" fill="#f59e0b" />`);
      }
    });
  });

  const boxes = tables.map((t) => {
    const p = positions[t.name];
    const colRows = t.columns.map((c, i) => {
      const y = p.y + hdrH + i * rowH + 15;
      const badge = c.primary_key ? "PK" : c.data_type === "foreign_key" ? "FK" : "";
      const bColor = c.primary_key ? "#f59e0b" : "#8b5cf6";
      return `
        <text x="${p.x + 12}" y="${y}" font-size="11.5" font-family="ui-monospace,monospace" fill="var(--text)">${escapeHtml(c.name)}</text>
        <text x="${p.x + p.w - 10}" y="${y}" font-size="9.5" text-anchor="end" fill="${badge ? bColor : "var(--text-muted)"}">${badge || escapeHtml(c.data_type)}</text>
      `;
    }).join("");
    return `
      <g>
        <rect x="${p.x}" y="${p.y}" width="${p.w}" height="${p.h}" rx="8" fill="var(--bg-card)" stroke="var(--border)" stroke-width="1.5" />
        <rect x="${p.x}" y="${p.y}" width="${p.w}" height="${hdrH}" rx="8" fill="var(--bg-hover)" />
        <text x="${p.x + 12}" y="${p.y + 20}" font-size="12.5" font-weight="700" fill="var(--text)">${escapeHtml(t.name)}</text>
        <text x="${p.x + p.w - 10}" y="${p.y + 20}" font-size="10" text-anchor="end" fill="var(--text-muted)">${fmtNum(t.row_count)} rows</text>
        ${colRows}
      </g>`;
  }).join("");

  $("#erCanvas").innerHTML = `<svg viewBox="0 0 ${maxW} ${maxH}" width="100%" style="min-height:330px">${lines.join("")}${boxes}</svg>`;
}

// ---------------------------------------------------------------------------
// Database Seeding & One-Click Reset
// ---------------------------------------------------------------------------

async function refreshDbStatus() {
  try {
    const st = await apiJson("/api/db/status");
    const tblText = Object.entries(st.tables || {})
      .map(([k, v]) => `${k}: ${fmtNum(v)}`)
      .join(" · ");
    $("#dbStatusMini").innerHTML = `
      <div><strong>${escapeHtml(st.dataset_name || "Unseeded")}</strong></div>
      <div>Seed: <code>${st.seed ?? "—"}</code> · ${fmtNum(st.total_rows || 0)} rows</div>
      <div class="small muted">${escapeHtml(tblText)}</div>`;
    $("#dbStatusDetail").textContent = JSON.stringify(st, null, 2);
  } catch (err) {
    $("#dbStatusMini").textContent = `Unavailable: ${err.message}`;
  }
}

async function seedDatabaseAction(target = "builtin_sqlite") {
  const externalUrl = $("#externalDbUrl").value.trim();
  const dropExisting = $("#dropExistingToggle").checked;
  try {
    const res = await apiJson("/api/db/seed", {
      method: "POST",
      body: JSON.stringify({
        dataset: state.dataset,
        target,
        external_url: target === "external" ? externalUrl : null,
        drop_existing: dropExisting,
      }),
    });
    toast(`Seeded ${res.dialect} (${fmtNum(res.stats.total_rows)} rows) in ${res.stats.elapsed_ms} ms`, "success");
    await refreshDbStatus();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function resetDemoDbAction() {
  try {
    const res = await apiJson("/api/db/reset", { method: "POST" });
    toast(`Demo DB reset to exact seed ${res.stats.seed} (${fmtNum(res.stats.total_rows)} rows)`, "warning");
    await refreshDbStatus();
  } catch (err) {
    toast(err.message, "error");
  }
}

// ---------------------------------------------------------------------------
// Export Handler
// ---------------------------------------------------------------------------

async function downloadExport(format) {
  const tableName = $("#exportTableSelect").value || null;
  const body = {
    dataset: state.dataset,
    format,
    table_name: tableName,
    sql_dialect: $("#sqlDialect").value,
    include_create_table: $("#sqlCreateTable").checked,
    batch_size: Number($("#sqlBatchSize").value) || 100,
  };
  toast(`Preparing ${format.toUpperCase()} export...`, "info");
  try {
    const res = await fetch("/api/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Export failed (HTTP ${res.status})`);
    }
    const blob = await res.blob();
    const disp = res.headers.get("Content-Disposition") || "";
    const match = disp.match(/filename="([^"]+)"/);
    const filename = match ? match[1] : `demo_dataset.${format}`;
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    toast(`Downloaded ${filename}`, "success");
  } catch (err) {
    toast(err.message, "error");
  }
}

// ---------------------------------------------------------------------------
// Live Mock API Explorer
// ---------------------------------------------------------------------------

function buildMockUrl() {
  const table = $("#apiTable").value || "customers";
  const method = $("#apiMethod").value;
  const recId = $("#apiRecordId").value.trim();
  const params = new URLSearchParams();
  if (method === "GET" && !recId) {
    params.set("page", $("#apiPage").value || "1");
    params.set("limit", $("#apiLimit").value || "10");
    if ($("#apiSearch").value.trim()) params.set("search", $("#apiSearch").value.trim());
  } else if (method === "GET" && recId && $("#apiExpand").checked) {
    params.set("expand", "true");
  }
  const qs = params.toString();
  return `/api/mock/${encodeURIComponent(table)}${recId ? `/${encodeURIComponent(recId)}` : ""}${qs ? `?${qs}` : ""}`;
}

function updateCurlPreview() {
  const url = `${window.location.origin}${buildMockUrl()}`;
  const method = $("#apiMethod").value;
  let cmd = `curl -X ${method} "${url}"`;
  if (method === "POST") cmd += ` -H "Content-Type: application/json" -d '${$("#apiBody").value.replaceAll("\n", " ")}'`;
  $("#curlPreview").textContent = cmd;
  $("#apiBodyWrap").classList.toggle("hidden", method !== "POST");
}

async function sendMockRequest() {
  const url = buildMockUrl();
  const method = $("#apiMethod").value;
  const t0 = performance.now();
  try {
    const opts = { method, headers: { "Content-Type": "application/json" } };
    if (method === "POST") opts.body = $("#apiBody").value;
    const res = await fetch(url, opts);
    const ms = Math.round(performance.now() - t0);
    const text = await res.text();
    let formatted = text;
    try { formatted = JSON.stringify(JSON.parse(text), null, 2); } catch {}
    const badge = $("#apiStatusBadge");
    badge.textContent = `HTTP ${res.status}`;
    badge.className = `badge ${res.ok ? "badge-live" : "badge-err"}`;
    $("#apiLatencyText").textContent = `${ms} ms`;
    $("#apiResponse").textContent = formatted;
  } catch (err) {
    $("#apiStatusBadge").textContent = "ERROR";
    $("#apiStatusBadge").className = "badge badge-err";
    $("#apiResponse").textContent = err.message;
  }
}

async function applySimulation() {
  const latency_ms = Number($("#simLatency").value);
  const error_rate = Number($("#simErrorRate").value) / 100;
  try {
    await apiJson("/api/simulation", {
      method: "POST",
      body: JSON.stringify({ latency_ms, error_rate }),
    });
    toast(`Simulation updated: ${latency_ms}ms latency, ${Math.round(error_rate * 100)}% error rate`, "success");
  } catch (err) {
    toast(err.message, "error");
  }
}

// ---------------------------------------------------------------------------
// Event Wiring
// ---------------------------------------------------------------------------

function bindEvents() {
  // Tabs
  $$(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      $$(".tab").forEach((t) => t.classList.remove("active"));
      $$(".tab-panel").forEach((p) => p.classList.remove("active"));
      tab.classList.add("active");
      $(`#tab-${tab.dataset.tab}`).classList.add("active");
      if (tab.dataset.tab === "er") renderERDiagram();
    });
  });

  // Theme toggle
  $("#btnTheme").addEventListener("click", () => {
    const html = document.documentElement;
    const next = html.dataset.theme === "dark" ? "light" : "dark";
    html.dataset.theme = next;
    $("#themeIcon").textContent = next === "dark" ? "☀" : "☾";
  });

  // Presets & Global Controls
  $("#presetSelect").addEventListener("change", (e) => {
    loadPreset(e.target.value);
    generatePreview();
  });
  $("#datasetName").addEventListener("change", (e) => (state.dataset.name = e.target.value.trim() || "Demo Dataset"));
  $("#localeSelect").addEventListener("change", (e) => {
    state.dataset.locale = e.target.value;
    generatePreview();
  });
  $("#seedInput").addEventListener("change", (e) => {
    state.dataset.seed = Math.max(0, Number(e.target.value) || 0);
  });
  $("#btnRandomSeed").addEventListener("click", () => {
    const seed = Math.floor(Math.random() * 999999);
    state.dataset.seed = seed;
    $("#seedInput").value = seed;
    generatePreview();
  });
  $("#safeEmailsToggle").addEventListener("change", (e) => {
    state.dataset.safe_email_domains = e.target.checked;
  });

  // Tables
  $("#btnAddTable").addEventListener("click", () => {
    const idx = state.dataset.tables.length + 1;
    const name = `custom_table_${idx}`;
    state.dataset.tables.push({
      name,
      row_count: 50,
      description: "Custom synthetic table.",
      columns: [
        { name: "id", data_type: "sequence", primary_key: true, unique: true, nullable: false, null_percentage: 0, constraints: { start_at: 1, step: 1 } },
        { name: "name", data_type: "full_name", primary_key: false, unique: false, nullable: false, null_percentage: 0, constraints: {} },
        { name: "email", data_type: "email", primary_key: false, unique: true, nullable: false, null_percentage: 0, constraints: {} },
        { name: "created_at", data_type: "date", primary_key: false, unique: false, nullable: false, null_percentage: 0, constraints: {} },
      ],
      edge_cases: { inject_edge_cases: false, count: 2 },
    });
    state.activeTable = name;
    renderTableList();
    renderSchemaEditor();
    renderERDiagram();
    syncSelectors();
  });

  $("#editTableName").addEventListener("change", (e) => {
    const tbl = getActiveTableObj();
    const next = e.target.value.trim();
    if (!tbl || !next) return;
    const old = tbl.name;
    tbl.name = next;
    state.dataset.tables.forEach((other) => {
      other.columns.forEach((c) => {
        if (c.references_table === old) c.references_table = next;
      });
    });
    state.activeTable = next;
    state.previewTable = next;
    renderTableList();
    renderSchemaEditor();
    renderERDiagram();
    syncSelectors();
  });

  $("#editTableRows").addEventListener("change", (e) => {
    const tbl = getActiveTableObj();
    if (!tbl) return;
    tbl.row_count = Math.max(1, Math.min(250000, Number(e.target.value) || 50));
    renderTableList();
  });

  $("#btnAddColumn").addEventListener("click", () => {
    const tbl = getActiveTableObj();
    tbl.columns.push({
      name: `col_${tbl.columns.length + 1}`,
      data_type: "string",
      primary_key: false,
      unique: false,
      nullable: false,
      null_percentage: 0,
      constraints: {},
      distribution: "uniform",
      weighted_choices: [],
      trend: "flat",
      trend_strength: 0.65,
    });
    renderSchemaEditor();
  });

  $("#btnDeleteTable").addEventListener("click", () => {
    if (state.dataset.tables.length <= 1) {
      toast("Dataset must keep at least one table.", "warning");
      return;
    }
    const target = state.activeTable;
    state.dataset.tables = state.dataset.tables.filter((t) => t.name !== target);
    state.activeTable = state.dataset.tables[0].name;
    renderTableList();
    renderSchemaEditor();
    renderERDiagram();
    syncSelectors();
  });

  // Edge-case controls
  ["#edgeToggle", "#edgeCount", "#edgeNulls", "#edgeBounds", "#edgeUnicode", "#edgeLong", "#edgeZeroNeg"].forEach((id) => {
    $(id).addEventListener("change", () => {
      const tbl = getActiveTableObj();
      tbl.edge_cases = {
        inject_edge_cases: $("#edgeToggle").checked,
        count: Math.max(0, Math.min(100, Number($("#edgeCount").value) || 0)),
        include_null_records: $("#edgeNulls").checked,
        include_boundary_values: $("#edgeBounds").checked,
        include_unicode_strings: $("#edgeUnicode").checked,
        include_long_strings: $("#edgeLong").checked,
        include_zero_and_negative: $("#edgeZeroNeg").checked,
      };
    });
  });

  // Primary Actions
  $("#btnGenerate").addEventListener("click", () => generatePreview());
  $("#btnBenchmark").addEventListener("click", runBenchmark100k);
  $("#btnSeedDb").addEventListener("click", () => seedDatabaseAction("builtin_sqlite"));
  $("#btnSeedDbPanel").addEventListener("click", () => seedDatabaseAction($("#seedTarget").value));
  $("#btnResetDb").addEventListener("click", resetDemoDbAction);
  $("#btnResetDb2").addEventListener("click", resetDemoDbAction);
  $("#btnResetDbPanel").addEventListener("click", resetDemoDbAction);

  // Preview filters
  $("#previewSearch").addEventListener("input", renderPreview);
  $("#previewLimit").addEventListener("change", () => generatePreview());

  // Seed target toggle
  $("#seedTarget").addEventListener("change", (e) => {
    $("#externalUrlField").classList.toggle("hidden", e.target.value !== "external");
  });

  // Exports
  $$(".export-btn").forEach((btn) => {
    btn.addEventListener("click", () => downloadExport(btn.dataset.format));
  });

  // Mock API Explorer
  ["#apiMethod", "#apiTable", "#apiRecordId", "#apiSearch", "#apiPage", "#apiLimit", "#apiExpand", "#apiBody"].forEach((id) => {
    $(id).addEventListener("input", updateCurlPreview);
    $(id).addEventListener("change", updateCurlPreview);
  });
  $("#btnApiSend").addEventListener("click", sendMockRequest);
  $("#btnCopyCurl").addEventListener("click", async () => {
    await navigator.clipboard.writeText($("#curlPreview").textContent);
    toast("Copied cURL command", "success");
  });
  $("#simLatency").addEventListener("input", (e) => ($("#simLatencyLabel").textContent = `${e.target.value} ms`));
  $("#simErrorRate").addEventListener("input", (e) => ($("#simErrorLabel").textContent = `${e.target.value}%`));
  $("#btnApplySim").addEventListener("click", applySimulation);

  // Modal
  $("#btnCloseModal").addEventListener("click", () => $("#colModal").classList.add("hidden"));
  $("#btnCancelModal").addEventListener("click", () => $("#colModal").classList.add("hidden"));
  $("#btnSaveModal").addEventListener("click", saveColumnModal);
  $(".modal-backdrop").addEventListener("click", () => $("#colModal").classList.add("hidden"));
}

init();
