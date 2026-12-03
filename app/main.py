from pathlib import Path
from fastapi import FastAPI, Query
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
def api_declarations(before: int | None = Query(default=None, ge=0)):
    boundary = "AND D.CDAV30_ID < ?" if before is not None else ""
    params = [before] if before is not None else []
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
        {boundary}
        ORDER BY D.CDAV30_ID DESC
    """, params, cache_ttl=0)
    page = rows[:100]
    return {
        "rows": [{**row, "id": str(int(row["id"]))} for row in page],
        "next": str(int(page[-1]["id"])) if len(rows) > 100 else None,
    }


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
):
    filters = {
        "data_da": data_da, "data_a": data_a, "turno": turno,
        "famiglia": famiglia, "reparto": reparto, "postazione": postazione,
        "fase": fase, "ordine": ordine, "barcode": barcode
    }
    return get_overview_data(filters)

@app.get("/api/boxes")
def api_boxes(
    data_da: str = "",
    data_a: str = "",
    famiglia: str = "",
    stato_box: str = "",
):
    return get_boxes_analysis(data_da, data_a, famiglia, stato_box)

@app.get("/api/boxes/{guid_lotto}")
def api_box_detail(guid_lotto: str):
    return {"guid_lotto": guid_lotto, "items": get_box_drilldown(guid_lotto)}

@app.get("/api/lead-time")
def api_lead_time(
    data_da: str = "",
    data_a: str = "",
    famiglia: str = "",
):
    return get_lead_time_phase99(data_da, data_a, famiglia)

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
):
    t = get_locale(lang)
    filters = {
        "data_da": data_da, "data_a": data_a, "turno": turno,
        "famiglia": famiglia, "reparto": reparto, "postazione": postazione,
        "fase": fase, "ordine": ordine, "barcode": barcode
    }
    overview = get_overview_data(filters)
    boxes = get_boxes_analysis(data_da, data_a, famiglia)
    stream = build_enterprise_excel(overview, boxes, filters, t)
    filename = f"ALYANTE_MES_BI_{lang.upper()}_{data_da or 'all'}_{data_a or 'all'}.xlsx"
    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )
