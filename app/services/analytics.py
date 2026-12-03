from app.database import query_all

def build_filters(data_da: str, data_a: str, turno: str = "", famiglia: str = "", reparto: str = "", postazione: str = "", fase: str = "", ordine: str = "", barcode: str = "", *, order: str = "", exact_barcode: str = "", department: str = "", phase: str = ""):
    conds = ["1=1"]
    params = []
    if data_da:
        conds.append("CDAV30_DATA >= CONVERT(date, ?)")
        params.append(data_da)
    if data_a:
        conds.append("CDAV30_DATA < DATEADD(day, 1, CONVERT(date, ?))")
        params.append(data_a)
    if turno:
        conds.append("TURNO = ?")
        params.append(turno)
    if famiglia:
        conds.append("FAMIGLIA = ?")
        params.append(famiglia)
    if reparto:
        conds.append("REPARTO = ?")
        params.append(reparto)
    if postazione:
        conds.append("POSTAZIONE_ID = ?")
        params.append(postazione)
    if fase:
        conds.append("FASE = ?")
        params.append(fase)
    if ordine:
        conds.append("(ORDINE_NUMSEZ LIKE ? OR CAST(CDAV30_NUMREG_CO99 AS VARCHAR(20)) LIKE ?)")
        params.extend([f"%{ordine}%", f"%{ordine}%"])
    if barcode:
        conds.append("(BARCODE LIKE ? OR CODICE_LOTTO LIKE ?)")
        params.extend([f"%{barcode}%", f"%{barcode}%"])
    for value, column in (
        (order, "CAST(CDAV30_NUMREG_CO99 AS VARCHAR(100))"),
        (exact_barcode, "BARCODE"),
        (department, "CAST(REPARTO AS VARCHAR(100))"),
        (phase, "CAST(FASE AS VARCHAR(100))"),
    ):
        if value:
            conds.append(f"{column} = ?")
            params.append(value)
    return " AND ".join(conds), params

def get_filter_options(data_da: str = "", data_a: str = ""):
    where, params = build_filters(data_da, data_a)
    rows = query_all(f"""
        SELECT FAMIGLIA, REPARTO, POSTAZIONE_ID, FASE
        FROM VW_DECLARATION_PRODUCTION
        WHERE {where}
        GROUP BY GROUPING SETS ((FAMIGLIA), (REPARTO), (POSTAZIONE_ID), (FASE))
        ORDER BY FAMIGLIA, REPARTO, POSTAZIONE_ID, FASE
    """, params, cache_ttl=600)
    return {
        name: [row[column] for row in rows if row[column] is not None]
        for name, column in (
            ("famiglie", "FAMIGLIA"), ("reparti", "REPARTO"),
            ("postazioni", "POSTAZIONE_ID"), ("fasi", "FASE"),
        )
    }


def get_overview_data(filters: dict):
    where, params = build_filters(**filters)
    rows = query_all(f"""
        SELECT GROUPING_ID(DATA_SOLO, TURNO, POSTAZIONE_ID, FASE, OPERATORE_ID) AS kind,
               DATA_SOLO AS giorno, TURNO,
               ISNULL(CAST(POSTAZIONE_ID AS VARCHAR(20)), 'N/D') AS postazione,
               ISNULL(CAST(FASE AS VARCHAR(20)), 'N/D') AS fase,
               OPERATORE_ID,
               ISNULL(OPERATORE_NOME, CAST(OPERATORE_ID AS VARCHAR(20))) AS operatore,
               MAX(REPARTO) AS reparto,
               COUNT(DISTINCT CASE WHEN STATO_ORDINE <> 6 THEN CDAV30_NUMREG_CO99 END) AS ordini_aperti,
               COUNT(DISTINCT CASE WHEN STATO_ORDINE = 6 THEN CDAV30_NUMREG_CO99 END) AS ordini_chiusi,
               SUM(CASE WHEN TIPO_BARCODE = 1 THEN QTA_BUONA ELSE 0 END) AS fodere_buone,
               SUM(CASE WHEN TIPO_BARCODE = 1 THEN QTA_SCARTO ELSE 0 END) AS fodere_scarto,
               SUM(CASE WHEN TIPO_BARCODE IN (2,3,4) THEN QTA_BUONA ELSE 0 END) AS doppi_barcode_letti,
               CASE WHEN SUM(QTA_TOTALE) > 0 THEN ROUND(SUM(QTA_BUONA) * 100.0 / SUM(QTA_TOTALE), 2) ELSE 0 END AS efficienza_pct,
               COUNT(DISTINCT GUID_LOTTO) AS box_attivi_periodo,
               COUNT(DISTINCT POSTAZIONE_ID) AS postazioni_attive,
               COUNT(DISTINCT OPERATORE_ID) AS operatori,
               SUM(QTA_BUONA) AS qta_buona, SUM(QTA_SCARTO) AS qta_scarto,
               COUNT(*) AS transazioni
        FROM VW_DECLARATION_PRODUCTION
        WHERE {where}
        GROUP BY GROUPING SETS ((), (DATA_SOLO), (TURNO), (POSTAZIONE_ID),
                                (FASE), (OPERATORE_ID, OPERATORE_NOME))
    """, params)

    result = {key: [] for key in ("daily", "shifts", "postazioni", "fasi", "operatori")}
    result["kpis"] = dict.fromkeys((
        "ordini_aperti", "ordini_chiusi", "fodere_buone", "fodere_scarto",
        "doppi_barcode_letti", "efficienza_pct", "box_attivi_periodo", "postazioni_attive",
    ), 0)
    for row in rows:
        good, scrap = row["fodere_buone"], row["fodere_scarto"]
        match row["kind"]:
            case 31:
                result["kpis"] = {key: row[key] for key in (
                    "ordini_aperti", "ordini_chiusi", "fodere_buone", "fodere_scarto",
                    "doppi_barcode_letti", "efficienza_pct", "box_attivi_periodo", "postazioni_attive",
                )}
            case 15:
                result["daily"].append({"giorno": row["giorno"], "buone": good, "scarti": scrap})
            case 23:
                result["shifts"].append({"TURNO": row["TURNO"], "buone": good, "scarti": scrap})
            case 27:
                station = {key: row[key] for key in ("postazione", "reparto", "fodere_buone", "fodere_scarto", "operatori")}
                result["postazioni"].append({**station, "box_lavorati": row["box_attivi_periodo"]})
            case 29:
                result["fasi"].append({key: row[key] for key in ("fase", "qta_buona", "qta_scarto", "transazioni")})
            case 30 if row["OPERATORE_ID"] is not None:
                result["operatori"].append({
                    "operatore": row["operatore"], "fodere_buone": good, "fodere_scarto": scrap,
                    "box_gestiti": row["box_attivi_periodo"], "efficienza": row["efficienza_pct"],
                })

    result["daily"].sort(key=lambda row: row["giorno"] or "")
    result["shifts"].sort(key=lambda row: row["TURNO"] or "")
    result["postazioni"].sort(key=lambda row: row["fodere_buone"], reverse=True)
    result["fasi"].sort(key=lambda row: row["qta_buona"], reverse=True)
    result["operatori"].sort(key=lambda row: row["fodere_buone"], reverse=True)
    return result



def get_boxes_analysis(data_da: str, data_a: str, famiglia: str = "", stato_box: str = "", *, declaration_filters: dict | None = None):
    conds = ["1=1"]
    params = []
    if data_da:
        conds.append("DATA_ULTIMO_EVENTO >= CONVERT(date, ?)")
        params.append(data_da)
    if data_a:
        conds.append("DATA_ULTIMO_EVENTO < DATEADD(day, 1, CONVERT(date, ?))")
        params.append(data_a)
    if famiglia:
        conds.append("FAMIGLIA = ?")
        params.append(famiglia)
    if stato_box:
        conds.append("STATO_BOX_CALCOLATO = ?")
        params.append(stato_box)

    if declaration_filters:
        event_where, event_params = build_filters(**declaration_filters)
        matching_lots = None
        if declaration_filters.get("exact_barcode") or declaration_filters.get("order"):
            matching_lots = query_all(f"""
                SELECT DISTINCT TOP (201) CAST(GUID_LOTTO AS VARCHAR(50)) AS guid
                FROM VW_DECLARATION_PRODUCTION
                WHERE GUID_LOTTO IS NOT NULL AND {event_where}
            """, event_params)

        if matching_lots is not None and len(matching_lots) <= 200:
            if matching_lots:
                placeholders = ", ".join("?" for _ in matching_lots)
                conds.append(f"box.GUID_LOTTO IN ({placeholders})")
                params.extend(lot["guid"] for lot in matching_lots)
            else:
                conds.append("1=0")
        else:
            conds.append(f"""
                EXISTS (
                    SELECT 1 FROM VW_DECLARATION_PRODUCTION AS event
                    WHERE CAST(event.GUID_LOTTO AS VARCHAR(50)) = box.GUID_LOTTO AND {event_where}
                )
            """)
            params.extend(event_params)

        if start := declaration_filters.get("data_da"):
            conds.append("DATA_ULTIMO_EVENTO >= CONVERT(date, ?)")
            params.append(start)

    where = " AND ".join(conds)
    boxes = query_all(f"""
        SELECT TOP 300
            GUID_LOTTO,
            CODICE_LOTTO_UFFICIALE AS codice_lotto,
            ISNULL(ORDINE, 'N/D') AS ordine,
            ISNULL(FAMIGLIA, 'N/D') AS famiglia,
            ARTICOLO_FODERA AS articolo,
            POSTAZIONE_ID AS postazione,
            ULTIMO_OPERATORE AS operatore,
            DATA_APERTURA_BOX,
            DATA_ULTIMO_EVENTO,
            CAPIENZA_TARGET_BOX AS target_box,
            FODERE_BUONE AS fodere_buone,
            FODERE_SCARTO AS fodere_scarto,
            DOPPI_BARCODE_ABBINATI AS doppi_barcode,
            STATO_BOX_CALCOLATO AS stato_box
        FROM VW_MES_BOX_LOTTI_ANALYSIS AS box
        WHERE {where}
        ORDER BY DATA_ULTIMO_EVENTO DESC
    """, params)

    summary = {
        "totale_box": len(boxes),
        "in_lavorazione": sum(1 for b in boxes if b["stato_box"] == "IN_LAVORAZIONE"),
        "completati_regolari": sum(1 for b in boxes if b["stato_box"] == "COMPLETATO_REGOLARE"),
        "etichetta_manuale_incompleti": sum(1 for b in boxes if b["stato_box"] == "ETICHETTA_MANUALE_INCOMPLETO"),
        "sospesi_o_aperti": sum(1 for b in boxes if b["stato_box"] in ("SOSPESO", "APERTO_NON_CHIUSO")),
    }
    return {"summary": summary, "boxes": boxes}

def get_box_drilldown(guid_lotto: str):
    rows = query_all("""
        SELECT
            CDAV30_ID,
            CDAV30_DATA,
            TURNO,
            POSTAZIONE_ID,
            OPERATORE_NOME,
            FASE,
            TIPO_DICHIARAZIONE,
            TIPO_BARCODE,
            BARCODE,
            QTA_BUONA,
            QTA_SCARTO
        FROM VW_DECLARATION_PRODUCTION
        WHERE CAST(GUID_LOTTO AS VARCHAR(50)) = ?
        ORDER BY CDAV30_DATA ASC, CDAV30_ID ASC
    """, [guid_lotto])

    items = []
    last_fodera = None
    for r in rows:
        tb = r["TIPO_BARCODE"]
        td = r["TIPO_DICHIARAZIONE"]
        if tb == 1:
            entry = {
                "id": r["CDAV30_ID"],
                "data": r["CDAV30_DATA"],
                "turno": r["TURNO"],
                "operatore": r["OPERATORE_NOME"],
                "postazione": r["POSTAZIONE_ID"],
                "fase": r["FASE"],
                "barcode_fodera": r["BARCODE"],
                "doppio_barcode": None,
                "tipo_doppio": None,
                "esito": "BUONA" if r["QTA_BUONA"] > 0 else ("SCARTO" if r["QTA_SCARTO"] > 0 else f"EVENTO_{td}")
            }
            items.append(entry)
            last_fodera = entry
        elif tb in (2, 3, 4) and last_fodera is not None:
            tipo_map = {2: "AIRBAG", 3: "QRCODE", 4: "MODULE_DATA"}
            last_fodera["doppio_barcode"] = r["BARCODE"]
            last_fodera["tipo_doppio"] = tipo_map.get(tb, "EXTRA")
        else:
            items.append({
                "id": r["CDAV30_ID"],
                "data": r["CDAV30_DATA"],
                "turno": r["TURNO"],
                "operatore": r["OPERATORE_NOME"],
                "postazione": r["POSTAZIONE_ID"],
                "fase": r["FASE"],
                "barcode_fodera": r["BARCODE"] or "-",
                "doppio_barcode": None,
                "tipo_doppio": None,
                "esito": {9: "CHIUSURA_LOTTO", 11: "STAMPA_ETICHETTA", 3: "INIZIO_LAV", 8: "SOSPENSIONE"}.get(td, f"STATO_{td}")
            })
    return items

def get_lead_time_phase99(data_da: str, data_a: str, famiglia: str = "", **filters):
    phase = filters.pop("phase", "")
    where, params = build_filters(data_da, data_a, famiglia=famiglia, **filters)
    phase_selection = ""
    if phase:
        phase_selection = "HAVING MAX(CASE WHEN CAST(FASE AS VARCHAR(100)) = ? THEN 1 ELSE 0 END) = 1"
        params.append(phase)

    rows = query_all(f"""
        WITH Bounds AS (
            SELECT
                BARCODE,
                MAX(ORDINE_NUMSEZ) AS ordine,
                MAX(FAMIGLIA) AS famiglia,
                MIN(CDAV30_DATA) AS prima_fase,
                MIN(CASE WHEN CAST(FASE AS VARCHAR(10)) = '99' THEN CDAV30_DATA END) AS fase_99
            FROM VW_DECLARATION_PRODUCTION
            WHERE {where} AND BARCODE IS NOT NULL AND BARCODE <> '' AND TIPO_BARCODE = 1
            GROUP BY BARCODE
            {phase_selection}
        )
        SELECT TOP 300
            BARCODE AS barcode,
            ISNULL(ordine, 'N/D') AS ordine,
            ISNULL(famiglia, 'N/D') AS famiglia,
            prima_fase,
            fase_99,
            DATEDIFF(MINUTE, prima_fase, fase_99) AS minuti,
            ROUND(DATEDIFF(MINUTE, prima_fase, fase_99) / 60.0, 2) AS ore
        FROM Bounds
        WHERE fase_99 IS NOT NULL AND fase_99 >= prima_fase
        ORDER BY fase_99 DESC
    """, params)

    mins = [r["minuti"] for r in rows]
    kpis = {
        "completati": len(mins),
        "medio_min": round(sum(mins) / len(mins), 1) if mins else 0,
        "medio_ore": round((sum(mins) / len(mins)) / 60, 2) if mins else 0,
        "min_min": min(mins) if mins else 0,
        "max_ore": round(max(mins) / 60, 2) if mins else 0,
    }
    return {"kpis": kpis, "rows": rows}
