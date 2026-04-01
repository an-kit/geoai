#!/usr/bin/env python3
"""GeoAIAgent - Leads Page"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))

import streamlit as st
import pandas as pd
import json
from database import (
    init_db, get_leads_by_status, get_lead, add_lead,
    update_lead_status, get_stats
)

st.set_page_config(page_title="Leads - GeoAIAgent", page_icon="🦞")
st.markdown("## 📋 Lead Management")

init_db()

# ── Sidebar: Add New Lead ────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### ➕ Add Lead")
    with st.form("add_lead_form", clear_on_submit=True):
        name = st.text_input("Business Name *", placeholder="Riverside Thai Restaurant")
        website = st.text_input("Website", placeholder="https://example.com")
        address = st.text_input("Address", placeholder="123 Main St, Columbus, OH")
        phone = st.text_input("Phone", placeholder="(614) 555-0100")
        industry = st.selectbox(
            "Industry",
            ["Restaurant", "Medical", "Legal", "Home Services", "Auto", "Retail", "Other"]
        )
        source = st.selectbox("Source", ["manual", "google_maps", "yelp", "bing", "batch"])
        submitted = st.form_submit_button("Add Lead →", use_container_width=True)
        if submitted and name:
            try:
                lead_id = add_lead(
                    name=name,
                    website=website or None,
                    address=address or None,
                    phone=phone or None,
                    industry=industry,
                    source=source
                )
                st.success(f"✅ Lead added! ID: {lead_id}")
            except Exception as e:
                st.error(f"Error: {e}")

    st.markdown("---")
    st.markdown("### 🔢 Quick Stats")
    stats = get_stats()
    st.metric("Total Leads", stats.get('total_leads', 0))
    st.metric("Avg Score", f"{stats.get('avg_geo_score', 'N/A')}/100")

# ── Filters ───────────────────────────────────────────────────────────────────
col_f1, col_f2, col_f3 = st.columns(3)
with col_f1:
    status_filter = st.selectbox(
        "Filter by Status",
        ["all", "new", "audited", "processed", "contacted", "won"]
    )
with col_f2:
    score_min, score_max = st.slider(
        "Score Range",
        0, 100, (0, 100)
    )
with col_f3:
    search = st.text_input("🔍 Search name or website", placeholder="Search...")

# ── Load Leads ───────────────────────────────────────────────────────────────
if status_filter == "all":
    all_leads = []
    for s in ['new', 'audited', 'processed', 'contacted', 'won']:
        try:
            all_leads.extend(get_leads_by_status(s, 9999))
        except:
            pass
else:
    all_leads = get_leads_by_status(status_filter, 9999)

# Apply score filter
if score_min > 0 or score_max < 100:
    all_leads = [
        l for l in all_leads
        if l.get('geo_score') is not None and score_min <= l['geo_score'] <= score_max
    ]

# Apply search filter
if search:
    q = search.lower()
    all_leads = [
        l for l in all_leads
        if q in l.get('name', '').lower() or q in l.get('website', '').lower()
    ]

st.markdown(f"**Showing {len(all_leads)} lead(s)**")
st.markdown("---")

# ── Leads Table ───────────────────────────────────────────────────────────────
if all_leads:
    df = pd.DataFrame(all_leads)
    
    # Build display columns
    display_cols = ['id', 'name', 'geo_score', 'industry', 'status', 'website', 'address']
    available = [c for c in display_cols if c in df.columns]
    df_disp = df[available].copy()
    df_disp.columns = ['ID', 'Name', 'Score', 'Industry', 'Status', 'Website', 'Address']
    
    # Color code score
    def score_color(s):
        if s is None: return "⚪ N/A"
        if s >= 70: return f"🟢 {s}"
        if s >= 50: return f"🟡 {s}"
        return f"🔴 {s}"
    
    # Status emoji
    def status_emoji(s):
        return {
            'new': '🆕 new',
            'audited': '🔍 audited',
            'processed': '⚙️ processed',
            'contacted': '📧 contacted',
            'won': '🏆 won',
            'lost': '❌ lost',
        }.get(s, s)
    
    df_disp['Score'] = df_disp['Score'].apply(score_color)
    df_disp['Status'] = df_disp['Status'].apply(status_emoji)
    df_disp['Website'] = df_disp['Website'].apply(lambda w: f"[🔗]({w})" if w else "—")
    
    st.dataframe(
        df_disp,
        use_container_width=True,
        hide_index=True,
        column_config={
            "ID": st.column_config.NumberColumn("ID", width=60),
            "Name": st.column_config.TextColumn("Business Name", width=200),
            "Score": st.column_config.TextColumn("Score", width=80),
            "Industry": st.column_config.TextColumn("Industry", width=120),
            "Status": st.column_config.TextColumn("Status", width=120),
            "Website": st.column_config.LinkColumn("Website", width=100),
            "Address": st.column_config.TextColumn("Address", width=200),
        }
    )
else:
    st.info("No leads found. Add your first lead using the sidebar form.")

st.markdown("---")

# ── Lead Detail Drawer ───────────────────────────────────────────────────────
st.markdown("### 📝 Lead Details")

# Use selectbox to pick a lead for detail view
lead_options = [(l['id'], l['name']) for l in all_leads]
if lead_options:
    selected = st.selectbox("Select a lead to view details:", 
                            options=[l[0] for l in lead_options],
                            format_func=lambda x: next(l[1] for l in lead_options if l[0] == x))
    
    lead = get_lead(selected)
    if lead:
        col_d1, col_d2 = st.columns([1, 1])
        
        with col_d1:
            st.markdown(f"**{lead['name']}**")
            st.markdown(f"🏢 Industry: {lead.get('industry', 'N/A')}")
            st.markdown(f"📍 Address: {lead.get('address', 'N/A')}")
            st.markdown(f"📞 Phone: {lead.get('phone', 'N/A')}")
            st.markdown(f"🔗 Website: {lead.get('website', 'N/A')}")
            st.markdown(f"⭐ Rating: {lead.get('rating', 'N/A')}")
            st.markdown(f"📦 Source: {lead.get('source', 'N/A')}")
        
        with col_d2:
            score = lead.get('geo_score')
            if score is not None:
                st.markdown(f"## 🎯 GEO Score: {score}/100")
                if score >= 70:
                    st.success(f"**{score}/100 - Excellent**")
                elif score >= 50:
                    st.warning(f"**{score}/100 - Needs Work**")
                else:
                    st.error(f"**{score}/100 - At Risk!**")
            else:
                st.info("Not yet audited")
            
            st.markdown(f"**Status:** `{lead.get('status', 'new')}`")
            
            # Sub-scores if available
            if lead.get('geo_score') is not None:
                st.markdown("#### Sub-Scores")
                sub_cols = st.columns(2)
                subs = [
                    ("Content Quality", lead.get('content_quality')),
                    ("Schema Markup", lead.get('schema_markup')),
                    ("NAP Consistency", lead.get('nap_consistency')),
                    ("Media Quality", lead.get('media_quality')),
                    ("AI Citation Score", lead.get('ai_citation_likelihood')),
                ]
                for i, (label, val) in enumerate(subs):
                    with (sub_cols[i % 2]):
                        if val is not None:
                            val_str = "✅ Yes" if isinstance(val, bool) else f"{val}/100"
                            st.markdown(f"- **{label}:** {val_str}")
        
        # Issues and Quick Wins
        col_i1, col_i2 = st.columns(2)
        with col_i1:
            st.markdown("#### ⚠️ Issues")
            try:
                issues = json.loads(lead.get('issues', '[]'))
                if issues:
                    for issue in issues:
                        st.markdown(f"- {issue}")
                else:
                    st.info("No issues recorded")
            except:
                st.info("No issues recorded")
        
        with col_i2:
            st.markdown("#### ✅ Quick Wins")
            try:
                wins = json.loads(lead.get('quick_wins', '[]'))
                if wins:
                    for win in wins:
                        st.markdown(f"- {win}")
                else:
                    st.info("No quick wins recorded")
            except:
                st.info("No quick wins recorded")
        
        # Notes
        st.markdown("#### 📝 Notes")
        st.text_area("Notes", value=lead.get('notes', ''), height=80, label_visibility="collapsed", disabled=True)
        
        # Actions
        st.markdown("#### ⚡ Actions")
        col_a1, col_a2, col_a3, col_a4, col_a5 = st.columns(5)
        new_status = None
        with col_a1:
            if st.button("🆕 New", use_container_width=True):
                new_status = "new"
        with col_a2:
            if st.button("🔍 Audit", use_container_width=True):
                new_status = "audited"
        with col_a3:
            if st.button("📧 Contact", use_container_width=True):
                new_status = "contacted"
        with col_a4:
            if st.button("🏆 Won", use_container_width=True):
                new_status = "won"
        with col_a5:
            if st.button("❌ Lost", use_container_width=True):
                new_status = "lost"
        
        if new_status:
            update_lead_status(lead['id'], new_status)
            st.success(f"Status updated to {new_status}")
            st.rerun()
else:
    st.info("Add some leads to see details here.")
