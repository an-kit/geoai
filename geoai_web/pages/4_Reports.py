#!/usr/bin/env python3
"""GeoAIAgent - Reports Page"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))

import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime
import glob

st.set_page_config(page_title="Reports - GeoAIAgent", page_icon="🦞")
st.markdown("## 📄 Reports")

REPORTS_DIR = "/Users/4155ivy/.openclaw/workspace/geoai/reports"
DB_PATH = "/Users/4155ivy/.openclaw/workspace/geoai/db/geoai.db"

# ── Load reports from DB ──────────────────────────────────────────────────────
def get_reports():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("""
        SELECT r.id, r.file_path, r.created_at, l.name as lead_name, l.website, l.geo_score
        FROM reports r
        LEFT JOIN leads l ON r.lead_id = l.id
        ORDER BY r.created_at DESC
    """)
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]

# ── Load from filesystem if DB empty ──────────────────────────────────────────
def get_fs_reports():
    if not os.path.exists(REPORTS_DIR):
        return []
    files = glob.glob(os.path.join(REPORTS_DIR, "*_GEO_Premium_*.pdf"))
    reports = []
    for f in sorted(files, key=os.path.getmtime, reverse=True):
        fname = os.path.basename(f)
        name = fname.split('_GEO_Premium_')[0].replace('_', ' ')
        reports.append({
            'file_path': f,
            'lead_name': name,
            'created_at': datetime.fromtimestamp(os.path.getmtime(f)).strftime('%Y-%m-%d %H:%M'),
            'geo_score': None,
            'id': None,
        })
    return reports

# ── Filter by client ──────────────────────────────────────────────────────────
st.markdown("### Generated PDF Reports")

reports = get_reports()
if not reports:
    reports = get_fs_reports()

# Filter
col_f1, col_f2 = st.columns([2, 2])
with col_f1:
    search_report = st.text_input("🔍 Search by business name", placeholder="Search...")
with col_f2:
    sort_by = st.selectbox("Sort by", ["Newest first", "Oldest first", "Name A-Z"])

if search_report:
    reports = [r for r in reports if search_report.lower() in r.get('lead_name', '').lower()]

if sort_by == "Oldest first":
    reports = list(reversed(reports))
elif sort_by == "Name A-Z":
    reports = sorted(reports, key=lambda r: r.get('lead_name', ''))

st.markdown(f"**Found {len(reports)} report(s)**")
st.markdown("---")

# ── Reports Grid ─────────────────────────────────────────────────────────────
if reports:
    # Batch download
    if len(reports) > 1:
        all_paths = [r['file_path'] for r in reports if os.path.exists(r['file_path'])]
        if all_paths and st.button("📦 Download All Reports (.zip)"):
            import zipfile, io
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
                for p in all_paths:
                    zf.write(p, os.path.basename(p))
            st.download_button(
                "📥 Download All PDFs",
                zip_buffer.getvalue(),
                file_name="geoai_reports.zip",
                mime="application/zip",
                use_container_width=True
            )

    # Individual report cards
    for r in reports:
        with st.container():
            col_r1, col_r2, col_r3 = st.columns([3, 1, 1])
            
            with col_r1:
                st.markdown(f"### 🏢 {r.get('lead_name', 'Unknown Business')}")
                st.markdown(f"📅 {r.get('created_at', 'Unknown date')}")
                if r.get('website'):
                    st.markdown(f"🔗 {r['website']}")
                if r.get('geo_score'):
                    st.markdown(f"🎯 Score: **{r['geo_score']}/100**")
            
            with col_r2:
                if os.path.exists(r['file_path']):
                    st.markdown("✅ File exists")
                    # File size
                    size_kb = os.path.getsize(r['file_path']) // 1024
                    st.caption(f"{size_kb} KB")
                else:
                    st.warning("⚠️ File missing")
            
            with col_r3:
                if os.path.exists(r['file_path']):
                    with open(r['file_path'], 'rb') as f:
                        st.download_button(
                            "📥 Download",
                            f,
                            file_name=os.path.basename(r['file_path']),
                            mime="application/pdf",
                            use_container_width=True
                        )
                else:
                    if st.button(f"🗑️ Remove from list", key=f"del_{r['id']}"):
                        st.info("File was already missing from disk.")
            
            st.markdown("---")
else:
    st.info("No reports generated yet. Go to the **Audit** page to generate your first report!")

# ── Generate New Report ─────────────────────────────────────────────────────
st.markdown("### ➕ Generate New Report")
st.info("Use the **🔍 Audit** page to run an audit and generate a new PDF report.")
