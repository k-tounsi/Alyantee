from datetime import date, timedelta
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from app.database import CONFIG, flush_cache, query_all
from app.i18n import get_locale
from app.services.analytics import (
    get_filter_options,
    get_overview_data,
    get_boxes_analysis,
    get_box_drilldown,
    get_lead_time_phase99,
)
from app.services.excel_export import build_enterprise_excel

BASE_DIR = Path(__file__).resolve().parent.parent
app = FastAPI(title="ALYANTE MES INTELLIGENCE 2.0", version="2.2.0")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

@app.get("/", response_class=HTMLResponse)
def index():
    html_file = BASE_DIR / "templates" / "index.html"
    return html_file.read_text(encoding="utf-8")

@app.get("/api/config/public")
def api_public_config():
    return {
        "default_lang": CONFIG.get("default_lang", "fr"),
        "server": CONFIG["db"]["server"],
        "database": CONFIG["db"]["database"]
    }

@app.get("/api/i18n/{lang}")
def api_i18n(lang: str):
    return get_locale(lang)

@app.get("/api/filters")
def api_filters(data_da: str = "", data_a: str = ""):
    return get_filter_options(data_da, data_a)

@app.get("/api/declarations")
def api_declarations(
    before: int | None = Query(default=None, ge=0),
    start: date | None = None,
    end: date | None = None,
    order: str = Query(default="", max_length=100),
    barcode: str = Query(default="", max_length=100),
    department: str = Query(default="", max_length=100),
    phase: str = Query(default="", max_length=100),
):
    if start and end and start > end:
        raise HTTPException(status_code=422, detail="The start date must be on or before the end date.")

    conditions = []
    params = []
    if before is not None:
        conditions.append("D.CDAV30_ID < ?")
        params.append(before)
    if start:
        conditions.append("D.CDAV30_DATA >= ?")
        params.append(start)
    if end and end < date.max:
        conditions.append("D.CDAV30_DATA < ?")
        params.append(end + timedelta(days=1))

    for value, column in (
        (order, "CAST(D.CDAV30_NUMREG_CO99 AS VARCHAR(100))"),
        (barcode, "D.CDAV30_BARCODE"),
        (department, "CAST(D.CDAV30_REPARTO_PD07 AS VARCHAR(100))"),
        (phase, "CAST(D.CDAV30_FASE_PD12 AS VARCHAR(100))"),
    ):
        if value.strip():
            conditions.append(f"{column} = ?")
            params.append(value.strip())

    filters = "".join(f" AND {condition}" for condition in conditions)

    rows = query_all(f"""
        SELECT TOP (101)
            D.CDAV30_ID AS id,
            D.CDAV30_DATA AS declared_at,
            D.CDAV30_NUMREG_CO99 AS production_order,
            D.CDAV30_REPARTO_PD07 AS department,
            D.CDAV30_FASE_PD12 AS phase,
            D.CDAV30_BARCODE AS barcode,
            D.CDAV30_QTABUONA AS good,
            D.CDAV30_QTASCARTO AS scrap
        FROM dbo.CDAV30_DICHIARAZIONI D
        WHERE EXISTS (
            SELECT 1 FROM dbo.CDAV01_CONFIG C
            WHERE C.CDAV01_CODICE = 1 AND C.CDAV01_DITTA_CG18 = D.CDAV30_DITTA_CG18
        )
        {filters}
        ORDER BY D.CDAV30_ID DESC
    """, params, cache_ttl=0)
    page = rows[:100]
    return {
        "rows": [{**row, "id": str(int(row["id"]))} for row in page],
        "next": str(int(page[-1]["id"])) if len(rows) > 100 else None,
    }


def common_filters(
    start: date | None = None,
    end: date | None = None,
    order: str = Query(default="", max_length=100),
    exact_barcode: str = Query(default="", max_length=100),
    department: str = Query(default="", max_length=100),
    phase: str = Query(default="", max_length=100),
):
    if start and end and start > end:
        raise HTTPException(status_code=422, detail="The start date must be on or before the end date.")

    filters = {
        "data_da": start.isoformat() if start else "",
        "data_a": end.isoformat() if end and end < date.max else "",
        "order": order.strip(),
        "exact_barcode": exact_barcode.strip(),
        "department": department.strip(),
        "phase": phase.strip(),
    }
    return filters if any(filters.values()) else {}


@app.get("/api/overview")
def api_overview(
    data_da: str = "",
    data_a: str = "",
    turno: str = "",
    famiglia: str = "",
    reparto: str = "",
    postazione: str = "",
    fase: str = "",
    ordine: str = "",
    barcode: str = "",
    common: dict = Depends(common_filters),
):
    filters = {
        "data_da": data_da, "data_a": data_a, "turno": turno,
        "famiglia": famiglia, "reparto": reparto, "postazione": postazione,
        "fase": fase, "ordine": ordine, "barcode": barcode
    }
    filters.update(common)
    return get_overview_data(filters)

@app.get("/api/boxes")
def api_boxes(
    data_da: str = "",
    data_a: str = "",
    famiglia: str = "",
    stato_box: str = "",
    common: dict = Depends(common_filters),
):
    return get_boxes_analysis(data_da, data_a, famiglia, stato_box, declaration_filters=common)

@app.get("/api/boxes/{guid_lotto}")
def api_box_detail(guid_lotto: str):
    return {"guid_lotto": guid_lotto, "items": get_box_drilldown(guid_lotto)}

@app.get("/api/lead-time")
def api_lead_time(
    data_da: str = "",
    data_a: str = "",
    famiglia: str = "",
    common: dict = Depends(common_filters),
):
    filters = {"data_da": data_da, "data_a": data_a, **common}
    return get_lead_time_phase99(famiglia=famiglia, **filters)

@app.post("/api/cache/flush")
def api_flush():
    flush_cache()
    return {"status": "ok"}

@app.get("/api/export/excel")
def api_export_excel(
    lang: str = "fr",
    data_da: str = "",
    data_a: str = "",
    turno: str = "",
    famiglia: str = "",
    reparto: str = "",
    postazione: str = "",
    fase: str = "",
    ordine: str = "",
    barcode: str = "",
    common: dict = Depends(common_filters),
):
    t = get_locale(lang)
    filters = {
        "data_da": data_da, "data_a": data_a, "turno": turno,
        "famiglia": famiglia, "reparto": reparto, "postazione": postazione,
        "fase": fase, "ordine": ordine, "barcode": barcode
    }
    filters.update(common)
    overview = get_overview_data(filters)
    boxes = get_boxes_analysis(data_da, data_a, famiglia, declaration_filters=common)
    stream = build_enterprise_excel(overview, boxes, filters, t)
    filename = f"ALYANTE_MES_BI_{lang.upper()}_{filters['data_da'] or 'all'}_{filters['data_a'] or 'all'}.xlsx"
    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )
