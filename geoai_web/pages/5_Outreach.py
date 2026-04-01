#!/usr/bin/env python3
"""GeoAIAgent - Outreach Page"""

import sys, os
sys.path_insert__path = os.path.join(os.path.dirname(__file__), "..", "..", "scripts") if False else None

import sys as _sys
import os as _os
_sys.path.insert(0, _os.path.join(_os.path.dirname(__file__), "..", "..", "scripts"))

import streamlit as st
import sqlite3
import json
from database import init_db, add_outreach, update_outreach_email_sent
from ollama_client import write_outreach_email, generate, MODELS

st.set_page_config(page_title="Outreach - GeoAIAgent", page_icon="🦞")
st.markdown("## 📧 Outreach")

DB_PATH = "/Users/4155ivy/.openclaw/workspace/geoai/db/geoai.db"
init_db()

# ── Load leads for selector ──────────────────────────────────────────────────
def get_all_leads():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM leads ORDER BY name")
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_outreach_records(lead_id=None):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    if lead_id:
        c.execute("SELECT * FROM outreach WHERE lead_id = ? ORDER BY created_at DESC", (lead_id,))
    else:
        c.execute("SELECT * FROM outreach ORDER BY created_at DESC")
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_lead_name(lead_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT name FROM leads WHERE id = ?", (lead_id,))
    row = c.fetchone()
    conn.close()
    return row['name'] if row else 'Unknown'

# ── Tabs ─────────────────────────────────────────────────────────────────────
tab_write, tab_queue, tab_tracking = st.tabs(["✍️ Write Email", "📤 Outreach Queue", "📊 Tracking"])

# ── Tab 1: Write Email ───────────────────────────────────────────────────────
with tab_write:
    leads = get_all_leads()
    
    if leads:
        lead_options = {l['id']: f"{l['name']} ({l.get('industry', 'N/A')})" for l in leads}
        
        selected_id = st.selectbox(
            "Select a lead:",
            options=list(lead_options.keys()),
            format_func=lambda x: lead_options[x]
        )
        
        lead = next((l for l in leads if l['id'] == selected_id), None)
        
        if lead:
            col_l1, col_l2 = st.columns([1, 1])
            with col_l1:
                st.markdown(f"**🏢 {lead['name']}**")
                st.markdown(f"Industry: {lead.get('industry', 'N/A')}")
                st.markdown(f"Address: {lead.get('address', 'N/A')}")
            with col_l2:
                score = lead.get('geo_score')
                if score:
                    st.metric("GEO Score", f"{score}/100")
                st.markdown(f"Status: `{lead.get('status', 'new')}`")
            
            st.markdown("---")
            
            # Tone selector
            col_t1, col_t2 = st.columns([1, 3])
            with col_t1:
                model_choice = st.selectbox("LLM Model", list(MODELS.keys()), index=list(MODELS.keys()).index('writing') if 'writing' in MODELS else 0)
            with col_t2:
                pass  # extra space
            
            if st.button("✍️ Generate Outreach Emails", use_container_width=True):
                with st.spinner("Writing personalized emails..."):
                    try:
                        model = MODELS.get(model_choice, MODELS['writing'])
                        emails = write_outreach_email(lead, model=model)
                        st.session_state['generated_emails'] = emails
                        st.session_state['email_lead'] = lead
                    except Exception as e:
                        st.error(f"Failed to generate emails: {e}")
            
            # Show generated emails
            emails = st.session_state.get('generated_emails')
            if emails and st.session_state.get('email_lead', {}).get('id') == selected_id:
                st.markdown("---")
                st.markdown("### 📧 Generated Email Sequence")
                
                email_tabs = st.tabs(["📧 Email 1 - Initial", "📧 Email 2 - Follow-up", "📧 Email 3 - Breakup"])
                
                with email_tabs[0]:
                    subject = emails.get('subject1', 'Quick question about your business')
                    st.markdown(f"**Subject:** {subject}")
                    st.markdown("---")
                    st.markdown(emails.get('email1', 'No email generated'))
                    col_a, col_b = st.columns(2)
                    with col_a:
                        if st.button("✅ Mark Email 1 Sent", key="e1_sent"):
                            out_id = add_outreach(selected_id, 'email', lead.get('website', ''))
                            update_outreach_email_sent(out_id, 1)
                            st.success("Email 1 marked as sent!")
                    with col_b:
                        st.button("📋 Copy to Clipboard", key="e1_copy", on_click=lambda: None)
                
                with email_tabs[1]:
                    subject2 = emails.get('subject2', 'Following up')
                    st.markdown(f"**Subject:** {subject2}")
                    st.markdown("---")
                    st.markdown(emails.get('email2', 'No email generated'))
                    col_a, col_b = st.columns(2)
                    with col_a:
                        if st.button("✅ Mark Email 2 Sent", key="e2_sent"):
                            st.info("Track via Outreach Queue tab")
                    with col_b:
                        st.button("📋 Copy Email 2", key="e2_copy")
                
                with email_tabs[2]:
                    subject3 = emails.get('subject3', 'One last thing')
                    st.markdown(f"**Subject:** {subject3}")
                    st.markdown("---")
                    st.markdown(emails.get('email3', 'No email generated'))
                    if st.button("✅ Mark Email 3 Sent", key="e3_sent"):
                        st.info("Track via Outreach Queue tab")
    else:
        st.info("No leads found. Add leads in the **Leads** page first.")

# ── Tab 2: Outreach Queue ────────────────────────────────────────────────────
with tab_queue:
    st.markdown("### 📤 Outreach Queue")
    
    outreach = get_outreach_records()
    
    if outreach:
        df_out = pd.DataFrame(outreach)
        # Enrich with lead names
        df_out['lead_name'] = df_out['lead_id'].apply(get_lead_name)
        
        display_cols = ['id', 'lead_name', 'channel', 'email', 
                        'email1_sent', 'email2_sent', 'email3_sent', 'interested']
        available = [c for c in display_cols if c in df_out.columns]
        df_disp = df_out[available].copy()
        df_disp.columns = ['ID', 'Lead', 'Channel', 'Email', 'Sent #1', 'Sent #2', 'Sent #3', 'Interested']
        
        def sent_indicator(v):
            if v: return "✅"
            return "❌"
        
        for col in ['Sent #1', 'Sent #2', 'Sent #3']:
            if col in df_disp.columns:
                df_disp[col] = df_disp[col].apply(sent_indicator)
        
        if 'Interested' in df_disp.columns:
            df_disp['Interested'] = df_disp['Interested'].apply(lambda x: "✅" if x else "❌")
        
        st.dataframe(df_disp, use_container_width=True, hide_index=True)
    else:
        st.info("No outreach records yet. Generate emails to create outreach records.")

# ── Tab 3: Tracking ──────────────────────────────────────────────────────────
with tab_tracking:
    st.markdown("### 📊 Outreach Tracking")
    
    outreach = get_outreach_records()
    if outreach:
        total = len(outreach)
        sent1 = sum(1 for o in outreach if o.get('email1_sent'))
        sent2 = sum(1 for o in outreach if o.get('email2_sent'))
        sent3 = sum(1 for o in outreach if o.get('email3_sent'))
        interested = sum(1 for o in outreach if o.get('interested'))
        
        col_t1, col_t2, col_t3, col_t4, col_t5 = st.columns(5)
        col_t1.metric("Total Records", total)
        col_t2.metric("Email 1 Sent", sent1)
        col_t3.metric("Email 2 Sent", sent2)
        col_t4.metric("Email 3 Sent", sent3)
        col_t5.metric("💡 Interested", interested)
        
        st.markdown("---")
        st.markdown("### 📈 Funnel")
        if total > 0:
            import plotly.graph_objects as go
            funnel_labels = ['Email 1 Sent', 'Email 2 Sent', 'Email 3 Sent', 'Interested']
            funnel_values = [sent1, sent2, sent3, interested]
            
            fig_funnel = go.Figure(go.Funnel(
                y=funnel_labels,
                x=funnel_values,
                textinfo="value+percent initial",
                marker=dict(color=['#58a6ff', '#1da01d', '#f0a500', '#238636']),
            ))
            fig_funnel.update_layout(
                paper_bgcolor='#161b22',
                plot_bgcolor='#161b22',
                font=dict(color='#fafafa'),
                height=350,
            )
            st.plotly_chart(fig_funnel, use_container_width=True)
        
        # Manual status update
        st.markdown("### ✏️ Update Outreach Status")
        outreach_ids = [(o['id'], f"ID {o['id']} - {get_lead_name(o['lead_id'])}") for o in outreach]
        sel_out_id = st.selectbox("Select outreach record:", 
                                   options=[x[0] for x in outreach_ids],
                                   format_func=lambda x: next(y[1] for y in outreach_ids if y[0] == x))
        
        sel_out = next((o for o in outreach if o['id'] == sel_out_id), None)
        if sel_out:
            col_u1, col_u2 = st.columns(2)
            with col_u1:
                interested_toggle = st.toggle("Interested?", value=bool(sel_out.get('interested')))
            with col_u2:
                meeting = st.text_input("Meeting booked (datetime)", value=sel_out.get('meeting_booked', ''))
            
            if st.button("💾 Save Updates"):
                conn = sqlite3.connect(DB_PATH)
                c = conn.cursor()
                c.execute("UPDATE outreach SET interested = ?, meeting_booked = ? WHERE id = ?",
                          (1 if interested_toggle else 0, meeting, sel_out_id))
                conn.commit()
                conn.close()
                st.success("Outreach record updated!")
                st.rerun()
    else:
        st.info("No outreach tracking data yet.")
