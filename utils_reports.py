import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
import io
from flask import send_file

def transactions_to_csv(rows):
    df = pd.DataFrame(rows)
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    buf.seek(0)
    return buf

def transactions_to_pdf(rows, filename='transactions.pdf'):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    if not rows:
        rows_data = [['No transactions']]
    else:
        # build header and rows
        headers = list(rows[0].keys())
        rows_data = [headers]
        for r in rows:
            rows_data.append([str(r.get(h, '')) for h in headers])

    table = Table(rows_data)
    style = TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR',(0,0),(-1,0),colors.whitesmoke),
        ('ALIGN',(0,0),(-1,-1),'LEFT'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('BOTTOMPADDING',(0,0),(-1,0),12),
        ('GRID',(0,0),(-1,-1),1,colors.black)
    ])
    table.setStyle(style)

    elems = [table]
    doc.build(elems)
    buffer.seek(0)
    return buffer