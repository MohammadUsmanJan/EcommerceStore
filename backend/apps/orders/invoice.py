import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from xml.sax.saxutils import escape

from apps.core.models import StoreSettings


def invoice_pdf(order):
    cfg = StoreSettings.load()
    st = getSampleStyleSheet()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=f"Invoice {order.number}")
    a = order.shipping_address
    lines = lambda *p: Paragraph("<br/>".join(escape(str(x)) for x in p if x), st["Normal"])
    story = [
        Paragraph(escape(cfg.store_name), st["Title"]),
        lines(cfg.business_address, f"GSTIN: {cfg.gstin}" if cfg.gstin else "GSTIN: not set"),
        Spacer(1, 12),
        lines(f"Tax invoice {order.number}", f"Date: {order.created_at:%d %b %Y}",
              f"Payment: {order.get_payment_method_display()} ({order.get_payment_status_display()})"),
        Spacer(1, 12),
        lines("Ship to:", a["full_name"], a["line1"], a.get("line2"),
              f"{a['city']}, {a['state']} {a['pincode']} {a.get('country', 'IN')}", a["phone"]),
        Spacer(1, 12),
    ]
    rows = [["Item", "HSN", "Qty", "Price", "Discount", "GST %", "GST", "Total"]]
    for i in order.items.all():
        rows.append([Paragraph(escape(f"{i.name} ({i.option})"), st["BodyText"]), i.hsn_code, i.quantity,
                     i.unit_price, i.discount, f"{i.tax_rate:g}", i.tax, i.total])
    t = Table(rows, colWidths=[160, 40, 28, 55, 50, 35, 45, 55], repeatRows=1)
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                           ("FONTSIZE", (0, 0), (-1, -1), 8), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [t, Spacer(1, 12)]
    totals = [["Subtotal", order.subtotal], ["Discount", f"-{order.discount}"], ["Shipping", order.shipping_fee],
              ["Cash on Delivery fee", order.cod_fee], ["Total (INR)", order.total],
              ["GST included in item prices", order.tax_included]]
    tt = Table(totals, colWidths=[160, 80], hAlign="RIGHT")
    tt.setStyle(TableStyle([("ALIGN", (1, 0), (1, -1), "RIGHT"), ("FONTNAME", (0, 4), (-1, 4), "Helvetica-Bold")]))
    story.append(tt)
    doc.build(story)
    return buf.getvalue()
