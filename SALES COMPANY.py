import sqlite3
import datetime
import uuid
import os

# ---- NEW: ReportLab for PDF ----
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet

# -------------------------
# BASIC SETTINGS
# -------------------------
COMPANY = {
    "name": "Your Company Ltd.",
    "address_line1": "Kilimani, Nairobi",
    "address_line2": "P.O. Box 12345-00100",
    "phone": "+254 700 000 000",
    "email": "accounts@yourcompany.co.ke",
    "currency": "KES",  # Change to 'USD', etc. if needed
}

OUTPUT_DIR = "invoices"  # Where PDFs will be saved
os.makedirs(OUTPUT_DIR, exist_ok=True)

# -------------------------
# DATABASE INITIALIZATION
# -------------------------
conn = sqlite3.connect("sales_system.db")
cursor = conn.cursor()

cursor.execute("""




               
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    customer_name TEXT,
    product TEXT,
    quantity INTEGER,
    price REAL,
    total REAL,
    date TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS invoices (
    invoice_id TEXT PRIMARY KEY,
    order_id TEXT,
    amount REAL,
    date TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS credit_notes (
    credit_id TEXT PRIMARY KEY,
    order_id TEXT,
    amount REAL,
    reason TEXT,
    date TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS lpo (
    lpo_id TEXT PRIMARY KEY,
    supplier_name TEXT,
    items TEXT,
    date TEXT
)
""")

conn.commit()

# -------------------------
# HELPERS
# -------------------------

def generate_id(prefix):
    return prefix + "-" + uuid.uuid4().hex[:8]

def today_str():
    return str(datetime.date.today())

def format_currency(amount):
    try:
        return f"{COMPANY['currency']} {float(amount):,.2f}"
    except Exception:
        return f"{COMPANY['currency']} {amount}"

# -------------------------
# PDF GENERATION (NEW)
# -------------------------

def generate_invoice_pdf(invoice_id: str) -> str:
    """
    Build a professional PDF invoice from DB data.
    Returns the absolute path to the PDF file.
    """
    # --- Fetch invoice and related order ---
    cursor.execute("SELECT invoice_id, order_id, amount, date FROM invoices WHERE invoice_id=?", (invoice_id,))
    inv = cursor.fetchone()
    if not inv:
        raise ValueError("Invoice not found")

    inv_id, order_id, inv_amount, inv_date = inv

    cursor.execute("""SELECT order_id, customer_name, product, quantity, price, total, date
                      FROM orders WHERE order_id=?""", (order_id,))
    order = cursor.fetchone()
    if not order:
        raise ValueError("Order not found for invoice")

    _, customer_name, product, quantity, price, order_total, order_date = order

    # --- Create the document ---
    pdf_path = os.path.abspath(os.path.join(OUTPUT_DIR, f"{inv_id}.pdf"))
    doc = SimpleDocTemplate(pdf_path, pagesize=A4, rightMargin=20*mm, leftMargin=20*mm, topMargin=15*mm, bottomMargin=15*mm)
    styles = getSampleStyleSheet()
    story = []

    # --- Header / Company info ---
    title = styles["Title"]
    normal = styles["Normal"]
    heading = styles["Heading2"]

    story.append(Paragraph(COMPANY["name"], title))
    story.append(Paragraph(f"{COMPANY['address_line1']}", normal))
    story.append(Paragraph(f"{COMPANY['address_line2']}", normal))
    story.append(Paragraph(f"Phone: {COMPANY['phone']} | Email: {COMPANY['email']}", normal))
    story.append(Spacer(1, 6))

    story.append(Paragraph(f"<b>INVOICE</b>", heading))
    story.append(Spacer(1, 6))

    # --- Invoice meta info ---
    meta_data = [
        ["Invoice No.:", inv_id, "Order No.:", order_id],
        ["Invoice Date:", inv_date, "Order Date:", order_date],
        ["Bill To:", customer_name, "", ""],
    ]
    meta_table = Table(meta_data, colWidths=[30*mm, 60*mm, 30*mm, 60*mm])
    meta_table.setStyle(TableStyle([
        ("FONTNAME", (0,0), (-1,-1), "Helvetica"),
        ("FONTSIZE", (0,0), (-1,-1), 10),
        ("BOTTOMPADDING", (0,0), (-1,-1), 6),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 10))

    # --- Line items (based on our simple schema: one product per order) ---
    items_data = [
        ["#", "Description", "Qty", "Unit Price", "Line Total"],
        [1, product, quantity, format_currency(price), format_currency(order_total)],
    ]
    items_table = Table(items_data, colWidths=[10*mm, 90*mm, 20*mm, 35*mm, 35*mm])
    items_table.setStyle(TableStyle([
        ("GRID", (0,0), (-1,-1), 0.5, colors.grey),
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#f0f0f0")),
        ("ALIGN", (2,1), (-1,-1), "RIGHT"),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTNAME", (0,1), (-1,-1), "Helvetica"),
        ("FONTSIZE", (0,0), (-1,-1), 9),
        ("TOPPADDING", (0,0), (-1,0), 6),
        ("BOTTOMPADDING", (0,0), (-1,0), 6),
        ("TOPPADDING", (0,1), (-1,-1), 4),
        ("BOTTOMPADDING", (0,1), (-1,-1), 4),
    ]))
    story.append(items_table)
    story.append(Spacer(1, 10))

    # --- Totals ---
    totals_data = [
        ["Subtotal:", format_currency(order_total)],
        # Add VAT if you need. Example:
        # ["VAT (16%):", format_currency(order_total * 0.16)],
        # ["Total Due:", format_currency(order_total * 1.16)],
        ["Total Due:", format_currency(inv_amount)],
    ]
    totals_table = Table(totals_data, colWidths=[120*mm, 70*mm])
    totals_table.setStyle(TableStyle([
        ("ALIGN", (1,0), (-1,-1), "RIGHT"),
        ("FONTNAME", (0,0), (-1,-2), "Helvetica"),
        ("FONTNAME", (0,-1), (-1,-1), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 10),
        ("TOPPADDING", (0,0), (-1,-1), 4),
        ("BOTTOMPADDING", (0,0), (-1,-1), 4),
    ]))
    story.append(totals_table)
    story.append(Spacer(1, 16))

    # --- Footer / Notes ---
    story.append(Paragraph("Payment Terms: Due on receipt unless otherwise agreed.", normal))
    story.append(Paragraph("Thank you for your business!", normal))

    # --- Build PDF ---
