#!/usr/bin/env python3
"""
GeoAIAgent - Streamlit Web App
Multi-page SaaS dashboard for GEO audit management.
"""

import sys
import os

# Add scripts dir to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import streamlit as st
from datetime import datetime

# ── Page Config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="GeoAIAgent",
    page_icon="🦞",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Dark Theme CSS ───────────────────────────────────────────────────────────
st.markdown("""
<style>
    .stApp { background-color: #0e1117; color: #fafafa; }
    .stSidebar > div:first-child { background-color: #161b22; }
    h1, h2, h3, h4 { color: #f0f6fc; }
    .stMetric { background-color: #161b22 !important; border-radius: 8px; padding: 12px; }
    .stMetric label { color: #8b949e !important; }
    .stMetric [data-testid="stMetricValue"] { color: #58a6ff !important; font-size: 2rem !important; }
    .stDataFrame { background-color: #161b22; }
    .stDataFrame thead th { background-color: #21262d; color: #f0f6fc; }
    .stDataFrame tbody tr:hover { background-color: #30363d; }
    .stButton > button { background-color: #238636; color: white; border: none; border-radius: 6px; }
    .stButton > button:hover { background-color: #2ea043; }
    .stTextInput > div > div > input, .stTextArea > div > div > textarea, .stSelectbox > div > div > div { background-color: #21262d; color: #f0f6fc; border-color: #30363d; }
    .info-box { background-color: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 16px; margin-bottom: 12px; }
    .risk-box { background-color: #2d1f1f; border: 1px solid #f85149; border-radius: 8px; padding: 12px; }
    .success-box { background-color: #1a2e1a; border: 1px solid #238636; border-radius: 8px; padding: 12px; }
    .stTabs [data-baseweb="tab-list"] { background-color: #161b22; gap: 8px; }
    .stTabs [data-baseweb="tab"] { background-color: #21262d; color: #8b949e; border-radius: 4px 4px 0 0; }
    .stTabs [aria-selected="true"] { background-color: #238636 !important; color: white !important; }
    div[data-testid="stHorizontalBlock"] > div { background-color: #161b22; border-radius: 8px; padding: 16px; }
    .streamlit-expanderHeader { background-color: #161b22; color: #f0f6fc; border-radius: 6px; }
</style>
""", unsafe_allow_html=True)

# ── Sidebar Navigation ───────────────────────────────────────────────────────
st.sidebar.markdown("## 🦞 GeoAIAgent")
st.sidebar.markdown("---")
st.sidebar.markdown("### Navigation")

PAGES = {
    "🏠 Dashboard": "1_Dashboard",
    "📋 Leads": "2_Leads",
    "🔍 Audit": "3_Audit",
    "📄 Reports": "4_Reports",
    "📧 Outreach": "5_Outreach",
    "⚙️ Settings": "6_Settings",
}

# ── Session State Defaults ────────────────────────────────────────────────────
if "db_path" not in st.session_state:
    st.session_state.db_path = "/Users/4155ivy/.openclaw/workspace/geoai/db/geoai.db"
if "ollama_host" not in st.session_state:
    st.session_state.ollama_host = "http://192.168.1.111:11434"
if "openai_key" not in st.session_state:
    st.session_state.openai_key = ""
if "theme" not in st.session_state:
    st.session_state.theme = "dark"

st.sidebar.markdown("---")
st.sidebar.caption(f"© {datetime.now().year} GeoAIAgent")
