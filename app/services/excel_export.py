import io
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

def build_enterprise_excel(overview: dict, boxes_data: dict, filters: dict, t: dict) -> io.BytesIO:
    wb = Workbook()
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    ex = t["excel"]
    kp = t["kpis"]
    ov = t["overview"]

    ws1 = wb.active
    ws1.title = ex["sheet1_name"][:31]
    ws1.append([ex["report_title"]])
    ws1["A1"].font = Font(size=14, bold=True, color="1E3A8A")
    ws1.append([f"{ex['period_label']}: {filters['data_da']} -> {filters['data_a']} | {ex['generated_at']}: {datetime.now().strftime('%d/%m/%Y %H:%M')}"])
    ws1.append([])

    k = overview["kpis"]
    ws1.append([kp["open_orders"], kp["closed_orders"], kp["good_covers"], kp["scrap_covers"], kp["dual_barcodes"], kp["efficiency_pct"], kp["active_boxes"], kp["active_stations"]])
    for cell in ws1[4]:
        cell.fill = header_fill
        cell.font = header_font
    ws1.append([k["ordini_aperti"], k["ordini_chiusi"], k["fodere_buone"], k["fodere_scarto"], k["doppi_barcode_letti"], k["efficienza_pct"], k["box_attivi_periodo"], k["postazioni_attive"]])
    ws1.append([])

    ws1.append([ov["col_station"], ov["col_department"], ov["col_good"], ov["col_scrap"], ov["col_boxes"], ov["col_operators"]])
    for cell in ws1[7]:
        cell.fill = header_fill
        cell.font = header_font
    for p in overview["postazioni"]:
        ws1.append([p["postazione"], p["reparto"], p["fodere_buone"], p["fodere_scarto"], p["box_lavorati"], p["operatori"]])

    ws2 = wb.create_sheet(title=ex["sheet2_name"][:31])
    ws2.append(ex["headers_box"])
    for cell in ws2[1]:
        cell.fill = header_fill
        cell.font = header_font
    for b in boxes_data["boxes"]:
        ws2.append([
            b["GUID_LOTTO"], b["codice_lotto"] or t["boxes"]["in_progress_label"], b["ordine"], b["famiglia"], b["articolo"],
            b["postazione"], b["operatore"], b["DATA_APERTURA_BOX"], b["DATA_ULTIMO_EVENTO"],
            b["target_box"], b["fodere_buone"], b["fodere_scarto"], b["doppi_barcode"], b["stato_box"]
        ])

    for ws in (ws1, ws2):
        for col in ws.columns:
            max_len = max((len(str(cell.value or "")) for cell in col), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 42)

    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream
