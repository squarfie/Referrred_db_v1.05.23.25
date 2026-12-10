from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .inventory_columns import column_groups, column_headers, inventory_column_layout


REGISTER_COLUMNS = [
    ("HA", "HA", "Haemophilus"), ("NGO", "NGO", "Neisseria gonorrhoeae"),
    ("SPN", "SPN", "Streptococcus pneumoniae"), ("FAST_OTHER", "Other", "Other fastidious"),
    ("ECO", "ECO", "Escherichia coli"), ("KLE", "KLE", "Klebsiella"),
    ("ENTERO_OTHER", "Other", "Other Enterobacterales"),
    ("SAL", "SAL", "Salmonella"), ("SHI", "SHI", "Shigella"),
    ("VIB", "VIB", "Vibrio"), ("GNR_OTHER", "Other", "Other Gram-negative"),
    ("PAE", "PAE", "Pseudomonas aeruginosa"), ("ACI", "ACI", "Acinetobacter"),
    ("NFO_OTHER", "Other", "Other non-fermenting"),
    ("SAU", "SAU", "Staphylococcus aureus"), ("ENT", "ENT", "Enterococcus"),
    ("STR", "STR", "Streptococcus"), ("GP_OTHER", "Other", "Other Gram-positive"),
]
REGISTER_CODES = [code for code, _short, _label in REGISTER_COLUMNS]


def build_register_rows(records, columns=None):
    records = list(records)
    if columns is None:
        columns = inventory_column_layout(
            accession for record in records for accession in record.accession_ranges.all()
        )
    codes = [column.inventory_key for column in columns]
    rows = []
    totals = {"received": 0, "rejected": 0, "accepted": 0, "processed": 0, "batch": 0}
    organism_totals = dict.fromkeys(codes, 0)
    for record in records:
        ranges = list(record.accession_ranges.all()) or [None]
        totals["received"] += record.total_isolates_received
        totals["rejected"] += record.isolates_rejected
        totals["accepted"] += record.isolates_accepted
        totals["processed"] += record.total_isolates_processed
        for index, accession in enumerate(ranges):
            counts = dict.fromkeys(codes, 0)
            if accession:
                for item in accession.organism_counts.all():
                    if item.organism_code in counts:
                        counts[item.organism_code] = item.count
                        organism_totals[item.organism_code] += item.count
                for item in accession.additional_organism_counts.all():
                    for code, count in item.inventory_values.items():
                        if code in counts:
                            counts[code] += count
                            organism_totals[code] += count
                totals["batch"] += accession.isolate_count
            rows.append({
                "record": record,
                "accession": accession,
                "first": index == 0,
                "organisms": counts,
            })
    return rows, totals, organism_totals


def render_register_pdf(records, month, year, columns=None):
    records = list(records)
    if columns is None:
        columns = inventory_column_layout(
            accession for record in records for accession in record.accession_ranges.all()
        )
    rows, totals, organism_totals = build_register_rows(records, columns)
    output = BytesIO()
    document = SimpleDocTemplate(
        output, pagesize=landscape(A4), leftMargin=7 * mm, rightMargin=7 * mm,
        topMargin=7 * mm, bottomMargin=7 * mm,
        title="Receiving and Inventory of Referred Isolates",
    )
    styles = getSampleStyleSheet()
    story = []
    chunks = [columns[index:index + 18] for index in range(0, len(columns), 18)] or [[]]
    for index, chunk in enumerate(chunks, 1):
        if story:
            story.append(PageBreak())
        story.extend([
            Paragraph("<b>HEALTH CARE DELIVERY</b>", styles["Title"]),
            Paragraph("<b>RECEIVING AND INVENTORY OF REFERRED ISOLATES</b>", styles["Heading2"]),
            Paragraph(f"Month: {month:02d} &nbsp;&nbsp;&nbsp; Year: {year} &nbsp;&nbsp;&nbsp; Columns: {index}/{len(chunks)}", styles["Normal"]),
            Spacer(1, 3 * mm),
            _register_table(chunk, rows, totals, organism_totals),
            Spacer(1, 3 * mm),
            Paragraph("Legend: RCVD - Received; RI - Referring Institution; DR - Date Referred/Processed", styles["Normal"]),
        ])
    document.build(story)
    return output.getvalue()


def _register_table(columns, rows, totals, organism_totals):
    codes = [column.inventory_key for column in columns]
    heading_style = ParagraphStyle(
        "Inventory heading", fontName="Helvetica-Bold", fontSize=4.7,
        leading=5.4, alignment=TA_CENTER, splitLongWords=True,
    )
    headers = ["Date RCVD", "RI", "Rcvd", "Rej", "Acc", "DR", "Batch", "#", "Accession / Stock No"]
    headers += [Paragraph(escape(short), heading_style) for _code, short, _label in column_headers(columns)] + ["Staff"]
    group_headers, group_spans = [""] * 9, []
    for label, size in column_groups(columns):
        start = len(group_headers)
        group_headers.extend([Paragraph(escape(label), heading_style)] + [""] * (size - 1))
        if size > 1:
            group_spans.append(("SPAN", (start, 0), (start + size - 1, 0)))
    group_headers.append("")
    data = [group_headers, headers]
    for row in rows:
        record, accession = row["record"], row["accession"]
        receipt = record.receipt
        prefix = [
            receipt.lab_date_received.strftime("%d %b") if row["first"] else "",
            receipt.site.SiteCode if row["first"] else "",
            record.total_isolates_received if row["first"] else "",
            record.isolates_rejected if row["first"] else "",
            record.isolates_accepted if row["first"] else "",
            accession.date_referred.strftime("%d %b") if accession else "",
            f"{accession.batch_number}/{accession.total_batches}" if accession else "",
            accession.isolate_count if accession else "",
            accession.reference_range if accession else "",
        ]
        staff = receipt.lab_received_by.get_full_name() or receipt.lab_received_by.username if receipt.lab_received_by else ""
        data.append(prefix + [row["organisms"][code] or "" for code in codes] + [staff])
    data.append([
        "TOTAL", "", totals["received"], totals["rejected"], totals["accepted"], "", "",
        totals["batch"], "",
    ] + [organism_totals[code] or "" for code in codes] + [""])

    usable_width = landscape(A4)[0] - 14 * mm
    fixed = [17, 15, 11, 11, 11, 17, 14, 9, 28]
    widths = [value * mm for value in fixed]
    remaining = usable_width - sum(widths) - 25 * mm
    widths += [remaining / max(len(codes), 1)] * len(codes) + [25 * mm]
    table = Table(data, repeatRows=2, colWidths=widths)
    table.setStyle(TableStyle([
        *group_spans,
        ("GRID", (0, 0), (-1, -1), 0.35, colors.black),
        ("BACKGROUND", (0, 0), (-1, 1), colors.HexColor("#d9eef2")),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#e8f4ee")),
        ("FONTNAME", (0, 0), (-1, 1), "Helvetica-Bold"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 4.7),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 1),
        ("RIGHTPADDING", (0, 0), (-1, -1), 1),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return table
