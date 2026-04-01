#!/usr/bin/env python3
"""GeoAIAgent - Audit Page"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))

import streamlit as st
import json
import plotly.graph_objects as go
import plotly.express as px
from database import init_db, add_lead, update_lead_audit, get_lead
from ollama_client import analyze_website, OLLAMA_HOST
from premium_pdf import make_premium_pdf

st.set_page_config(page_title="Audit - GeoAIAgent", page_icon="🦞")
st.markdown("## 🔍 GEO Audit")

# ── Audit Form ────────────────────────────────────────────────────────────────
with st.container():
    st.markdown("### Enter a URL to audit")
    col_url, col_btn = st.columns([4, 1])
    with col_url:
        url_input = st.text_input(
            "Website URL",
            placeholder="https://riversidethaicolumbus.com",
            label_visibility="collapsed"
        )
    with col_btn:
        audit_btn = st.button("🚀 Run Audit", use_container_width=True)

st.markdown("---")

# ── Quick Add Lead ────────────────────────────────────────────────────────────
with st.expander("➕ Or add as lead first (without running audit)"):
    with st.form("quick_add", clear_on_submit=True):
        col_n, col_w = st.columns(2)
        with col_n:
            q_name = st.text_input("Business Name", placeholder="Business Name")
        with col_w:
            q_url = st.text_input("Website", placeholder="https://...")
        q_addr = st.text_input("Address")
        q_ind = st.selectbox("Industry", ["Restaurant", "Medical", "Legal", "Home Services", "Auto", "Retail", "Other"])
        if st.form_submit_button("Add Lead"):
            if q_name:
                lid = add_lead(name=q_name, website=q_url, address=q_addr, industry=q_ind, source="web_ui")
                st.success(f"Lead added: ID {lid}")

# ── Run Audit ─────────────────────────────────────────────────────────────────
if audit_btn and url_input:
    with st.spinner("🔍 Analyzing website... (may take 30-60s)"):
        try:
            analysis = analyze_website(
                content=f"Website: {url_input}",
                url=url_input,
                model="reasoning"
            )
            st.session_state['last_analysis'] = analysis
            st.session_state['last_url'] = url_input
        except Exception as e:
            st.error(f"Audit failed: {e}")
            analysis = None

# ── Show Results ──────────────────────────────────────────────────────────────
analysis = st.session_state.get('last_analysis')
url_input = st.session_state.get('last_url', '')

if analysis and 'error' not in analysis:
    score = analysis.get('score', 0)
    
    # Score header
    scol = "🟢 Excellent" if score >= 70 else "🟡 Good" if score >= 60 else "🟠 Needs Work" if score >= 50 else "🔴 Poor"
    col_s, col_b = st.columns([1, 3])
    with col_s:
        st.markdown(f"## 🎯 Score: **{score}/100**")
        st.markdown(scol)
    with col_b:
        # Gauge chart
        fig_gauge = go.Figure(go.Indicator(
            mode="gauge+number",
            value=score,
            domain={'x': [0, 1], 'y': [0, 1]},
            gauge={
                'axis': {'range': [0, 100], 'tickcolor': '#fafafa'},
                'bar': {'color': '#238636' if score >= 70 else '#f0a500' if score >= 50 else '#f85149'},
                'steps': [
                    {'range': [0, 50], 'color': '#2d1f1f'},
                    {'range': [50, 70], 'color': '#2d2a1a'},
                    {'range': [70, 100], 'color': '#1a2e1a'},
                ],
                'threshold': {
                    'line': {'color': '#58a6ff', 'width': 4},
                    'thickness': 0.75,
                    'value': score
                }
            }
        ))
        fig_gauge.update_layout(
            paper_bgcolor='#161b22', font={'color': '#fafafa'},
            height=180, margin=dict(l=10, r=10, t=30, b=10)
        )
        st.plotly_chart(fig_gauge, use_container_width=True)

    st.markdown("---")

    # ── Radar Chart (10 factors) ──────────────────────────────────────────────
    st.markdown("### 🕸️ 10-Factor Breakdown")
    
    factors = [
        ("Content Quality", analysis.get('content_quality', 0), "#00a0b4"),
        ("Schema Markup", int(bool(analysis.get('schema_markup'))) * 100, "#e67e22"),
        ("NAP Consistency", analysis.get('nap_consistency', analysis.get('business_info', 0)), "#00a0b4"),
        ("Authority", analysis.get('authority', 50), "#0a2866"),
        ("Freshness", analysis.get('freshness', 0), "#1da01d"),
        ("Multimedia", analysis.get('multimedia', analysis.get('media_quality', 0)), "#00a0b4"),
        ("Page Experience", analysis.get('page_experience', 0), "#0a2866"),
        ("Local Relevance", analysis.get('local_relevance', 0), "#1da01d"),
        ("AI Citation", analysis.get('ai_citation', analysis.get('ai_citation_likelihood', 0)), "#e67e22"),
        ("Overall Authority", analysis.get('authority', 50), "#0a2866"),
    ]
    
    labels = [f[0] for f in factors]
    values = [f[1] for f in factors]
    colors = [f[2] for f in factors]
    
    fig_radar = go.Figure()
    fig_radar.add_trace(go.Scatterpolar(
        r=values + [values[0]],
        theta=labels + [labels[0]],
        fill='toself',
        fillcolor='rgba(0,160,180,0.2)',
        line=dict(color='#00a0b4', width=2),
        marker=dict(color=colors, size=8),
        hoverinfo='r+theta',
    ))
    fig_radar.update_layout(
        polar=dict(
            bgcolor='#161b22',
            radialaxis=dict(
                range=[0, 100],
                tickcolor='#8b949e',
                gridcolor='#30363d',
                tickfont=dict(color='#8b949e'),
            ),
            angularaxis=dict(
                tickcolor='#8b949e',
                gridcolor='#30363d',
                tickfont=dict(color='#8b949e'),
            )
        ),
        paper_bgcolor='#161b22',
        font=dict(color='#fafafa'),
        height=450,
        margin=dict(l=40, r=40, t=30, b=40),
    )
    st.plotly_chart(fig_radar, use_container_width=True)

    # ── Issues & Quick Wins ────────────────────────────────────────────────────
    col_i, col_w = st.columns(2)
    with col_i:
        st.markdown("#### ⚠️ Issues Found")
        issues = analysis.get('issues', [])
        if issues:
            for issue in issues:
                st.markdown(f"- 🔴 {issue}")
        else:
            st.success("✅ No critical issues!")
    
    with col_w:
        st.markdown("#### ⚡ Quick Wins")
        quick_wins = analysis.get('quick_wins', [])
        if quick_wins:
            for win in quick_wins:
                st.markdown(f"- 🟢 {win}")
        else:
            st.info("Run more detailed analysis for recommendations.")

    st.markdown("---")

    # ── Generate PDF Report ────────────────────────────────────────────────────
    st.markdown("### 📄 Generate PDF Report")
    
    lead_name = st.text_input("Business name for report", value=url_input.replace('https://', '').replace('http://', '').split('/')[0])
    lead_addr = st.text_input("Address", placeholder="123 Main St, City, ST")
    lead_ind = st.selectbox("Industry", ["Restaurant", "Medical", "Legal", "Home Services", "Auto", "Retail", "Other"])
    
    if st.button("📥 Generate PDF Report", use_container_width=True):
        lead_data = {
            'name': lead_name or "Business",
            'website': url_input,
            'address': lead_addr,
            'industry': lead_ind,
        }
        try:
            pdf_path = make_premium_pdf(lead_data, analysis)
            st.success(f"✅ Report saved: `{pdf_path}`")
            
            # Offer download
            with open(pdf_path, "rb") as f:
                st.download_button(
                    "📥 Download PDF",
                    f,
                    file_name=os.path.basename(pdf_path),
                    mime="application/pdf",
                    use_container_width=True
                )
        except Exception as e:
            st.error(f"PDF generation failed: {e}")
            import traceback
            st.code(traceback.format_exc())

elif analysis and 'error' in analysis:
    st.error(f"Audit error: {analysis.get('error')}")

else:
    # Empty state
    st.info("👆 Enter a URL above and click **Run Audit** to analyze a website.")
    st.markdown("""
    **What we check (10 factors):**
    1. Content Quality - Words, structure, uniqueness
    2. Schema Markup - JSON-LD structured data
    3. NAP Consistency - Name, Address, Phone
    4. Authority Signals - Backlinks, citations
    5. Content Freshness - Last updated date
    6. Multimedia - Images, video, alt text
    7. Page Experience - Load speed, mobile
    8. Local Relevance - Local keywords, city/state
    9. AI Citation Score - How likely AI cites this business
    10. Overall Authority - Referral domains & mentions
    """)
