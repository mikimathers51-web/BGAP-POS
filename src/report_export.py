"""Ekspor isi tabel laporan aktif ke XLSX dan PDF."""
from datetime import datetime


def table_snapshot(table):
    headers = [table.horizontalHeaderItem(c).text() if table.horizontalHeaderItem(c) else f"Kolom {c+1}" for c in range(table.columnCount())]
    rows = []
    for r in range(table.rowCount()):
        vals=[]
        for c in range(table.columnCount()):
            item=table.item(r,c)
            vals.append(item.text() if item else "")
        rows.append(vals)
    return headers, rows


def export_xlsx(path, title, headers, rows):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    wb=Workbook(); ws=wb.active; ws.title="Laporan"
    ws.append([title]); ws.append([f"Dibuat: {datetime.now():%Y-%m-%d %H:%M}"]); ws.append(headers)
    for row in rows: ws.append(row)
    for cell in ws[3]:
        cell.font=Font(bold=True,color="FFFFFF"); cell.fill=PatternFill("solid",fgColor="24476B"); cell.alignment=Alignment(horizontal="center")
    ws.freeze_panes="A4"; ws.auto_filter.ref=f"A3:{get_column_letter(len(headers))}{max(3,ws.max_row)}"
    for col in ws.columns:
        letter=get_column_letter(col[0].column)
        ws.column_dimensions[letter].width=min(42,max(12,max(len(str(c.value or "")) for c in col)+2))
    wb.save(path)


def export_pdf(path, title, headers, rows):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import landscape, A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.units import mm
    doc=SimpleDocTemplate(path,pagesize=landscape(A4),rightMargin=12*mm,leftMargin=12*mm,topMargin=12*mm,bottomMargin=12*mm)
    styles=getSampleStyleSheet(); data=[[str(x) for x in headers]]+[[str(x) for x in row] for row in rows]
    usable=landscape(A4)[0]-24*mm; widths=[usable/max(1,len(headers))]*len(headers)
    tbl=Table(data,colWidths=widths,repeatRows=1)
    tbl.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#24476B")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),7),("GRID",(0,0),(-1,-1),0.35,colors.grey),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#EEF3F7")]),("VALIGN",(0,0),(-1,-1),"MIDDLE")]))
    doc.build([Paragraph(title,styles["Title"]),Paragraph(f"Dibuat: {datetime.now():%Y-%m-%d %H:%M}",styles["Normal"]),Spacer(1,8),tbl])
