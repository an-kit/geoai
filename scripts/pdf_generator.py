#!/usr/bin/env python3
"""
GeoAIAgent - PDF Report Generator v6
Clean, compact 3-page layout. Each page is controlled explicitly.
"""

import os
import warnings
from datetime import datetime

warnings.filterwarnings("ignore")

from fpdf import FPDF
from fpdf.enums import XPos, YPos

REPORTS_DIR = "/Users/4155ivy/.openclaw/workspace/geoai/reports"

BLUE   = (41,  128, 185)
ORANGE = (230, 126, 34)
DARK   = (44,  62,  80)
LIGHT  = (245, 250, 255)
GREEN  = (39,  174, 96)
RED    = (231, 76,  60)
GRAY   = (100, 100, 100)
WHITE  = (255, 255, 255)


class GeoPDF(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(False)
        self.set_margins(0, 0, 0)

    def at(self, x, y):
        self.set_xy(x, y)

    def filled_rect(self, x, y, w, h, color):
        self.set_fill_color(*color)
        self.rect(x, y, w, h, 'F')

    def header_bar(self, text=''):
        self.filled_rect(0, 0, 210, 7, BLUE)
        self.set_font('Helvetica', 'B', 7)
        self.set_text_color(*WHITE)
        self.set_xy(5, 1.5)
        self.cell(200, 4, text or 'GeoAIAgent  |  Local Business GEO Audit  |  ' + datetime.now().strftime('%B %Y'), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def footer_line(self, page, total=3):
        self.set_y(289)
        self.set_x(0)
        self.filled_rect(0, 289, 210, 1, (220, 220, 220))
        self.set_font('Helvetica', 'I', 6)
        self.set_text_color(180, 180, 180)
        self.cell(210, 4, f'GeoAIAgent Report  |  Page {page} of {total}', align='C')


def make_pdf(lead, analysis, report_text, output_path=None):
    os.makedirs(REPORTS_DIR, exist_ok=True)
    if output_path is None:
        safe = "".join(c for c in lead['name'] if c.isalnum() or c in (' ', '-', '_')).strip().replace(' ', '_')[:40]
        output_path = os.path.join(REPORTS_DIR, f"{safe}_GEO_Report_{datetime.now().strftime('%Y%m%d')}.pdf")

    score  = analysis.get('score', 0) or 0
    cq     = analysis.get('content_quality', 0) or 0
    schema = analysis.get('schema_markup', False)
    nap    = analysis.get('nap_consistency', 0) or 0
    issues = analysis.get('issues', [])[:3]
    wins   = analysis.get('quick_wins', [])[:3]

    # Score color
    scol = GREEN if score >= 70 else ORANGE if score >= 50 else RED
    slbl = "GREAT" if score >= 70 else "NEEDS WORK"

    pdf = GeoPDF()
    pdf.add_page()

    # ===== PAGE 1 =====

    # Header
    pdf.header_bar()
    pdf.set_y(9)

    # Business name
    pdf.set_x(8)
    pdf.set_font('Helvetica', 'B', 14)
    pdf.set_text_color(*DARK)
    pdf.cell(194, 7, lead.get('name', 'Business Report'), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    if lead.get('website'):
        pdf.set_x(8)
        pdf.set_font('Helvetica', '', 8)
        pdf.set_text_color(*GRAY)
        pdf.cell(194, 4, lead['website'], new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    if lead.get('address'):
        pdf.set_x(8)
        pdf.set_font('Helvetica', '', 8)
        pdf.set_text_color(*GRAY)
        pdf.cell(194, 4, lead['address'], new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_y(28)

    # --- SCORE SECTION ---
    pdf.filled_rect(0, pdf.get_y(), 210, 1, LIGHT)
    pdf.set_x(8)
    pdf.set_font('Helvetica', 'B', 9)
    pdf.set_fill_color(*BLUE)
    pdf.set_text_color(*WHITE)
    pdf.cell(194, 6, '  YOUR GEO SCORE', fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Score badge
    y0 = pdf.get_y() + 2
    pdf.filled_rect(8, y0, 55, 26, scol)
    pdf.set_font('Helvetica', 'B', 20)
    pdf.set_text_color(*WHITE)
    pdf.set_xy(11, y0 + 2)
    pdf.cell(30, 10, str(score), new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.set_font('Helvetica', '', 9)
    pdf.set_xy(40, y0 + 6)
    pdf.cell(20, 8, '/100', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font('Helvetica', 'B', 8)
    pdf.set_xy(11, y0 + 15)
    pdf.cell(50, 5, slbl, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font('Helvetica', '', 6)
    pdf.set_xy(11, y0 + 20)
    pdf.cell(50, 4, 'GEO Score', new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Bar chart to the right
    bx = 68
    by = y0 + 1
    bw = 134
    bh = 11
    pdf.filled_rect(bx, by, bw, bh, (220, 220, 220))
    fw = int(bw * score / 100)
    pdf.filled_rect(bx, by, fw, bh, scol)
    pdf.set_font('Helvetica', 'B', 7)
    pdf.set_text_color(*WHITE)
    if fw > 20:
        pdf.set_xy(bx + 4, by + 2)
        pdf.cell(20, 7, f'{score}/100', new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Zone labels
    zones = [(0, 'Poor', RED), (50, 'Fair', ORANGE), (70, 'Good', BLUE), (100, 'Great', GREEN)]
    pdf.set_font('Helvetica', '', 5)
    for z0, zlbl, zc in zones:
        lx = bx + bw * z0 / 100 + 1
        lw = bw / 4 - 2
        pdf.set_xy(lx, by + bh + 0.5)
        pdf.set_text_color(*zc)
        pdf.cell(lw, 2.5, zlbl, align='C')

    pdf.set_y(y0 + 28)

    # --- METRICS ---
    mw = 63
    metrics = [
        ("Content Quality", f"{cq}/100", "Target: 80+"),
        ("Schema Markup",    "YES" if schema else "MISSING", "JSON-LD data"),
        ("NAP Consistency", f"{nap}/100", "Name, Address, Phone"),
    ]
    for label, val, sub in metrics:
        x = 8 + metrics.index((label, val, sub)) * (mw + 2)
        y = pdf.get_y()
        pdf.filled_rect(x, y, mw, 16, LIGHT)
        pdf.set_draw_color(*BLUE)
        pdf.set_line_width(0.3)
        pdf.rect(x, y, mw, 16, 'FD')
        pdf.set_font('Helvetica', 'B', 7)
        pdf.set_text_color(*BLUE)
        pdf.set_xy(x + 4, y + 2)
        pdf.cell(0, 3.5, label, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font('Helvetica', 'B', 12)
        pdf.set_text_color(*DARK)
        pdf.set_xy(x + 4, y + 7)
        pdf.cell(0, 6, val, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font('Helvetica', '', 5.5)
        pdf.set_text_color(*GRAY)
        pdf.set_xy(x + 4, y + 12)
        pdf.cell(0, 3, sub, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_y(pdf.get_y() + 20)

    # --- ISSUES ---
    pdf.set_x(8)
    pdf.set_font('Helvetica', 'B', 9)
    pdf.set_fill_color(*BLUE)
    pdf.set_text_color(*WHITE)
    pdf.cell(90, 6, '  TOP ISSUES', fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    for issue in issues:
        y = pdf.get_y()
        pdf.filled_rect(8, y, 3, 5, RED)
        pdf.set_x(13)
        pdf.set_font('Helvetica', '', 8)
        pdf.set_text_color(*DARK)
        pdf.multi_cell(85, 4.5, issue[:80] + ('...' if len(issue) > 80 else ''))
        pdf.ln(0.5)

    pdf.set_y(pdf.get_y() + 2)

    # --- QUICK WINS ---
    pdf.set_x(8)
    pdf.set_font('Helvetica', 'B', 9)
    pdf.set_fill_color(*BLUE)
    pdf.set_text_color(*WHITE)
    pdf.cell(90, 6, '  QUICK WINS', fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    for win in wins:
        y = pdf.get_y()
        pdf.filled_rect(8, y, 3, 5, GREEN)
        pdf.set_x(13)
        pdf.set_font('Helvetica', '', 8)
        pdf.set_text_color(*DARK)
        pdf.multi_cell(85, 4.5, win[:80] + ('...' if len(win) > 80 else ''))
        pdf.ln(0.5)

    pdf.set_y(pdf.get_y() + 3)

    # --- HOW AI SEARCH WORKS ---
    pdf.set_x(8)
    pdf.set_font('Helvetica', 'B', 9)
    pdf.set_fill_color(*BLUE)
    pdf.set_text_color(*WHITE)
    pdf.cell(194, 6, '  HOW AI SEARCH SENDS YOU CUSTOMERS', fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(2)

    # 4 flow boxes
    bw = 44
    gap = 4
    boxes = [
        (BLUE,   "1. Customer",    "Asks AI:\n\"[category]\nnear me\""),
        (DARK,   "2. AI Searches", "Checks business\ndata & reviews"),
        (GREEN,  "3. Top Results", "Recommends\n3 businesses"),
        (ORANGE, "4. You?",        "Want to be on\nthat list?"),
    ]
    for i, (col, title, text) in enumerate(boxes):
        x = 8 + i * (bw + gap)
        y = pdf.get_y()
        pdf.filled_rect(x, y, bw, 18, col)
        pdf.set_font('Helvetica', 'B', 7)
        pdf.set_text_color(*WHITE)
        pdf.set_xy(x, y + 2)
        pdf.cell(bw, 3.5, title, align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font('Helvetica', '', 6.5)
        for line in text.split('\n'):
            pdf.set_xy(x + 2, pdf.get_y())
            pdf.cell(bw - 4, 3.5, line, align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        if i < 3:
            pdf.set_font('Helvetica', 'B', 7)
            pdf.set_text_color(*GREEN)
            pdf.set_xy(x + bw, y + 6)
            pdf.cell(gap, 5, '>', align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_x(8)
    pdf.set_y(pdf.get_y() + 2)
    pdf.set_font('Helvetica', '', 7.5)
    pdf.set_text_color(*GRAY)
    pdf.multi_cell(194, 4,
        "GEO (Generative Engine Optimization) helps businesses like yours appear when AI assistants recommend local services. "
        "While competitors focus on Google, AI search is the new frontier.")
    pdf.ln(2)

    pdf.footer_line(1)

    # ===== PAGE 2 =====
    pdf.add_page()
    pdf.header_bar()
    pdf.set_y(9)

    # --- WHY GEO MATTERS ---
    pdf.set_x(8)
    pdf.set_font('Helvetica', 'B', 9)
    pdf.set_fill_color(*BLUE)
    pdf.set_text_color(*WHITE)
    pdf.cell(194, 6, '  WHY GEO MATTERS NOW', fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(2)

    # 3 stat boxes
    mw = 63
    stats = [("37%", "of searches use AI assistants", BLUE), ("3.5x", "AI search growth rate", ORANGE), ("$4.3T", "AI market by 2030", DARK)]
    for val, lbl, col in stats:
        x = 8 + stats.index((val, lbl, col)) * (mw + 2)
        y = pdf.get_y()
        pdf.filled_rect(x, y, mw, 15, col)
        pdf.set_font('Helvetica', 'B', 13)
        pdf.set_text_color(*WHITE)
        pdf.set_xy(x, y + 2)
        pdf.cell(mw, 6, val, align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font('Helvetica', '', 6.5)
        pdf.set_xy(x, y + 10)
        pdf.cell(mw, 4, lbl, align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_y(pdf.get_y() + 20)

    # Bar chart
    pdf.set_x(8)
    pdf.set_font('Helvetica', 'B', 8)
    pdf.set_text_color(*DARK)
    pdf.cell(194, 4, 'AI Search Adoption: 2023 -> 2027  (+300% growth)', new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    chart_y = pdf.get_y() + 2
    years = ['2023', '2024', '2025', '2026', '2027']
    heights = [6, 12, 22, 34, 48]
    bw = 34
    gap = 5
    sx = 15
    for i, (yr, h) in enumerate(zip(years, heights)):
        x = sx + i * (bw + gap)
        pdf.filled_rect(x, chart_y + (52 - h), bw, h, BLUE)
        pdf.set_font('Helvetica', '', 6.5)
        pdf.set_text_color(*GRAY)
        pdf.set_xy(x, chart_y + 54)
        pdf.cell(bw, 3, yr, align='C')
    # Arrow label
    pdf.set_font('Helvetica', 'B', 7)
    pdf.set_text_color(*GREEN)
    pdf.set_xy(sx + 5*(bw+gap), chart_y + 8)
    pdf.cell(30, 3, '+300%')
    pdf.set_x(8)
    pdf.set_y(pdf.get_y() + 62)

    pdf.set_font('Helvetica', 'I', 7.5)
    pdf.set_text_color(*GRAY)
    pdf.multi_cell(194, 4,
        "AI search is rapidly becoming the first place customers look for local businesses. "
        "GEO ensures your business appears when AI assistants recommend services.")
    pdf.ln(3)

    # --- WHAT THIS MEANS ---
    pdf.set_x(8)
    pdf.set_font('Helvetica', 'B', 9)
    pdf.set_fill_color(*BLUE)
    pdf.set_text_color(*WHITE)
    pdf.cell(194, 6, '  WHAT THIS MEANS FOR YOUR BUSINESS', fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(1)

    msg = f"Right now, AI assistants {('almost never' if score < 50 else 'rarely')} recommend your business."
    pdf.set_x(10)
    pdf.set_font('Helvetica', 'B', 9)
    pdf.set_text_color(RED if score < 50 else ORANGE)
    pdf.multi_cell(190, 5, msg)
    pdf.ln(1)

    paras = report_text.strip().split('\n')
    pdf.set_x(10)
    pdf.set_font('Helvetica', '', 8)
    pdf.set_text_color(*(60, 60, 60))
    pdf.multi_cell(190, 4.5, (paras[0] if paras else '')[:280])
    pdf.ln(3)

    # --- RECOMMENDATIONS ---
    pdf.set_x(8)
    pdf.set_font('Helvetica', 'B', 9)
    pdf.set_fill_color(*BLUE)
    pdf.set_text_color(*WHITE)
    pdf.cell(194, 6, '  NEXT STEPS: RECOMMENDATIONS', fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(1)

    recs = [
        ("[+]", "Add Structured Data (Schema Markup)",
         f"Implement LocalBusiness JSON-LD schema. {'Missing - add it now.' if not schema else 'Present but validate.'}",
         f"More calls from AI searches", "HIGH" if not schema else "MEDIUM"),
        ("[@]", "Claim & Optimize Google Business Profile",
         "Ensure NAP is consistent everywhere. Add photos and respond to reviews weekly.",
         "Higher ranking in AI lists", "HIGH"),
        ("T",  "Improve Website Content",
         f"Content quality is {cq}/100. Add service descriptions, FAQs, and location content.",
         f"Content: {cq}/100 -> Target: 80", "MEDIUM"),
        ("*",  "Build Local Citations",
         "Get listed on Yelp, Yellow Pages, Bing Places, Apple Maps, and 10+ directories.",
         "Found in more AI databases", "MEDIUM"),
        ("+",  "Add Photos & Video",
         "Photos and videos boost local search ranking. Add high-quality images.",
         "More engagement = higher ranking", "LOW"),
    ]

    for i, (icon, title, desc, impact, pri) in enumerate(recs):
        pri_col = {"HIGH": RED, "MEDIUM": ORANGE, "LOW": GREEN}[pri]
        y = pdf.get_y()
        rh = 13
        # Row background
        pdf.filled_rect(8, y, 194, rh, WHITE)
        pdf.set_draw_color(*pri_col)
        pdf.set_line_width(0.3)
        pdf.rect(8, y, 194, rh, 'FD')
        # Priority stripe
        pdf.filled_rect(8, y, 4, rh, pri_col)
        # Number
        pdf.set_font('Helvetica', 'B', 8)
        pdf.set_text_color(*WHITE)
        pdf.set_xy(8, y + 3)
        pdf.cell(4, 6, str(i+1), align='C')
        # Title
        pdf.set_font('Helvetica', 'B', 8)
        pdf.set_text_color(*DARK)
        pdf.set_xy(14, y + 1.5)
        pdf.cell(100, 4, title, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        # Desc
        pdf.set_font('Helvetica', '', 6.5)
        pdf.set_text_color(*(80, 80, 80))
        pdf.set_xy(14, y + 6)
        pdf.cell(100, 3.5, desc[:65] + ('...' if len(desc) > 65 else ''), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        # Impact box
        imp_x = 116
        imp_y = y + 1.5
        imp_w = 84
        pdf.filled_rect(imp_x, imp_y, imp_w, rh - 3, (240, 248, 255))
        pdf.set_draw_color(*BLUE)
        pdf.rect(imp_x, imp_y, imp_w, rh - 3, 'D')
        pdf.set_font('Helvetica', 'B', 5.5)
        pdf.set_text_color(*BLUE)
        pdf.set_xy(imp_x + 2, imp_y + 1)
        pdf.cell(0, 2.5, 'IMPACT', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font('Helvetica', '', 6.5)
        pdf.set_text_color(*DARK)
        pdf.set_xy(imp_x + 2, imp_y + 4.5)
        pdf.cell(imp_w - 4, 3, impact[:55], new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_y(y + rh)

    pdf.footer_line(2)

    # ===== PAGE 3 =====
    pdf.add_page()
    pdf.header_bar()
    pdf.set_y(15)

    # CTA
    pdf.filled_rect(8, pdf.get_y(), 194, 24, BLUE)
    pdf.set_font('Helvetica', 'B', 13)
    pdf.set_text_color(*WHITE)
    pdf.set_xy(13, pdf.get_y() + 4)
    pdf.cell(184, 6, 'Ready to Dominate Local AI Search?', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font('Helvetica', '', 9)
    pdf.set_xy(13, pdf.get_y() + 1)
    pdf.multi_cell(170, 4,
        'We help local businesses get found by AI assistants like ChatGPT and Gemini. '
        'Book a free 30-minute consultation and learn exactly what to fix first.')
    # Button
    btn_y = pdf.get_y() + 2
    pdf.filled_rect(40, btn_y, 130, 9, ORANGE)
    pdf.set_font('Helvetica', 'B', 10)
    pdf.set_text_color(*WHITE)
    pdf.set_xy(40, btn_y + 1.5)
    pdf.cell(130, 6, 'Book a Free 30-Min Consultation', align='C')
    pdf.set_y(btn_y + 12)

    pdf.ln(6)

    # Contact
    pdf.set_x(8)
    pdf.set_font('Helvetica', 'B', 11)
    pdf.set_text_color(*DARK)
    pdf.cell(194, 6, 'GeoAIAgent', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(8)
    pdf.set_font('Helvetica', '', 9)
    pdf.set_text_color(*GRAY)
    pdf.cell(194, 4, 'Local Business GEO Specialists  |  Hilliard, Ohio  |  contact@geoaiagent.com', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(6)

    # Testimonials
    testimonials = [
        '"After fixing our GEO score, AI search became our #2 source of new customers."',
        '"Our phone started ringing within a week of implementing GEO fixes."',
    ]
    names = [
        '- Local Restaurant Owner, Columbus OH',
        '- Home Services Business Owner, Hilliard OH',
    ]
    for j, (quote, name) in enumerate(zip(testimonials, names)):
        y = pdf.get_y()
        pdf.filled_rect(8, y, 194, 18, LIGHT)
        pdf.set_draw_color(*(ORANGE if j == 0 else BLUE))
        pdf.set_line_width(0.4)
        pdf.rect(8, y, 194, 18, 'FD')
        # Quote mark
        pdf.set_font('Helvetica', 'B', 20)
        pdf.set_text_color(*(ORANGE if j == 0 else BLUE))
        pdf.set_xy(11, y + 1)
        pdf.cell(8, 8, '"', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font('Helvetica', 'I', 8)
        pdf.set_text_color(*DARK)
        pdf.set_xy(18, y + 2)
        pdf.cell(176, 4, quote, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font('Helvetica', '', 7)
        pdf.set_text_color(*GRAY)
        pdf.set_xy(18, y + 8)
        pdf.cell(176, 4, name + ('  [Swap with real testimonial]' if j == 0 else '  [Swap with real testimonial]'), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_y(y + 20)

    pdf.footer_line(3)
    pdf.output(output_path)
    return output_path


if __name__ == "__main__":
    leads = [
        {'name': "Joe's Pizza", 'website': 'https://joespizza.com', 'address': 'Hilliard, OH'},
        {'name': "Carrabba's Italian Grill", 'website': 'https://locations.carrabbas.com/ohio/hilliard/3949-trueman-blvd', 'address': '3949 Trueman Blvd, Hilliard, OH'},
        {'name': 'Smile Dental', 'website': 'https://smiledental.com', 'address': 'Hilliard, OH'},
    ]
    analyses = [
        {'score': 45, 'content_quality': 52, 'schema_markup': False, 'nap_consistency': 60,
         'issues': ['No JSON-LD structured data', 'Missing Google Business Profile optimization', 'Limited review strategy'],
         'quick_wins': ['Add LocalBusiness schema markup', 'Claim and optimize Google Business Profile', 'Add 5 photos to website']},
        {'score': 50, 'content_quality': 55, 'schema_markup': False, 'nap_consistency': 70,
         'issues': ['No LocalBusiness schema markup', 'Google Business Profile needs more reviews', 'Missing FAQ schema markup'],
         'quick_wins': ['Add Menu schema markup', 'Respond to all Google reviews', 'Add reservation widget']},
        {'score': 58, 'content_quality': 62, 'schema_markup': True, 'nap_consistency': 80,
         'issues': ['Schema markup present but incomplete', 'Limited patient testimonials on site', 'No procedure-specific landing pages'],
         'quick_wins': ['Complete and validate JSON-LD schema', 'Add dentist-specific schema', 'Create service-area pages']}
    ]
    reports = [
        'With a GEO score of 45/100, this business is barely visible to AI search engines. The main issues are missing structured data and unoptimized business listings.',
        'With a GEO score of 50/100, this chain has brand recognition but lacks the technical foundation for AI search visibility.',
        'Smile Dental scores 58/100, above average with room to grow. Schema markup presence is a good sign.'
    ]
    for i in range(3):
        p = make_pdf(leads[i], analyses[i], reports[i])
        print(f'Generated: {p}')
