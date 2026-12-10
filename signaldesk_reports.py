"""Auditable PDF research reports for SignalDesk AI.

Reports separate price-derived facts, headline metadata and manually reviewed
evidence. A linked headline is not represented as proof of its underlying claim.
"""
from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
)


def generate_research_pdf(
    symbol: str,
    metrics: dict,
    articles: list[dict] | None = None,
    evidence_records: list[dict] | None = None,
    forecast: dict | None = None,
) -> bytes:
    """Create a downloadable, source-linked PDF from the data shown in the app."""
    articles = articles or []
    evidence_records = evidence_records or []
    forecast = forecast or {}
    output = BytesIO()
    doc = SimpleDocTemplate(
        output, pagesize=A4, rightMargin=17 * mm, leftMargin=17 * mm,
        topMargin=17 * mm, bottomMargin=17 * mm,
        title=f"SignalDesk AI Research Report - {symbol}",
        author="SignalDesk AI",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="SignalTitle", parent=styles["Title"], alignment=TA_CENTER,
        textColor=colors.HexColor("#14243b"), fontSize=21, leading=26,
        spaceAfter=5,
    ))
    styles.add(ParagraphStyle(
        name="SignalSub", parent=styles["Normal"], alignment=TA_CENTER,
        textColor=colors.HexColor("#607086"), fontSize=9, leading=13,
        spaceAfter=14,
    ))
    styles.add(ParagraphStyle(
        name="SectionBlue", parent=styles["Heading2"],
        textColor=colors.HexColor("#174a78"), fontSize=12,
        spaceBefore=12, spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        name="SmallSignal", parent=styles["BodyText"], fontSize=8,
        leading=11, wordWrap="CJK",
    ))
    styles.add(ParagraphStyle(
        name="DisclaimerSignal", parent=styles["BodyText"], fontSize=8,
        leading=11, textColor=colors.HexColor("#7b4b13"),
    ))

    story = [
        Paragraph("SIGNALDESK AI", styles["SignalTitle"]),
        Paragraph(f"Evidence-first equity research | {escape(str(symbol))}", styles["SignalSub"]),
        Paragraph(
            "Generated: " + datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC"),
            styles["SmallSignal"],
        ),
        Spacer(1, 8),
        Paragraph("1. Market snapshot", styles["SectionBlue"]),
    ]

    rows = [["Metric", "Observed value"]]
    labels = [
        ("latest_close", "Latest available close"),
        ("daily_change_pct", "Latest session change"),
        ("sma20", "20-session moving average"),
        ("sma50", "50-session moving average"),
        ("momentum_21d_pct", "21-session momentum"),
        ("annualized_volatility_pct", "Annualised historical volatility"),
        ("technical_view", "Technical assessment"),
        ("market_data_date", "Latest market-data date"),
    ]
    for key, label in labels:
        value = metrics.get(key)
        if value is None:
            rendered = "Not available"
        elif isinstance(value, (int, float)) and key not in ("market_data_date",):
            rendered = f"{value:,.2f}" + ("%" if key.endswith("_pct") else "")
        else:
            rendered = str(value)
        rows.append([Paragraph(escape(label), styles["SmallSignal"]),
                     Paragraph(escape(rendered), styles["SmallSignal"])])
    table = Table(rows, colWidths=[72 * mm, 95 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef5")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#14243b")),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d5dde7")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(table)

    story.append(Paragraph("2. Forecast record", styles["SectionBlue"]))
    if forecast:
        forecast_text = (
            f"Most recent saved forecast: {escape(str(forecast.get('direction', 'Not available')))}; "
            f"estimated up-move probability: "
            f"{float(forecast.get('probability_up', 0)) * 100:.1f}%; "
            f"walk-forward test observations: {int(forecast.get('test_count', 0))}. "
            "This is a historical model output, not a guarantee or investment recommendation."
        )
    else:
        forecast_text = "No saved forecast was available for this symbol at report generation time."
    story.append(Paragraph(forecast_text, styles["BodyText"]))

    story.append(Paragraph("3. News and source trail", styles["SectionBlue"]))
    story.append(Paragraph(
        "The items below are headline and publisher metadata returned by Google News RSS. "
        "SignalDesk did not retrieve or independently verify the full article text for this report. "
        "Open each original source before relying on a claim.",
        styles["SmallSignal"],
    ))
    if not articles:
        story.append(Paragraph("No news items were available at report generation time.", styles["BodyText"]))
    for index, article in enumerate(articles[:12], 1):
        title = escape(str(article.get("title", "Untitled article")))
        publisher = escape(str(article.get("source", "Publisher not identified")))
        published = escape(str(article.get("published", "Date unavailable")))
        link = str(article.get("link", "")).strip()
        if link.startswith(("https://", "http://")):
            safe_link = escape(link, {'"': "&quot;"})
            source_line = f'<link href="{safe_link}" color="#1769aa">Open original source</link>'
        else:
            source_line = "Original link unavailable"
        flags = article.get("flags", [])
        flag_text = (
            "<br/><b>Screening notes:</b> " + escape("; ".join(flags))
            if flags else "<br/>No heuristic screening flags triggered"
        )
        story.append(Paragraph(
            f"<b>{index}. {title}</b><br/>{publisher} | {published}<br/>"
            f"{source_line}{flag_text}",
            styles["SmallSignal"],
        ))
        story.append(Spacer(1, 5))

    story.append(Paragraph("4. Saved evidence records", styles["SectionBlue"]))
    if not evidence_records:
        story.append(Paragraph(
            "No matching saved evidence records were found. Human review is still required.",
            styles["BodyText"],
        ))
    for record in evidence_records[:10]:
        claim = escape(str(record.get("claim", "")))
        passage = escape(str(record.get("passage", "")))
        status = escape(str(record.get("status", "Not reviewed")))
        source_title = escape(str(record.get("source_title", "Untitled source")))
        link = str(record.get("source_url", "")).strip()
        link_text = (
            f'<link href="{escape(link, {chr(34): "&quot;"})}" color="#1769aa">Source link</link>'
            if link.startswith(("https://", "http://")) else "Source link unavailable"
        )
        story.append(Paragraph(
            f"<b>Claim:</b> {claim}<br/><b>Assessment:</b> {status}<br/>"
            f"<b>Source:</b> {source_title} | {link_text}<br/>"
            f"<b>Saved passage:</b> {passage}",
            styles["SmallSignal"],
        ))
        story.append(Spacer(1, 6))

    story.append(Paragraph("5. Methodology and limitations", styles["SectionBlue"]))
    story.append(Paragraph(
        "Market indicators are calculated from historical price data supplied through Yahoo Finance "
        "via yfinance; data may be delayed, incomplete or revised. Headlines are discovery metadata, "
        "not verified facts. Saved evidence passages are user-entered and are not independently "
        "authenticated by this report. The technical view is descriptive and does not establish "
        "intrinsic value or future returns. SignalDesk AI is an educational research prototype, "
        "not investment advice.",
        styles["DisclaimerSignal"],
    ))

    def footer(canvas, _doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#738096"))
        canvas.drawString(17 * mm, 10 * mm, "SIGNALDESK AI | Educational research only")
        canvas.drawRightString(A4[0] - 17 * mm, 10 * mm, f"Page {_doc.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue()
