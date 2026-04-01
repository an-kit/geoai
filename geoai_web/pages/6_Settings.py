#!/usr/bin/env python3
"""GeoAIAgent - Settings Page"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))

import streamlit as st
import sqlite3
import json
from database import init_db

st.set_page_config(page_title="Settings - GeoAIAgent", page_icon="🦞")
st.markdown("## ⚙️ Settings")
st.markdown("---")

# ── Database Config ───────────────────────────────────────────────────────────
st.markdown("### 🗄️ Database Configuration")
db_path = st.text_input(
    "Database Path",
    value=st.session_state.get('db_path', '/Users/4155ivy/.openclaw/workspace/geoai/db/geoai.db'),
    help="Path to the SQLite database file"
)
if st.button("📂 Validate & Connect"):
    try:
        conn = sqlite3.connect(db_path)
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM leads")
        count = c.fetchone()[0]
        conn.close()
        st.session_state['db_path'] = db_path
        st.success(f"✅ Connected! Found {count} leads in database.")
    except Exception as e:
        st.error(f"❌ Cannot connect: {e}")

# Show current DB stats
if os.path.exists(db_path):
    try:
        conn = sqlite3.connect(db_path)
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM leads")
        lead_count = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM reports")
        report_count = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM outreach")
        outreach_count = c.fetchone()[0]
        conn.close()
        col_d1, col_d2, col_d3 = st.columns(3)
        col_d1.metric("Leads", lead_count)
        col_d2.metric("Reports", report_count)
        col_d3.metric("Outreach Records", outreach_count)
    except:
        pass

st.markdown("---")

# ── Ollama Config ─────────────────────────────────────────────────────────────
st.markdown("### 🤖 Ollama Configuration")
ollama_host = st.text_input(
    "Ollama Endpoint",
    value=st.session_state.get('ollama_host', 'http://192.168.1.111:11434'),
    help="Ollama API endpoint (e.g. http://192.168.1.111:11434)"
)

if st.button("🔗 Test Connection"):
    try:
        import requests
        resp = requests.get(f"{ollama_host}/api/tags", timeout=5)
        if resp.status_code == 200:
            models = resp.json().get('models', [])
            st.success(f"✅ Connected! Available models: {len(models)}")
            for m in models[:10]:
                st.markdown(f"  - `{m.get('name', 'unknown')}`")
        else:
            st.error(f"Status: {resp.status_code}")
    except Exception as e:
        st.error(f"❌ Connection failed: {e}")

st.markdown("---")

# ── OpenAI Config ─────────────────────────────────────────────────────────────
st.markdown("### 🔑 OpenAI API Key (Optional)")
st.caption("Used as fallback for GPT-4 when Ollama is unavailable")
openai_key = st.text_input(
    "OpenAI API Key",
    value=st.session_state.get('openai_key', ''),
    type="password",
    help="sk-... — optional, for GPT-4o fallback"
)
if openai_key:
    st.session_state['openai_key'] = openai_key
    st.success("✅ API key saved in session")

st.markdown("---")

# ── Theme Config ──────────────────────────────────────────────────────────────
st.markdown("### 🎨 Theme")
theme_options = {
    "🌙 Dark (Default)": "dark",
    "☀️ Light": "light",
}
theme_labels = list(theme_options.keys())
current = st.session_state.get('theme', 'dark')
current_idx = list(theme_options.values()).index(current) if current in theme_options.values() else 0
selected_theme = st.selectbox("Theme", theme_labels, index=current_idx)

st.info("Theme changes take effect on next page refresh. Dark theme uses a custom dark color palette for a professional SaaS look.")

st.markdown("---")

# ── Reports Directory ─────────────────────────────────────────────────────────
st.markdown("### 📁 Reports Directory")
reports_dir = st.text_input(
    "Reports Output Path",
    value="/Users/4155ivy/.openclaw/workspace/geoai/reports",
    help="Where generated PDF reports are saved"
)
if st.button("📂 Open Reports Folder"):
    os.system(f"open {reports_dir}")

if os.path.exists(reports_dir):
    import glob
    pdfs = glob.glob(os.path.join(reports_dir, "*.pdf"))
    st.success(f"Found {len(pdfs)} PDF report(s) in reports directory")
else:
    st.warning(f"Directory does not exist: {reports_dir}")

st.markdown("---")

# ── Model Config ──────────────────────────────────────────────────────────────
st.markdown("### 🧠 LLM Model Selection")
st.markdown("""
| Task | Recommended Model |
|------|-------------------|
| Fast extraction | `qwen3:8b` or `minimax-m2.7:cloud` |
| Complex analysis | `minimax-m2.7:cloud` |
| Report writing | `kimi-k2.5:cloud` |

*Note: `qwen3:8b` may time out on Mac due to GPU loading. Cloud models recommended.*
""")

st.markdown("---")

# ── Danger Zone ───────────────────────────────────────────────────────────────
st.markdown("### ⚠️ Danger Zone")
col_d1, col_d2 = st.columns(2)
with col_d1:
    if st.button("🗑️ Clear All Leads", use_container_width=True):
        if db_path:
            try:
                conn = sqlite3.connect(db_path)
                c = conn.cursor()
                c.execute("DELETE FROM leads")
                conn.commit()
                conn.close()
                st.success("All leads deleted.")
            except Exception as e:
                st.error(f"Error: {e}")
with col_d2:
    if st.button("📧 Clear All Outreach", use_container_width=True):
        if db_path:
            try:
                conn = sqlite3.connect(db_path)
                c = conn.cursor()
                c.execute("DELETE FROM outreach")
                conn.commit()
                conn.close()
                st.success("All outreach records deleted.")
            except Exception as e:
                st.error(f"Error: {e}")

st.markdown("---")
st.caption(f"GeoAIAgent v1.0 — Settings saved per session")
