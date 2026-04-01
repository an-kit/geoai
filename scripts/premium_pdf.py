#!/usr/bin/env python3
"""
GeoAIAgent - Premium PDF Report Generator v7
8-page professional report with agency branding support.
"""

import os
import re
import warnings
from datetime import datetime
from typing import Optional

warnings.filterwarnings("ignore")

from fpdf import FPDF
from fpdf.enums import XPos, YPos

REPORTS_DIR = "/Users/4155ivy/.openclaw/workspace/geoai/reports"

# Color Palette
NAVY    = (15,   40,  90)
TEAL    = (0,   155, 180)
ORANGE  = (230, 100,  30)
GREEN   = (30,  160,  80)
RED     = (200,  50,  40)
GRAY    = (120, 120, 120)
LGRAY   = (240, 242, 246)
MGRAY   = (180, 185, 195)
WHITE   = (255, 255, 255)
BLACK   = ( 20,  25,  35)

# Unicode replacements for FPDF (latin-1 only)
UNICODE_REPLACE = {
    '\u2014': '--',   # em dash
    '\u2013': '-',   # en dash
    '\u2022': '*',   # bullet
    '\u2713': '[OK]',
    '\u00a0': ' ',
    '\u2019': "'",
    '\u2018': "'",
    '\u201c': '"',
    '\u201d': '"',
    '\u2014': '--',
}


def _u(text: str) -> str:
    """Strip unicode chars FPDF can't handle."""
    for old, new in UNICODE_REPLACE.items():
        text = text.replace(old, new)
    return text


class GeoPDFPremium(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=20)
        self.set_margins(15, 15, 15)

    def filled_rect(self, x, y, w, h, color):
        self.set_fill_color(*color)
        self.rect(x, y, w, h, 'F')

    def section_header(self, title, color=TEAL, y=None):
        if y is not None:
            self.set_y(y)
        self.set_x(15)
        self.filled_rect(15, self.get_y(), 180, 8, color)
        self.set_font('Helvetica', 'B', 10)
        self.set_text_color(*WHITE)
        self.set_xy(17, self.get_y() + 1)
        self.cell(176, 6, _u(title), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(4)

    def factor_row(self, label, score, color=TEAL, note=''):
        bar_x, bar_y, bar_w, bar_h = 80, self.get_y() + 1, 90, 6
        self.set_font('Helvetica', '', 8)
        self.set_text_color(*BLACK)
        self.set_xy(15, bar_y)
        self.cell(64, 6, _u(label), align='R')
        self.filled_rect(bar_x, bar_y, bar_w, bar_h, LGRAY)
        filled = int(bar_w * score / 100)
        self.filled_rect(bar_x, bar_y, filled, bar_h, color)
        self.set_font('Helvetica', 'B', 7)
        self.set_text_color(*WHITE)
        if filled > 16:
            self.set_xy(bar_x + 3, bar_y + 1)
            self.cell(bar_w - 6, 4, f"{score}/100")
        self.set_y(bar_y + bar_h + 2)
        if note:
            self.set_x(80)
            self.set_font('Helvetica', 'I', 7)
            self.set_text_color(*GRAY)
            self.cell(90, 4, _u(note))


def make_premium_pdf(lead: dict, analysis: dict, output_path: str = None,
                     branding: dict = None) -> str:
    """
    Generate an 8-page premium GEO audit report.

    Args:
        lead: {'name', 'website', 'address', 'phone', 'industry', 'notes'}
        analysis: {
            'score': 0-100,
            'content_quality', 'schema_markup', 'authority', 'freshness',
            'multimedia', 'page_experience', 'business_info', 'ai_citation',
            'local_relevance', 'nap_consistency',
            'issues': [], 'quick_wins': [], 'recommendations': [],
            'executive_summary': str,
            'competitive_landscape': [{name, website, score, advantage}]
        }
        branding: optional {'agency_name', 'primary_color'}
    Returns: path to saved PDF
    """
    os.makedirs(REPORTS_DIR, exist_ok=True)

    if output_path is None:
        safe = "".join(c for c in lead.get('name', 'Business') if c.isalnum() or c in ' -').strip().replace(' ', '_')[:40]
        output_path = os.path.join(REPORTS_DIR, f"{safe}_GEO_Premium_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf")

    a = {k: (v if v is not None else 0) for k, v in analysis.items()}
    score = a.get('score', 0)
    scolor = GREEN if score >= 70 else ORANGE if score >= 50 else RED
    sname  = "Excellent" if score >= 80 else "Good" if score >= 60 else "Needs Work" if score >= 40 else "Poor"
    agency_name = (branding or {}).get('agency_name', 'GeoAIAgent')
    pcolor = branding.get('primary_color', TEAL) if branding else TEAL

    pdf = GeoPDFPremium()

    # ── PAGE 1: Cover ──────────────────────────────────────────
    pdf.add_page()
    pdf.set_margins(0, 0, 0)
    pdf.filled_rect(0, 0, 210, 297, NAVY)
    pdf.filled_rect(0, 0, 8, 297, TEAL)

    pdf.set_xy(15, 40)
    pdf.set_font('Helvetica', 'B', 26)
    pdf.set_text_color(*WHITE)
    pdf.multi_cell(175, 12, f"{_u(lead.get('name', 'Business'))}\nGEO Audit Report", align='L')

    pdf.set_xy(15, 95)
    pdf.set_font('Helvetica', '', 11)
    pdf.set_text_color(*MGRAY)
    if lead.get('website'):
        pdf.cell(175, 7, _u(lead['website']))
        pdf.ln(7)
    if lead.get('address'):
        pdf.cell(175, 7, _u(lead['address']))
        pdf.ln(7)

    # Score card
    pdf.filled_rect(15, 140, 110, 60, (25, 50, 100))
    pdf.set_xy(20, 148)
    pdf.set_font('Helvetica', '', 10)
    pdf.set_text_color(*MGRAY)
    pdf.cell(50, 7, 'Overall GEO Score')
    pdf.set_xy(20, 158)
    pdf.set_font('Helvetica', 'B', 40)
    pdf.set_text_color(*WHITE)
    pdf.cell(60, 20, f"{score}")
    pdf.set_font('Helvetica', '', 14)
    pdf.set_xy(78, 165)
    pdf.cell(25, 12, f"/100")
    pdf.set_font('Helvetica', 'B', 12)
    pdf.set_xy(20, 180)
    pdf.set_text_color(scolor)
    pdf.cell(100, 7, sname)

    pdf.set_xy(15, 215)
    pdf.set_font('Helvetica', '', 9)
    pdf.set_text_color(*MGRAY)
    pdf.cell(175, 6, f"Prepared by: {_u(agency_name)}")
    pdf.ln(6)
    pdf.cell(175, 6, f"Date: {datetime.now().strftime('%B %d, %Y')}")
    pdf.ln(6)
    pdf.cell(175, 6, f"Industry: {_u(lead.get('industry', 'Local Business'))}")

    pdf.set_xy(15, 280)
    pdf.set_font('Helvetica', 'I', 8)
    pdf.set_text_color(*MGRAY)
    pdf.cell(175, 5, "Confidential -- Prepared for client use only")

    pdf.set_margins(15, 15, 15)

    # ── PAGE 2: Executive Summary ──────────────────────────────
    pdf.add_page()
    pdf.section_header("Executive Summary", color=NAVY)
    pdf.ln(2)

    summary = a.get('executive_summary', '')
    if not summary:
        summary = (
            f"{lead.get('name', 'This business')} received an overall GEO score of "
            f"{score}/100 ({sname}). The audit evaluated 10 factors across content "
            f"quality, technical SEO, business information consistency, and AI citation "
            f"likelihood. "
            f"{'Key strengths include strong schema markup and fresh content.' if a.get('schema_markup') else 'Priority improvements include adding structured data and improving content freshness.'}"
        )

    pdf.set_font('Helvetica', '', 10)
    pdf.set_text_color(*BLACK)
    # Strip **bold** markers for PDF, write as plain text
    summary_clean = re.sub(r'\*\*([^*]+)\*\*', r'\1', summary)
    pdf.multi_cell(175, 5.5, _u(summary_clean))
    pdf.ln(8)

    wins = a.get('quick_wins', []) or []
    if wins:
        pdf.section_header("Quick Wins", color=GREEN)
        for i, win in enumerate(wins[:5], 1):
            pdf.set_x(18)
            pdf.set_font('Helvetica', 'B', 9)
            pdf.set_text_color(*GREEN)
            pdf.cell(8, 5, f"{i}.")
            pdf.set_font('Helvetica', '', 9)
            pdf.set_text_color(*BLACK)
            pdf.multi_cell(155, 5, _u(str(win)))
            pdf.ln(1)

    # ── PAGE 3: Score Breakdown ────────────────────────────────
    pdf.add_page()
    pdf.section_header("Score Breakdown -- 10 Factors", color=NAVY)
    pdf.ln(2)

    factors = [
        ("Content Quality",     a.get('content_quality', 0),  TEAL,   "Words, structure, uniqueness, readability"),
        ("Schema Markup",       int(bool(a.get('schema_markup'))) * 100, ORANGE, "JSON-LD structured data presence"),
        ("NAP Consistency",     a.get('nap_consistency', a.get('business_info', 0)), TEAL, "Name, Address, Phone consistency"),
        ("Authority Signals",   a.get('authority', 0),  NAVY,    "Backlinks, citations, domain age"),
        ("Content Freshness",   a.get('freshness', 0),  GREEN,   "Last updated date, publishing cadence"),
        ("Multimedia",          a.get('multimedia', 0),  TEAL,    "Images, video, alt text, captions"),
        ("Page Experience",     a.get('page_experience', 0), NAVY,  "Load speed, mobile, Core Web Vitals"),
        ("Local Relevance",     a.get('local_relevance', 0),  GREEN, "Local keywords, city/state, reviews"),
        ("AI Citation Score",   a.get('ai_citation', 0),  ORANGE, "How likely AI cites this business"),
        ("Overall Authority",   a.get('authority', 0),  NAVY,    "Referral domains and mentions"),
    ]
    for label, val, color, note in factors:
        pdf.factor_row(label, val, color, note)

    pdf.ln(6)
    pdf.set_font('Helvetica', '', 7)
    pdf.set_text_color(*GRAY)
    legend = [(">=70 Excellent", GREEN), ("60-69 Good", TEAL), ("50-59 Average", ORANGE), ("<50 Poor", RED)]
    x = 15
    for lbl, lc in legend:
        pdf.set_fill_color(*lc)
        pdf.rect(x, pdf.get_y() + 1, 4, 4, 'F')
        pdf.set_x(x + 5)
        pdf.cell(30, 5, lbl)
        x += 45

    # ── PAGE 4: Key Issues ──────────────────────────────────────
    pdf.add_page()
    pdf.section_header("Critical Issues Found", color=RED)
    pdf.ln(2)

    issues = a.get('issues', []) or []
    if not issues:
        pdf.set_font('Helvetica', '', 10)
        pdf.set_text_color(*GREEN)
        pdf.cell(175, 8, "No critical issues found -- your GEO foundation is solid!")
    else:
        for i, issue in enumerate(issues[:8], 1):
            y0 = pdf.get_y()
            pdf.filled_rect(15, y0, 180, 14, LGRAY)
            pdf.filled_rect(15, y0, 4, 14, RED)
            pdf.set_xy(22, y0 + 2)
            pdf.set_font('Helvetica', 'B', 9)
            pdf.set_text_color(*RED)
            pdf.cell(8, 5, f"#{i}")
            pdf.set_font('Helvetica', '', 9)
            pdf.set_text_color(*BLACK)
            pdf.multi_cell(163, 5, _u(str(issue)))
            pdf.ln(3)

    # ── PAGES 5-6: Factor Deep-Dives ────────────────────────────
    deep_dives = [
        ("Content Quality",  a.get('content_quality', 0),  TEAL,   a.get('content_notes', '')),
        ("Schema Markup",    int(bool(a.get('schema_markup'))) * 100, ORANGE, a.get('schema_notes', '')),
    ]
    for title, val, color, notes in deep_dives:
        pdf.add_page()
        pdf.section_header(f"Deep Dive: {title}", color=color)
        pdf.ln(2)
        y0 = pdf.get_y()
        # Draw circle score
        r = 18
        pdf.set_fill_color(*color)
        pdf.ellipse(15, y0, r * 2, r * 2, 'F')
        pdf.set_font('Helvetica', 'B', 14)
        pdf.set_text_color(*WHITE)
        pdf.set_xy(15 + r - 8, y0 + r - 5)
        pdf.cell(16, 8, f"{val}", align='C')
        pdf.set_xy(15, y0 + 40)
        pdf.set_font('Helvetica', 'B', 16)
        pdf.set_text_color(*color)
        pdf.cell(50, 10, f"{val}/100")
        pdf.set_font('Helvetica', '', 9)
        pdf.set_text_color(*GRAY)
        pdf.set_xy(15, y0 + 52)
        status = "Strong" if val >= 70 else "Moderate" if val >= 50 else "Weak"
        pdf.cell(50, 5, status)
        pdf.ln(60)
        if notes:
            pdf.set_font('Helvetica', '', 9)
            pdf.set_text_color(*BLACK)
            pdf.multi_cell(175, 5, _u(notes))
        else:
            pdf.set_font('Helvetica', 'I', 9)
            pdf.set_text_color(*GRAY)
            pdf.cell(175, 8, "No additional analysis available for this factor.")

    # ── PAGE 7: Competitive Landscape ───────────────────────────
    pdf.add_page()
    pdf.section_header("Competitive Landscape", color=NAVY)
    pdf.ln(2)

    competitors = a.get('competitive_landscape', []) or []
    if not competitors:
        pdf.set_font('Helvetica', 'I', 9)
        pdf.set_text_color(*GRAY)
        pdf.cell(175, 8, "No competitor data. Run the enrichment pipeline to identify competitors.")
    else:
        for comp in competitors[:5]:
            y0 = pdf.get_y()
            cname = _u(comp.get('name', 'Competitor'))
            csite = _u(comp.get('website', ''))
            cscore = comp.get('score', 0)
            ccol = GREEN if cscore >= 70 else ORANGE if cscore >= 50 else RED
            pdf.filled_rect(15, y0, 180, 18, LGRAY)
            pdf.set_xy(20, y0 + 2)
            pdf.set_font('Helvetica', 'B', 9)
            pdf.set_text_color(*NAVY)
            pdf.cell(100, 5, cname)
            pdf.set_font('Helvetica', '', 8)
            pdf.set_text_color(*GRAY)
            pdf.set_xy(20, y0 + 8)
            pdf.cell(100, 4, csite)
            pdf.set_fill_color(*ccol)
            pdf.ellipse(160, y0 + 2, 20, 14, 'F')
            pdf.set_font('Helvetica', 'B', 9)
            pdf.set_text_color(*WHITE)
            pdf.set_xy(160, y0 + 5)
            pdf.cell(20, 8, f"{cscore}", align='C')
            pdf.ln(20)
        pdf.ln(2)
        pdf.set_font('Helvetica', 'I', 8)
        pdf.set_text_color(*GRAY)
        pdf.cell(175, 5, "Competitive data sourced from public indexes. Scores are GeoAIAgent estimates.")

    # ── PAGE 8: Action Plan ────────────────────────────────────
    pdf.add_page()
    pdf.section_header("Recommended Action Plan", color=TEAL)
    pdf.ln(2)

    recs = a.get('recommendations', []) or issues or [
        "Add or validate JSON-LD schema markup on your homepage",
        "Update your 'Last Reviewed' or publishing date to within 90 days",
        "Ensure NAP (Name, Address, Phone) is identical across all directories",
        "Add at least 2 images with descriptive alt text",
        "Claim and optimize your Google Business Profile",
        "Build 3-5 citations on authoritative local directories",
    ]

    priorities = ["HIGH", "MEDIUM", "LOW"]
    colors_p   = [RED, ORANGE, GREEN]
    for i, rec in enumerate(recs[:9]):
        y0 = pdf.get_y()
        p  = priorities[min(i // 3, 2)]
        pc = colors_p[min(i // 3, 2)]
        pdf.filled_rect(15, y0, 180, 10, LGRAY)
        pdf.filled_rect(15, y0, 3, 10, pc)
        pdf.set_xy(22, y0 + 2)
        pdf.set_font('Helvetica', 'B', 8)
        pdf.set_text_color(*pc)
        pdf.cell(15, 5, p)
        pdf.set_font('Helvetica', '', 8)
        pdf.set_text_color(*BLACK)
        pdf.set_x(40)
        pdf.cell(150, 5, _u(str(rec))[:90])
        pdf.ln(12)

    pdf.ln(4)
    pdf.set_font('Helvetica', '', 8)
    pdf.set_text_color(*GRAY)
    pdf.cell(175, 5, f"This report was generated by {_u(agency_name)} using GeoAIAgent.")
    pdf.ln(4)
    pdf.cell(175, 5, "For questions contact your account manager or visit geoaiagent.ai")

    pdf.output(output_path)
    return output_path


if __name__ == '__main__':
    test_lead = {
        'name': 'Riverside Thai Restaurant',
        'website': 'https://riversidethaicolumbus.com',
        'address': '1424 Broad St, Columbus, OH 43205',
        'industry': 'Restaurant',
    }
    test_analysis = {
        'score': 63,
        'content_quality': 65,
        'schema_markup': False,
        'authority': 45,
        'freshness': 30,
        'multimedia': 55,
        'page_experience': 70,
        'business_info': 80,
        'ai_citation': 40,
        'local_relevance': 75,
        'issues': [
            'No JSON-LD structured data found on homepage',
            'Content last updated 2+ years ago',
            'Missing Google Business Profile optimization',
            'Only 1 image with alt text',
            'No citations on authoritative local directories',
        ],
        'quick_wins': [
            'Add JSON-LD LocalBusiness schema today',
            'Update page dates to show recent review',
            'Claim and fill out Google Business Profile',
        ],
        'recommendations': [
            'Add structured data markup (LocalBusiness + Restaurant schema)',
            'Refresh homepage content with current menu highlights',
            'Claim Bing Places and Apple Maps listings',
            'Add photo gallery with descriptive alt attributes',
            'Build citations on Yelp, TripAdvisor, Zomato, and Infatuation',
        ],
    }
    path = make_premium_pdf(test_lead, test_analysis)
    print(f"Premium report: {path}")
