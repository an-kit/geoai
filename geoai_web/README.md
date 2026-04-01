# GeoAIAgent Web App

A professional Streamlit SaaS dashboard for auditing local businesses for AI chatbot citation optimization.

## Quick Start

```bash
cd /Users/4155ivy/.openclaw/workspace/geoai/geoai_web

# Install dependencies
pip3 install streamlit plotly pandas fpdf2 requests

# Run the app
python3 -m streamlit run app.py
```

Or with multi-page navigation:
```bash
streamlit run app.py
```

The app will open at `http://localhost:8501`

## Pages

| Page | File | Description |
|------|------|-------------|
| 🏠 Dashboard | `pages/1_Dashboard.py` | KPI cards, score trends, status breakdown |
| 📋 Leads | `pages/2_Leads.py` | Lead table, add/remove, filters, detail drawer |
| 🔍 Audit | `pages/3_Audit.py` | URL audit, radar chart, issues, PDF generation |
| 📄 Reports | `pages/4_Reports.py` | View/download generated PDF reports |
| 📧 Outreach | `pages/5_Outreach.py` | Generate emails, track sequence, funnel stats |
| ⚙️ Settings | `pages/6_Settings.py` | DB config, Ollama endpoint, OpenAI key, theme |

## Requirements

- Python 3.9+
- `streamlit`, `plotly`, `pandas`, `fpdf2`, `requests`
- Ollama server running at `192.168.1.111:11434` (for AI features)
- Database: `/Users/4155ivy/.openclaw/workspace/geoai/db/geoai.db`

## Database Schema

See `../scripts/database.py` for full schema:
- **leads** — name, address, phone, website, geo_score, status, issues, quick_wins
- **outreach** — lead_id, channel, email sequences, interested flag
- **reports** — lead_id, file_path, created_at
- **activity_log** — action, details

## Architecture

```
geoai_web/
├── app.py               # Main entry, sidebar nav, dark theme CSS
├── pages/
│   ├── 1_Dashboard.py   # KPI + Plotly charts
│   ├── 2_Leads.py       # CRUD + detail drawer
│   ├── 3_Audit.py       # URL audit + radar chart + PDF
│   ├── 4_Reports.py     # PDF list + download
│   ├── 5_Outreach.py    # Email gen + funnel tracking
│   └── 6_Settings.py    # Config + danger zone
└── requirements.txt
```

## Notes

- Dark theme is applied via custom CSS in `app.py`
- All pages use `sys.path.insert(0, '../scripts')` to import from the main scripts directory
- PDF reports are saved to `../reports/` and tracked in the `reports` table
- LLM calls route through `ollama_client.py` → Ubuntu Ollama server
