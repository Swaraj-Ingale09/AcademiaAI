import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


class ScanReportGenerator:
    PRIMARY_COLOR = colors.HexColor("#1a237e")
    SECONDARY_COLOR = colors.HexColor("#283593")
    ACCENT_COLOR = colors.HexColor("#3949ab")
    GREEN = colors.HexColor("#2e7d32")
    YELLOW = colors.HexColor("#f57f17")
    RED = colors.HexColor("#c62828")
    GRAY = colors.HexColor("#616161")
    LIGHT_GRAY = colors.HexColor("#f5f5f5")
    BORDER_COLOR = colors.HexColor("#bdbdbd")
    WHITE = colors.white
    BLACK = colors.black

    def __init__(self):
        self.styles = getSampleStyleSheet()
        self._setup_styles()

    def _setup_styles(self):
        self.styles.add(ParagraphStyle(
            name="ReportTitle",
            fontName="Helvetica-Bold",
            fontSize=22,
            textColor=self.PRIMARY_COLOR,
            spaceAfter=6,
            alignment=1,
        ))
        self.styles.add(ParagraphStyle(
            name="ReportSubtitle",
            fontName="Helvetica",
            fontSize=11,
            textColor=self.GRAY,
            spaceAfter=20,
            alignment=1,
        ))
        self.styles.add(ParagraphStyle(
            name="SectionHeader",
            fontName="Helvetica-Bold",
            fontSize=13,
            textColor=self.PRIMARY_COLOR,
            spaceBefore=16,
            spaceAfter=8,
            borderPadding=(0, 0, 2, 0),
        ))
        self.styles.add(ParagraphStyle(
            name="MetaLabel",
            fontName="Helvetica-Bold",
            fontSize=9,
            textColor=self.GRAY,
        ))
        self.styles.add(ParagraphStyle(
            name="MetaValue",
            fontName="Helvetica",
            fontSize=9,
            textColor=self.BLACK,
        ))
        self.styles.add(ParagraphStyle(
            name="ScoreLarge",
            fontName="Helvetica-Bold",
            fontSize=36,
            alignment=1,
            spaceAfter=4,
        ))
        self.styles.add(ParagraphStyle(
            name="ScoreLabel",
            fontName="Helvetica",
            fontSize=10,
            textColor=self.GRAY,
            alignment=1,
            spaceAfter=12,
        ))
        self.styles.add(ParagraphStyle(
            name="TableHeader",
            fontName="Helvetica-Bold",
            fontSize=8,
            textColor=self.WHITE,
            alignment=1,
        ))
        self.styles.add(ParagraphStyle(
            name="TableCell",
            fontName="Helvetica",
            fontSize=7.5,
            textColor=self.BLACK,
            leading=10,
        ))
        self.styles.add(ParagraphStyle(
            name="CellURL",
            fontName="Helvetica",
            fontSize=7,
            textColor=colors.HexColor("#1565c0"),
            leading=9,
        ))
        self.styles.add(ParagraphStyle(
            name="FooterStyle",
            fontName="Helvetica",
            fontSize=8,
            textColor=self.GRAY,
            alignment=1,
        ))
        self.styles.add(ParagraphStyle(
            name="StatValue",
            fontName="Helvetica-Bold",
            fontSize=18,
            textColor=self.PRIMARY_COLOR,
            alignment=1,
        ))
        self.styles.add(ParagraphStyle(
            name="StatLabel",
            fontName="Helvetica",
            fontSize=8,
            textColor=self.GRAY,
            alignment=1,
        ))

    def _get_score_color(self, score):
        if score < 15:
            return self.GREEN
        if score < 40:
            return self.YELLOW
        return self.RED

    def _get_score_label(self, score):
        if score < 15:
            return "Low"
        if score < 40:
            return "Moderate"
        return "High"

    def _truncate(self, text, max_len=120):
        if not text:
            return ""
        text = text.strip()
        if len(text) <= max_len:
            return text
        return text[: max_len - 3] + "..."

    def _sanitize_for_pdf(self, text):
        if not text:
            return ""
        text = text.replace("&", "&amp;")
        text = text.replace("<", "&lt;")
        text = text.replace(">", "&gt;")
        text = text.replace('"', "&quot;")
        text = text.replace("'", "&#39;")
        text = text.replace("\n", " ")
        text = text.replace("\r", "")
        return text

    def _draw_header_footer(self, canvas, doc):
        canvas.saveState()
        page_w, page_h = A4
        canvas.setFillColor(self.PRIMARY_COLOR)
        canvas.rect(0, page_h - 40, page_w, 40, fill=True, stroke=False)
        canvas.setFillColor(self.WHITE)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(20, page_h - 28, "AcademiaAI")
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(page_w - 20, page_h - 28, "Plagiarism Report")

        canvas.setFillColor(self.GRAY)
        canvas.setFont("Helvetica", 7)
        canvas.drawString(20, 18, "Generated by AcademiaAI | academeia-ai.com")
        canvas.drawRightString(page_w - 20, 18, f"Page {canvas.getPageNumber()}")
        canvas.setFillColor(self.BORDER_COLOR)
        canvas.line(20, 30, page_w - 20, 30)
        canvas.restoreState()

    def generate_plagiarism_report(self, scan_id, user_id):
        from plagiarism.models import PlagiarismScan

        scan = PlagiarismScan.objects.select_related("user").prefetch_related(
            "matches", "ai_result"
        ).get(id=scan_id, user_id=user_id)

        buffer = io.BytesIO()

        doc = BaseDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=25,
            rightMargin=25,
            topMargin=55,
            bottomMargin=45,
        )

        frame = Frame(
            doc.leftMargin,
            doc.bottomMargin,
            doc.width,
            doc.height,
            id="main",
        )

        header_footer_template = PageTemplate(
            id="header_footer",
            frames=[frame],
            onPage=self._draw_header_footer,
        )
        doc.addPageTemplates([header_footer_template])

        elements = []
        elements.append(Spacer(1, 10))
        elements.extend(self._build_title_section(scan))
        elements.extend(self._build_metadata_section(scan))
        elements.extend(self._build_scores_section(scan))
        elements.extend(self._build_summary_stats(scan))
        elements.extend(self._build_matches_section(scan))
        elements.append(Spacer(1, 20))
        elements.extend(self._build_disclaimer())

        doc.build(elements)
        buffer.seek(0)
        return buffer

    def _build_title_section(self, scan):
        elements = []
        elements.append(Paragraph("AcademiaAI Plagiarism Report", self.styles["ReportTitle"]))
        doc_name = self._sanitize_for_pdf(scan.document_name)
        elements.append(Paragraph(f"Document: {doc_name}", self.styles["ReportSubtitle"]))
        elements.append(Spacer(1, 4))
        return elements

    def _build_metadata_section(self, scan):
        elements = []
        scan_date = scan.scanned_at.strftime("%B %d, %Y at %H:%M UTC")
        duration_s = scan.scan_duration_ms / 1000 if scan.scan_duration_ms else 0

        meta_data = [
            [
                Paragraph("Document Name", self.styles["MetaLabel"]),
                Paragraph("Scan Date", self.styles["MetaLabel"]),
                Paragraph("Duration", self.styles["MetaLabel"]),
                Paragraph("Word Count", self.styles["MetaLabel"]),
                Paragraph("Sources", self.styles["MetaLabel"]),
            ],
            [
                Paragraph(self._sanitize_for_pdf(scan.document_name), self.styles["MetaValue"]),
                Paragraph(scan_date, self.styles["MetaValue"]),
                Paragraph(f"{duration_s:.1f}s", self.styles["MetaValue"]),
                Paragraph(f"{scan.word_count:,}", self.styles["MetaValue"]),
                Paragraph(f"{scan.sources_searched:,}", self.styles["MetaValue"]),
            ],
        ]

        meta_table = Table(meta_data, colWidths=[130, 110, 65, 70, 65])
        meta_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), self.LIGHT_GRAY),
            ("TEXTCOLOR", (0, 0), (-1, 0), self.GRAY),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, self.BORDER_COLOR),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [self.WHITE, colors.HexColor("#fafafa")]),
        ]))
        elements.append(meta_table)
        elements.append(Spacer(1, 16))
        return elements

    def _build_scores_section(self, scan):
        elements = []
        elements.append(Paragraph("Detection Scores", self.styles["SectionHeader"]))

        plag_score = scan.overall_score
        ai_score = scan.ai_generated_score
        plag_color = self._get_score_color(plag_score)
        ai_color = self._get_score_color(ai_score)

        def _tint(hex_color, alpha_hex):
            r = int(hex_color[1:3], 16)
            g = int(hex_color[3:5], 16)
            b = int(hex_color[5:7], 16)
            a = int(alpha_hex, 16) / 255
            r2 = int(r + (255 - r) * (1 - a))
            g2 = int(g + (255 - g) * (1 - a))
            b2 = int(b + (255 - b) * (1 - a))
            return colors.Color(r2 / 255, g2 / 255, b2 / 255)

        plag_tint = _tint(plag_color.hexval(), "1a")
        ai_tint = _tint(ai_color.hexval(), "1a")

        score_data = [
            [
                Paragraph("PLAGIARISM SCORE", self.styles["ScoreLabel"]),
                Paragraph("AI DETECTION SCORE", self.styles["ScoreLabel"]),
            ],
            [
                Paragraph(f'<font color="{plag_color.hexval()}">{plag_score:.1f}%', self.styles["ScoreLarge"]),
                Paragraph(f'<font color="{ai_color.hexval()}">{ai_score:.1f}%', self.styles["ScoreLarge"]),
            ],
            [
                Paragraph(f'<font color="{plag_color.hexval()}">{self._get_score_label(plag_score)}</font>', self.styles["ScoreLabel"]),
                Paragraph(f'<font color="{ai_color.hexval()}">{self._get_score_label(ai_score)}</font>', self.styles["ScoreLabel"]),
            ],
        ]

        half_w = 240
        score_table = Table(score_data, colWidths=[half_w, half_w])
        score_table.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("BOX", (0, 0), (0, -1), 1, plag_color),
            ("BOX", (1, 0), (1, -1), 1, ai_color),
            ("BACKGROUND", (0, 0), (0, -1), plag_tint),
            ("BACKGROUND", (1, 0), (1, -1), ai_tint),
        ]))
        elements.append(score_table)
        elements.append(Spacer(1, 16))
        return elements

    def _build_summary_stats(self, scan):
        elements = []
        elements.append(Paragraph("Summary", self.styles["SectionHeader"]))

        matches = scan.matches.all()
        total_matches = matches.count()
        exact = matches.filter(match_type="exact").count()
        paraphrased = matches.filter(match_type="paraphrased").count()
        structural = matches.filter(match_type="structural").count()
        avg_sim = 0
        if total_matches > 0:
            avg_sim = sum(m.similarity_score for m in matches) / total_matches

        stat_data = [
            [
                Paragraph(str(total_matches), self.styles["StatValue"]),
                Paragraph(str(exact), self.styles["StatValue"]),
                Paragraph(str(paraphrased), self.styles["StatValue"]),
                Paragraph(str(structural), self.styles["StatValue"]),
                Paragraph(f"{avg_sim:.1f}%", self.styles["StatValue"]),
            ],
            [
                Paragraph("Total Matches", self.styles["StatLabel"]),
                Paragraph("Exact", self.styles["StatLabel"]),
                Paragraph("Paraphrased", self.styles["StatLabel"]),
                Paragraph("Structural", self.styles["StatLabel"]),
                Paragraph("Avg Similarity", self.styles["StatLabel"]),
            ],
        ]

        stat_table = Table(stat_data, colWidths=[96, 96, 96, 96, 96])
        stat_table.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("BOX", (0, 0), (-1, -1), 0.5, self.BORDER_COLOR),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, self.BORDER_COLOR),
            ("BACKGROUND", (0, 0), (-1, 0), self.LIGHT_GRAY),
        ]))
        elements.append(stat_table)
        elements.append(Spacer(1, 16))
        return elements

    def _build_matches_section(self, scan):
        elements = []
        elements.append(Paragraph("Detailed Matches", self.styles["SectionHeader"]))

        matches = scan.matches.all().order_by("-similarity_score")

        if not matches.exists():
            elements.append(Paragraph("No plagiarism matches detected.", self.styles["MetaValue"]))
            elements.append(Spacer(1, 10))
            return elements

        header = [
            Paragraph("#", self.styles["TableHeader"]),
            Paragraph("Matched Text", self.styles["TableHeader"]),
            Paragraph("Source", self.styles["TableHeader"]),
            Paragraph("Score", self.styles["TableHeader"]),
            Paragraph("Type", self.styles["TableHeader"]),
            Paragraph("Engine", self.styles["TableHeader"]),
        ]

        rows = [header]
        for idx, match in enumerate(matches[:50], 1):
            truncated_text = self._truncate(match.matched_text, 100)
            safe_text = self._sanitize_for_pdf(truncated_text)

            source_cell = Paragraph(self._sanitize_for_pdf(match.source_title or "Unknown"), self.styles["TableCell"])

            if match.source_url:
                url = match.source_url
                display_url = self._truncate(url, 40)
                safe_url = self._sanitize_for_pdf(display_url)
                source_cell = Paragraph(
                    f'{self._sanitize_for_pdf(match.source_title or "Unknown")}<br/>'
                    f'<a href="{url}" color="#1565c0">{safe_url}</a>',
                    self.styles["TableCell"],
                )

            score_val = match.similarity_score
            score_color = self._get_score_color(score_val)

            row = [
                Paragraph(str(idx), self.styles["TableCell"]),
                Paragraph(safe_text, self.styles["TableCell"]),
                source_cell,
                Paragraph(f'<font color="{score_color.hexval()}">{score_val:.1f}%</font>', self.styles["TableCell"]),
                Paragraph(self._sanitize_for_pdf(match.get_match_type_display()), self.styles["TableCell"]),
                Paragraph(self._sanitize_for_pdf(match.engine), self.styles["TableCell"]),
            ]
            rows.append(row)

        col_widths = [22, 170, 120, 42, 62, 60]
        matches_table = Table(rows, colWidths=col_widths, repeatRows=1)
        matches_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), self.PRIMARY_COLOR),
            ("TEXTCOLOR", (0, 0), (-1, 0), self.WHITE),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 8),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("GRID", (0, 0), (-1, -1), 0.5, self.BORDER_COLOR),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [self.WHITE, colors.HexColor("#fafafa")]),
            ("FONTSIZE", (0, 1), (-1, -1), 7.5),
        ]))
        elements.append(matches_table)

        if matches.count() > 50:
            elements.append(Spacer(1, 6))
            remaining = matches.count() - 50
            elements.append(Paragraph(
                f"Showing top 50 of {matches.count()} matches. {remaining} additional matches omitted.",
                self.styles["MetaValue"],
            ))

        elements.append(Spacer(1, 10))
        return elements

    def _build_disclaimer(self):
        elements = []
        disclaimer_text = (
            "This report is generated automatically by AcademiaAI's plagiarism detection engine. "
            "Results are based on automated text matching and should be reviewed by a qualified person. "
            "False positives may occur. The similarity scores indicate the degree of textual overlap "
            "with identified sources and do not necessarily indicate academic misconduct."
        )
        elements.append(Paragraph("Disclaimer", self.styles["SectionHeader"]))
        elements.append(Paragraph(self._sanitize_for_pdf(disclaimer_text), self.styles["MetaValue"]))
        return elements
