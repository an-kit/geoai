#!/usr/bin/env python3
"""GeoAIAgent - Dashboard Page"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from database import get_stats, get_leads_by_status, init_db
from datetime import datetime, timedelta

st.set_page_config(page_title="Dashboard - GeoAIAgent", page_icon="🦞")

# ── Init ──────────────────────────────────────────────────────────────────────
init_db()
stats = get_stats()

# ── Header ───────────────────────────────────────────────────────────────────
col1, col2, col3 = st.columns(3)
st.markdown("## 📊 Dashboard")
st.markdown(f"*{datetime.now().strftime('%B %d, %Y')}*")
st.markdown("---")

# ── KPI Cards ─────────────────────────────────────────────────────────────────
total_leads = stats.get('total_leads', 0)
avg_score = stats.get('avg_geo_score', 0)
by_status = stats.get('by_status', {})
audited_count = by_status.get('audited', 0)
emails_sent = stats.get('emails_sent', 0)

# Calculate at-risk (< 50)
try:
    at_risk = len([l for l in get_leads_by_status('audited', 9999) if l.get('geo_score') and l['geo_score'] < 50])
except:
    at_risk = 0

kpi1, kpi2, kpi3, kpi4 = st.columns(4)
kpi1.metric("📋 Total Leads", total_leads)
kpi2.metric("🔍 Audited", audited_count)
kpi3.metric("📈 Avg Score", f"{avg_score}/100" if avg_score else "N/A")
kpi4.metric("🚨 At Risk (<50)", at_risk, delta="Needs attention" if at_risk > 0 else "All good")

st.markdown("---")

# ── Charts ────────────────────────────────────────────────────────────────────
col_chart1, col_chart2 = st.columns(2)

# Get all audited leads for charts
all_leads = []
for status in ['new', 'audited', 'processed', 'contacted', 'won']:
    try:
        all_leads.extend(get_leads_by_status(status, 9999))
    except:
        pass

# Line chart: scores over time
with col_chart1:
    st.markdown("### 📈 Scores Over Time")
    scored_leads = [l for l in all_leads if l.get('geo_score') is not None]
    if scored_leads:
        df_scores = pd.DataFrame(scored_leads)
        df_scores['updated_at'] = pd.to_datetime(df_scores.get('updated_at', pd.Series()), errors='coerce')
        df_scores = df_scores.dropna(subset=['updated_at'])
        if not df_scores.empty:
            df_scores = df_scores.sort_values('updated_at')
            fig_line = px.line(
                df_scores, x='updated_at', y='geo_score',
                color='name', markers=True,
                color_discrete_sequence=px.colors.qualitative.Plotly
            )
            fig_line.update_layout(
                plot_bgcolor='#161b22',
                paper_bgcolor='#161b22',
                font_color='#fafafa',
                legend=dict(orientation="h", yanchor="bottom", y=-0.4, xanchor="center", x=0.5),
                height=350,
                margin=dict(b=80),
            )
            fig_line.update_traces(line=dict(width=2))
            st.plotly_chart(fig_line, use_container_width=True)
        else:
            st.info("No time-series data yet. Audit some leads to see trends!")
    else:
        st.info("No audited leads yet. Go to the Audit page to analyze your first lead!")

# Bar chart: leads by status
with col_chart2:
    st.markdown("### 📊 Leads by Status")
    status_counts = pd.DataFrame([
        {"Status": s.capitalize(), "Count": c}
        for s, c in by_status.items()
    ])
    if not status_counts.empty:
        fig_bar = px.bar(
            status_counts, x='Status', y='Count',
            color='Count', color_continuous_scale='Teal',
            text_auto=True
        )
        fig_bar.update_layout(
            plot_bgcolor='#161b22',
            paper_bgcolor='#161b22',
            font_color='#fafafa',
            height=350,
            coloraxis_showscale=False,
        )
        st.plotly_chart(fig_bar, use_container_width=True)
    else:
        st.info("No leads yet. Add your first lead!")

# ── Bottom Section ───────────────────────────────────────────────────────────
st.markdown("---")
col_left, col_right = st.columns([1, 1])

with col_left:
    st.markdown("### 🚨 At-Risk Clients (Score < 50)")
    at_risk_leads = [l for l in all_leads if l.get('geo_score') and l['geo_score'] < 50]
    if at_risk_leads:
        df_risk = pd.DataFrame(at_risk_leads)[['name', 'geo_score', 'industry', 'website', 'status']]
        df_risk.columns = ['Name', 'Score', 'Industry', 'Website', 'Status']
        st.dataframe(df_risk, use_container_width=True, hide_index=True)
    else:
        st.success("✅ No clients at risk! All audited leads score 50+.")

with col_right:
    st.markdown("### 📧 Outreach Summary")
    col_sent, col_interested = st.columns(2)
    col_sent.metric("📤 Emails Sent", emails_sent)
    col_interested.metric("💡 Interested", stats.get('interested', 0))

    # Mini status breakdown
    outreach_status = [
        ("New", by_status.get('new', 0)),
        ("Audited", by_status.get('audited', 0)),
        ("Processed", by_status.get('processed', 0)),
        ("Contacted", by_status.get('contacted', 0)),
        ("Won", by_status.get('won', 0)),
    ]
    st.markdown("**Pipeline Overview:**")
    for label, count in outreach_status:
        if count > 0:
            pct = int(count / max(total_leads, 1) * 100)
            st.progress(pct / 100, text=f"{label}: {count} ({pct}%)")
