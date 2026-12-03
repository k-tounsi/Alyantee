let chartDaily = null, chartShifts = null, chartFasi = null;
let CURRENT_LANG = localStorage.getItem("mes_bi_lang") || "fr";
let T = {};
let LAST_OVERVIEW = null, LAST_BOXES = null, LAST_LT = null;

function tr(path, fallback = "") {
    const parts = path.split(".");
    let cur = T;
    for (const p of parts) {
        if (cur && typeof cur === "object" && p in cur) cur = cur[p];
        else return fallback || path;
    }
    return cur;
}

async function setLanguage(lang) {
    CURRENT_LANG = lang;
    localStorage.setItem("mes_bi_lang", lang);
    document.documentElement.lang = lang;
    const res = await fetch(`/api/i18n/${lang}`);
    T = await res.json();

    document.querySelectorAll("[data-i18n]").forEach(el => {
        const key = el.getAttribute("data-i18n");
        el.textContent = tr(key, el.textContent);
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach(el => {
        const key = el.getAttribute("data-i18n-placeholder");
        el.setAttribute("placeholder", tr(key, el.getAttribute("placeholder")));
    });

    if (LAST_OVERVIEW) renderOverview(LAST_OVERVIEW);
    if (LAST_BOXES) renderBoxes(LAST_BOXES);
    if (LAST_LT) renderLeadTime(LAST_LT);
}

let sharedFilters = new URLSearchParams();

function getFilterQuery() {
    const params = new URLSearchParams(sharedFilters);
    const barcode = params.get("barcode");
    if (barcode) {
        params.delete("barcode");
        params.set("exact_barcode", barcode);
    }
    params.set("lang", CURRENT_LANG);
    params.set("turno", document.getElementById("fTurno").value);
    params.set("famiglia", document.getElementById("fFamiglia").value);
    params.set("postazione", document.getElementById("fPostazione").value);
    return params;
}

let activeAnalyticsRequest;
const loadedAnalytics = new Map();

function dateQuery() {
    return new URLSearchParams({
        data_da: sharedFilters.get("start") ?? "",
        data_a: sharedFilters.get("end") ?? "",
    });
}

let filterRequest;
async function initFilters() {
    filterRequest?.abort();
    const controller = new AbortController();
    filterRequest = controller;
    const status = document.getElementById("filterStatus");
    status.textContent = tr("filters.loading", "Loading filter options…");
    try {
        const response = await fetch(`/api/filters?${dateQuery()}`, { signal: controller.signal });
        if (!response.ok) throw new Error(response.status);
        const opts = await response.json();
        if (controller.signal.aborted) return;
        const fill = (id, list) => {
            const select = document.getElementById(id);
            const selected = select.value;
            const values = new Set(list.map(String));
            if (selected) values.add(selected);
            select.replaceChildren(select.options[0], ...Array.from(values, value => new Option(value, value)));
            select.value = selected;
        };
        fill("fFamiglia", opts.famiglie);
        fill("fPostazione", opts.postazioni);
        status.textContent = "";
    } catch (error) {
        if (!controller.signal.aborted) status.textContent = tr("filters.load_error", "Filter options are unavailable. Apply the date range to retry.");
    }
}

async function loadActiveAnalytics(force = false) {
    const tab = document.querySelector("#mainTabs .nav-link.active")?.dataset.bsTarget;
    if (tab === "#tabDeclarations") return;

    const query = getFilterQuery();
    let endpoint = "overview";
    if (tab === "#tabBoxes") {
        endpoint = "boxes";
        query.set("stato_box", document.getElementById("fStatoBox").value);
    } else if (tab === "#tabLeadTime") {
        endpoint = "lead-time";
    }

    const url = `/api/${endpoint}?${query}`;
    activeAnalyticsRequest?.abort();
    const controller = new AbortController();
    activeAnalyticsRequest = controller;
    const status = document.getElementById("analyticsStatus");
    status.textContent = "";
    if (!force && loadedAnalytics.get(endpoint) === url) return;

    status.textContent = tr("analytics.loading", "Loading dashboard data…");
    try {
        const response = await fetch(url, { signal: controller.signal });
        if (!response.ok) throw new Error(response.status);
        const data = await response.json();
        if (controller.signal.aborted) return;
        if (endpoint === "boxes") {
            LAST_BOXES = data;
            renderBoxes(data);
        } else if (endpoint === "lead-time") {
            LAST_LT = data;
            renderLeadTime(data);
        } else {
            LAST_OVERVIEW = data;
            renderOverview(data);
        }
        loadedAnalytics.set(endpoint, url);
        status.textContent = "";
    } catch (error) {
        if (!controller.signal.aborted) status.textContent = tr("analytics.load_error", "Dashboard data is unavailable. Try applying a shorter date range.");
    }
}


function renderOverview(data) {
    const k = data.kpis;
    const cards = [
        [tr("kpis.open_orders"), k.ordini_aperti, "primary"],
        [tr("kpis.closed_orders"), k.ordini_chiusi, "success"],
        [tr("kpis.good_covers"), Number(k.fodere_buone || 0).toLocaleString(CURRENT_LANG), "info"],
        [tr("kpis.scrap_covers"), Number(k.fodere_scarto || 0).toLocaleString(CURRENT_LANG), "danger"],
        [tr("kpis.dual_barcodes"), Number(k.doppi_barcode_letti || 0).toLocaleString(CURRENT_LANG), "secondary"],
        [tr("kpis.efficiency_pct"), (k.efficienza_pct || 0) + "%", "warning"],
        [tr("kpis.active_boxes"), k.box_attivi_periodo, "dark"],
        [tr("kpis.active_stations"), k.postazioni_attive, "primary"]
    ];
    document.getElementById("kpiContainer").innerHTML = cards.map(([t, v, c]) => `
        <div class="col-md-3 col-sm-6">
            <div class="bg-white p-2 rounded shadow-sm border-start border-4 border-${c}">
                <div class="text-muted small fw-bold text-uppercase">${t}</div>
                <div class="fs-5 fw-bolder">${v ?? 0}</div>
            </div>
        </div>
    `).join("");

    if (chartDaily) chartDaily.destroy();
    chartDaily = new ApexCharts(document.querySelector("#chartDaily"), {
        chart: { type: "area", height: 290, toolbar: { show: false } },
        series: [
            { name: tr("overview.series_good"), data: data.daily.map(d => Number(d.buone)) },
            { name: tr("overview.series_scrap"), data: data.daily.map(d => Number(d.scarti)) }
        ],
        xaxis: { categories: data.daily.map(d => d.giorno) },
        colors: ["#0d9488", "#dc2626"],
        dataLabels: { enabled: false }
    });
    chartDaily.render();

    if (chartShifts) chartShifts.destroy();
    chartShifts = new ApexCharts(document.querySelector("#chartShifts"), {
        chart: { type: "donut", height: 290 },
        series: data.shifts.map(s => Number(s.buone)),
        labels: data.shifts.map(s => tr("overview.shift_prefix") + s.TURNO)
    });
    chartShifts.render();

    document.querySelector("#tblPostazioni tbody").innerHTML = data.postazioni.map(p => `
        <tr>
            <td class="fw-bold">${p.postazione}</td>
            <td>${p.reparto || "-"}</td>
            <td class="text-success fw-bold">${p.fodere_buone}</td>
            <td class="text-danger">${p.fodere_scarto}</td>
            <td>${p.box_lavorati}</td>
            <td>${p.operatori}</td>
        </tr>
    `).join("");

    document.querySelector("#tblOperatori tbody").innerHTML = data.operatori.map(o => `
        <tr>
            <td class="fw-bold">${o.operatore}</td>
            <td class="text-success">${o.fodere_buone}</td>
            <td class="text-danger">${o.fodere_scarto}</td>
            <td>${o.box_gestiti}</td>
            <td><span class="badge bg-primary">${o.efficienza}%</span></td>
        </tr>
    `).join("");

    if (chartFasi) chartFasi.destroy();
    chartFasi = new ApexCharts(document.querySelector("#chartFasi"), {
        chart: { type: "bar", height: 320 },
        series: [{ name: tr("operators.series_good_qty"), data: data.fasi.map(f => Number(f.qta_buona)) }],
        xaxis: { categories: data.fasi.map(f => tr("operators.phase_prefix") + f.fase) }
    });
    chartFasi.render();
}

function getBoxStateLabel(code) {
    const map = {
        "IN_LAVORAZIONE": tr("boxes.state_in_progress"),
        "COMPLETATO_REGOLARE": tr("boxes.state_completed"),
        "ETICHETTA_MANUALE_INCOMPLETO": tr("boxes.state_manual_incomplete"),
        "SOSPESO": tr("boxes.state_suspended"),
        "APERTO_NON_CHIUSO": tr("boxes.state_open_unclosed")
    };
    return map[code] || code;
}

function renderBoxes(data) {
    const s = data.summary;
    document.getElementById("boxKpiContainer").innerHTML = `
        <div class="col-md-3"><div class="bg-white p-2 rounded shadow-sm border-start border-4 border-primary"><small class="text-muted fw-bold">${tr("boxes.kpi_total")}</small><div class="fs-5 fw-bold">${s.totale_box}</div></div></div>
        <div class="col-md-3"><div class="bg-white p-2 rounded shadow-sm border-start border-4 border-info"><small class="text-muted fw-bold">${tr("boxes.kpi_in_progress")}</small><div class="fs-5 fw-bold text-info">${s.in_lavorazione}</div></div></div>
        <div class="col-md-3"><div class="bg-white p-2 rounded shadow-sm border-start border-4 border-success"><small class="text-muted fw-bold">${tr("boxes.kpi_completed")}</small><div class="fs-5 fw-bold text-success">${s.completati_regolari}</div></div></div>
        <div class="col-md-3"><div class="bg-white p-2 rounded shadow-sm border-start border-4 border-danger"><small class="text-muted fw-bold">${tr("boxes.kpi_manual_incomplete")}</small><div class="fs-5 fw-bold text-danger">${s.etichetta_manuale_incompleti}</div></div></div>
    `;

    const badgeMap = {
        "IN_LAVORAZIONE": "bg-info text-dark",
        "COMPLETATO_REGOLARE": "bg-success",
        "ETICHETTA_MANUALE_INCOMPLETO": "bg-danger",
        "SOSPESO": "bg-warning text-dark",
        "APERTO_NON_CHIUSO": "bg-secondary"
    };

    document.querySelector("#tblBoxes tbody").innerHTML = data.boxes.map(b => {
        const lottoLabel = b.codice_lotto || tr("boxes.in_progress_label");
        return `
        <tr>
            <td class="fw-bold">${lottoLabel}</td>
            <td>${b.ordine}</td>
            <td>${b.famiglia}</td>
            <td>${b.articolo || "-"}</td>
            <td>${b.postazione || "-"}</td>
            <td>${b.target_box}</td>
            <td class="fw-bold text-success">${b.fodere_buone}</td>
            <td><span class="badge bg-dark">${b.doppi_barcode}</span></td>
            <td><span class="badge ${badgeMap[b.stato_box] || 'bg-secondary'}">${getBoxStateLabel(b.stato_box)}</span></td>
            <td><button class="btn btn-xs btn-outline-primary py-0 px-2" onclick="openBoxModal('${b.GUID_LOTTO}', '${lottoLabel}')">${tr("boxes.btn_detail")}</button></td>
        </tr>
    `}).join("");
}

async function openBoxModal(guid, lotto) {
    document.getElementById("modalBoxTitle").textContent = `${lotto} (${guid})`;
    const res = await fetch(`/api/boxes/${guid}`);
    const data = await res.json();
    document.querySelector("#tblBoxItems tbody").innerHTML = data.items.map(i => {
        const outcomeLabel = tr(`outcomes.${i.esito}`, i.esito);
        return `
        <tr>
            <td>${i.data}</td>
            <td>${i.turno}</td>
            <td>${i.postazione || "-"}</td>
            <td>${i.operatore || "-"}</td>
            <td>${i.fase || "-"}</td>
            <td class="fw-bold font-monospace">${i.barcode_fodera}</td>
            <td class="fw-bold font-monospace text-primary">${i.doppio_barcode || "-"}</td>
            <td>${i.tipo_doppio || "-"}</td>
            <td><span class="badge ${i.esito === 'BUONA' ? 'bg-success' : (i.esito === 'SCARTO' ? 'bg-danger' : 'bg-warning text-dark')}">${outcomeLabel}</span></td>
        </tr>
    `}).join("");
    new bootstrap.Modal(document.getElementById("modalBoxDetail")).show();
}

function renderLeadTime(data) {
    const k = data.kpis;
    document.getElementById("ltKpiContainer").innerHTML = `
        <div class="col-md-3"><div class="bg-white p-2 rounded shadow-sm border-start border-4 border-primary"><small class="text-muted fw-bold">${tr("lead_time.kpi_completed")}</small><div class="fs-5 fw-bold">${k.completati}</div></div></div>
        <div class="col-md-3"><div class="bg-white p-2 rounded shadow-sm border-start border-4 border-info"><small class="text-muted fw-bold">${tr("lead_time.kpi_avg")}</small><div class="fs-5 fw-bold">${k.medio_ore} ${tr("lead_time.unit_hours")} (${k.medio_min} ${tr("lead_time.unit_min")})</div></div></div>
        <div class="col-md-3"><div class="bg-white p-2 rounded shadow-sm border-start border-4 border-success"><small class="text-muted fw-bold">${tr("lead_time.kpi_min")}</small><div class="fs-5 fw-bold">${k.min_min} ${tr("lead_time.unit_min")}</div></div></div>
        <div class="col-md-3"><div class="bg-white p-2 rounded shadow-sm border-start border-4 border-danger"><small class="text-muted fw-bold">${tr("lead_time.kpi_max")}</small><div class="fs-5 fw-bold">${k.max_ore} ${tr("lead_time.unit_hours")}</div></div></div>
    `;
    document.querySelector("#tblLeadTime tbody").innerHTML = data.rows.map(r => `
        <tr>
            <td class="fw-bold font-monospace">${r.barcode}</td>
            <td>${r.ordine}</td>
            <td>${r.famiglia}</td>
            <td>${r.prima_fase}</td>
            <td>${r.fase_99}</td>
            <td class="fw-bold text-primary">${r.minuti}</td>
            <td>${r.ore}</td>
        </tr>
    `).join("");
}

let declarationPages = [null];
let nextDeclarationPage = null;
let declarationQuery = new URLSearchParams();
let declarationRequest;

async function loadDeclarations(pages = declarationPages, filters = declarationQuery) {
    declarationRequest?.abort();
    const request = new AbortController();
    declarationRequest = request;
    const status = document.getElementById("declarationStatus");
    const previous = document.getElementById("declarationPrevious");
    const next = document.getElementById("declarationNext");
    previous.disabled = next.disabled = true;
    status.textContent = tr("declarations.loading", "Loading declarations...");
    try {
        const before = pages[pages.length - 1];
        const query = new URLSearchParams(filters);
        if (before !== null) query.set("before", before);
        const response = await fetch("/api/declarations?" + query, { signal: request.signal });
        if (!response.ok) throw new Error(response.status);
        const data = await response.json();
        const fields = ["id", "declared_at", "production_order", "department", "phase", "barcode", "good", "scrap"];
        const rows = data.rows.map(record => {
            const row = document.createElement("tr");
            for (const field of fields) {
                row.insertCell().textContent = record[field] ?? "";
            }
            return row;
        });
        document.querySelector("#tblDeclarations tbody").replaceChildren(...rows);
        declarationPages = pages;
        declarationQuery = filters;
        nextDeclarationPage = data.next;
        status.textContent = rows.length
            ? `${tr("declarations.page", "Page")} ${pages.length}`
            : tr("declarations.empty", "No declarations found.");
    } catch (error) {
        if (request.signal.aborted) return;
        status.textContent = tr("declarations.error", "Could not load production declarations.");
    } finally {
        if (request.signal.aborted) return;
        previous.disabled = declarationPages.length === 1;
        next.disabled = nextDeclarationPage === null;
    }
}

document.addEventListener("DOMContentLoaded", async () => {
    const cfg = await fetch("/api/config/public").then(r => r.json());
    document.getElementById("dbBadge").textContent = `${cfg.server} / ${cfg.database}`;

    const savedLang = localStorage.getItem("mes_bi_lang") || cfg.default_lang || "fr";
    const langSel = document.getElementById("langSelector");
    langSel.value = savedLang;
    await setLanguage(savedLang);

    langSel.addEventListener("change", async (e) => {
        await setLanguage(e.target.value);
    });

    const declarationForm = document.getElementById("declarationFilters");
    declarationForm.addEventListener("submit", event => {
        event.preventDefault();
        const fields = new FormData(declarationForm);
        const start = declarationForm.elements.start;
        const end = declarationForm.elements.end;
        if (start.value && end.value && start.value > end.value) {
            end.setCustomValidity(tr("declarations.date_error", "The end date must be on or after the start date."));
            end.reportValidity();
            end.setCustomValidity("");
            return;
        }
        const filters = new URLSearchParams();
        for (const [name, value] of fields) {
            if (value.trim()) filters.set(name, value.trim());
        }
        applySharedFilters(filters);
    });
    declarationForm.addEventListener("reset", event => {
        event.preventDefault();
        for (const input of declarationForm.querySelectorAll("input")) input.value = "";
        applySharedFilters(new URLSearchParams());
    });
    document.getElementById("declarationPrevious").addEventListener("click", () => {
        loadDeclarations(declarationPages.slice(0, -1));
    });
    document.getElementById("declarationNext").addEventListener("click", () => {
        if (nextDeclarationPage !== null) loadDeclarations([...declarationPages, nextDeclarationPage]);
    });
    const today = new Date();
    const date = [
        today.getFullYear(), String(today.getMonth() + 1).padStart(2, "0"),
        String(today.getDate()).padStart(2, "0"),
    ].join("-");
    declarationForm.elements.start.defaultValue = date;
    declarationForm.elements.end.defaultValue = date;
    declarationForm.elements.start.value = date;
    declarationForm.elements.end.value = date;
    sharedFilters = new URLSearchParams({ start: date, end: date });
    loadDeclarations([null], sharedFilters);

    function applySharedFilters(filters) {
        sharedFilters = filters;
        if (document.querySelector("#tabDeclarations.active")) {
            loadDeclarations([null], sharedFilters);
        } else {
            refreshFilterOptions();
            loadActiveAnalytics();
        }
    }
    let filterDates;
    function refreshFilterOptions() {
        const dates = dateQuery().toString();
        if (filterDates !== dates || document.getElementById("filterStatus").textContent) {
            filterDates = dates;
            initFilters();
        }
    }
    document.getElementById("mainTabs").addEventListener("shown.bs.tab", event => {
        const declarationsSelected = event.target.dataset.bsTarget === "#tabDeclarations";
        document.getElementById("analyticsFilters").hidden = declarationsSelected;
        if (declarationsSelected) {
            activeAnalyticsRequest?.abort();
            if (declarationQuery.toString() !== sharedFilters.toString()) loadDeclarations([null], sharedFilters);
            return;
        }
        refreshFilterOptions();
        loadActiveAnalytics();
    });
    document.getElementById("btnApply").addEventListener("click", () => {
        refreshFilterOptions();
        loadActiveAnalytics();
    });
    document.getElementById("fStatoBox").addEventListener("change", () => loadActiveAnalytics());
    document.getElementById("btnRefresh").addEventListener("click", async () => {
        if (document.querySelector("#tabDeclarations.active")) {
            await loadDeclarations([null], sharedFilters);
            return;
        }
        await fetch("/api/cache/flush", { method: "POST" });
        await loadActiveAnalytics(true);
    });
    document.getElementById("btnExportExcel").addEventListener("click", () => {
        window.location.href = `/api/export/excel?${getFilterQuery()}`;
    });
});
