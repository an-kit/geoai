#!/usr/bin/env python3
"""
GeoAIAgent - Master Pipeline Orchestrator
Commands: scrape, enrich, score, report, outreach, full

Full pipeline:
  python3 scripts/pipeline.py full --url <url> --industry <industry> --client-name <name>

Generates: enriched lead → audit → premium PDF → outreach email
Returns: paths to all generated artifacts
"""

import os
import sys
import json
import argparse
import time
from datetime import datetime
from typing import Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import (
    init_db, add_lead, get_lead, update_lead_audit, update_lead_status,
    add_outreach, get_connection, log_activity
)
from ollama_client import generate, MODELS, analyze_website, write_outreach_email
from enrich import enrich_lead as _enrich_lead
from outreach import generate_outreach_sequence, save_outreach_to_db
from premium_pdf import make_premium_pdf


REPORTS_DIR = "/Users/4155ivy/.openclaw/workspace/geoai/reports"


# ─── Artifact Manager ────────────────────────────────────────────────────────

class ArtifactManager:
    """Collects and returns all artifacts generated during a pipeline run."""

    def __init__(self, run_id: str = None):
        self.run_id = run_id or datetime.now().strftime("%Y%m%d_%H%M%S")
        self.artifacts: Dict[str, str] = {}
        self.lead_data: Dict = {}
        self.errors: List[str] = []

    def set(self, key: str, path: str):
        self.artifacts[key] = path

    def set_lead(self, data: Dict):
        self.lead_data = data

    def add_error(self, msg: str):
        self.errors.append(msg)

    def summary(self) -> Dict:
        return {
            "run_id": self.run_id,
            "run_at": datetime.now().isoformat(),
            "artifacts": self.artifacts,
            "lead": self.lead_data,
            "errors": self.errors,
        }

    def print_summary(self):
        print("\n" + "=" * 60)
        print("Pipeline Summary")
        print("=" * 60)
        print(f"Run ID: {self.run_id}")
        if self.lead_data:
            print(f"Lead:   {self.lead_data.get('name', 'N/A')}")
            print(f"Industry: {self.lead_data.get('industry', 'N/A')}")
            print(f"Website:  {self.lead_data.get('website', 'N/A')}")
        print("\nArtifacts:")
        for name, path in self.artifacts.items():
            print(f"  {name}: {path}")
        if self.errors:
            print(f"\nErrors ({len(self.errors)}):")
            for e in self.errors:
                print(f"  - {e}")
        print("=" * 60)


# ─── Individual Pipeline Steps ───────────────────────────────────────────────

def step_scrape(url: str, category: str = "local_business") -> Dict:
    """Step: scrape a URL for business information."""
    from lead_sources import scrape_google_places

    # Extract business name from URL or use as-is
    business_name = url.replace("https://", "").replace("http://", "").replace("www.", "").split("/")[0]
    location = category  # Use category as location hint

    leads = scrape_google_places(business_name, location, max_results=5)
    return {
        "scraped": leads,
        "count": len(leads),
        "message": f"Scraped {len(leads)} leads from {url}",
    }


def step_enrich(lead: Dict) -> Dict:
    """Step: enrich a raw lead."""
    try:
        enriched = _enrich_lead(lead)
        # Save enrichment to DB
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT id FROM leads WHERE name = ? AND (address = ? OR website = ?)",
                  (lead.get("name"), lead.get("address"), lead.get("website")))
        row = c.fetchone()
        if row:
            # Update existing
            lead_id = row["id"]
        else:
            # Insert new
            c.execute("""
                INSERT INTO leads (name, address, phone, website, industry, source, status)
                VALUES (?, ?, ?, ?, ?, ?, 'enriched')
            """, (lead.get("name"), lead.get("address"), lead.get("phone"),
                  lead.get("website"), lead.get("industry", ""), "pipeline"))
            lead_id = c.lastrowid
        conn.commit()
        conn.close()

        enriched["id"] = lead_id
        return enriched
    except Exception as e:
        return {"error": str(e), "lead": lead}


def step_score(lead: Dict, artifacts: ArtifactManager) -> Dict:
    """Step: run GEO audit on a lead's website."""
    website = lead.get("website")
    if not website:
        artifacts.add_error("No website to audit")
        return {**lead, "score": None, "issues": ["No website found"]}

    try:
        print(f"  [*] Analyzing {website}...")
        analysis = analyze_website(
            content=f"Name: {lead.get('name', '')}\n"
                    f"Address: {lead.get('address', '')}\n"
                    f"Website: {website}",
            url=website,
            model="reasoning",
        )

        # Update DB
        lead_id = lead.get("id") or _find_lead_id(lead)
        if lead_id:
            update_lead_audit(lead_id, analysis)
            update_lead_status(lead_id, "audited")

        scored = {**lead, **analysis}
        artifacts.set_lead(scored)
        return scored

    except Exception as e:
        artifacts.add_error(f"Audit failed: {e}")
        return {**lead, "score": None, "issues": [f"Audit error: {e}"]}


def step_report(lead: Dict, analysis: Dict, artifacts: ArtifactManager,
                branding: Dict = None) -> str:
    """Step: generate premium PDF report."""
    os.makedirs(REPORTS_DIR, exist_ok=True)
    try:
        pdf_path = make_premium_pdf(
            lead=lead,
            analysis=analysis,
            branding=branding,
        )
        artifacts.set("premium_pdf", pdf_path)

        # Save to DB reports table
        lead_id = lead.get("id") or _find_lead_id(lead)
        if lead_id:
            conn = get_connection()
            c = conn.cursor()
            c.execute("INSERT INTO reports (lead_id, file_path) VALUES (?, ?)",
                      (lead_id, pdf_path))
            conn.commit()
            conn.close()

        print(f"  [+] PDF: {pdf_path}")
        return pdf_path
    except Exception as e:
        artifacts.add_error(f"PDF generation failed: {e}")
        return ""


def step_outreach(lead: Dict, analysis: Dict, artifacts: ArtifactManager) -> Dict:
    """Step: generate outreach emails."""
    lead_id = lead.get("id") or _find_lead_id(lead)
    if not lead_id:
        artifacts.add_error("Could not find lead ID for outreach")
        return {}

    try:
        lead_with_analysis = {**lead, **analysis}
        emails = generate_outreach_sequence(lead_with_analysis, use_llm=True)
        outreach_id = save_outreach_to_db(lead_id, emails, email=lead.get("website"))
        artifacts.set("outreach_id", str(outreach_id))
        return emails
    except Exception as e:
        artifacts.add_error(f"Outreach generation failed: {e}")
        return {}


def _find_lead_id(lead: Dict) -> Optional[int]:
    """Find lead ID by name/website."""
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "SELECT id FROM leads WHERE name = ? OR website = ? LIMIT 1",
        (lead.get("name"), lead.get("website"))
    )
    row = c.fetchone()
    conn.close()
    return row["id"] if row else None


# ─── Pipeline Commands ───────────────────────────────────────────────────────

def cmd_scrape(args, artifacts: ArtifactManager):
    """scrape — find leads from web sources."""
    from lead_sources import scrape_all_sources

    print(f"\n[*] Scraping: {args.category} in {args.location}")
    leads = scrape_all_sources(args.category, args.location, max_per_source=args.max or 10)
    print(f"[+] Found {len(leads)} leads")

    out_path = os.path.join(REPORTS_DIR, f"scrape_{artifacts.run_id}.json")
    with open(out_path, "w") as f:
        json.dump(leads, f, indent=2)
    artifacts.set("scrape_results", out_path)
    return leads


def cmd_enrich(args, artifacts: ArtifactManager):
    """enrich — add social, tech, domain data to leads."""
    import json as _json
    if args.leads_file:
        with open(args.leads_file) as f:
            leads = _json.load(f)
    else:
        print("[ERROR] --leads-file required for enrich command")
        return []

    print(f"[*] Enriching {len(leads)} leads...")
    enriched = []
    for i, lead in enumerate(leads):
        progress(i + 1, len(leads), "Enriching")
        enriched.append(step_enrich(lead))
        time.sleep(0.3)

    out_path = os.path.join(REPORTS_DIR, f"enriched_{artifacts.run_id}.json")
    with open(out_path, "w") as f:
        _json.dump(enriched, f, indent=2)
    artifacts.set("enriched_leads", out_path)
    print()
    return enriched


def cmd_score(args, artifacts: ArtifactManager):
    """score — audit leads and assign GEO scores."""
    import json as _json

    if args.leads_file:
        with open(args.leads_file) as f:
            leads = _json.load(f)
    else:
        print("[ERROR] --leads-file required for score command")
        return []

    print(f"[*] Scoring {len(leads)} leads...")
    scored = []
    for i, lead in enumerate(leads):
        progress(i + 1, len(leads), "Scoring")
        scored.append(step_score(lead, artifacts))
        time.sleep(0.5)

    out_path = os.path.join(REPORTS_DIR, f"scored_{artifacts.run_id}.json")
    with open(out_path, "w") as f:
        _json.dump(scored, f, indent=2)
    artifacts.set("scored_leads", out_path)
    print()
    return scored


def cmd_report(args, artifacts: ArtifactManager):
    """report — generate premium PDF report."""
    init_db()

    lead_id = args.lead_id
    if lead_id:
        lead = get_lead(lead_id)
        if not lead:
            print(f"[ERROR] Lead ID {lead_id} not found")
            return
    elif args.lead_json:
        lead = json.loads(args.lead_json)
        lead_id = lead.get("id")
    else:
        print("[ERROR] --lead-id or --lead-json required for report command")
        return

    # Get analysis data
    analysis = {
        "score": lead.get("geo_score", 50),
        "content_quality": lead.get("content_quality", 50),
        "schema_markup": bool(lead.get("schema_markup")),
        "nap_consistency": lead.get("nap_consistency", 50),
        "media_quality": lead.get("media_quality", 50),
        "ai_citation": lead.get("ai_citation_likelihood", 50),
        "issues": json.loads(lead.get("issues", "[]")) if isinstance(lead.get("issues"), str) else lead.get("issues", []),
        "quick_wins": json.loads(lead.get("quick_wins", "[]")) if isinstance(lead.get("quick_wins"), str) else lead.get("quick_wins", []),
    }

    branding = None
    if args.agency_name:
        branding = {"agency_name": args.agency_name}

    print(f"[*] Generating PDF for: {lead.get('name')}")
    pdf_path = step_report(lead, analysis, artifacts, branding=branding)
    if pdf_path:
        print(f"[+] Report: {pdf_path}")
    return pdf_path


def cmd_outreach(args, artifacts: ArtifactManager):
    """outreach — generate cold email sequence for a lead."""
    init_db()

    if args.lead_id:
        lead = get_lead(args.lead_id)
        if not lead:
            print(f"[ERROR] Lead ID {args.lead_id} not found")
            return {}
    elif args.lead_json:
        lead = json.loads(args.lead_json)
    else:
        print("[ERROR] --lead-id or --lead-json required for outreach command")
        return {}

    # Build analysis from DB fields
    analysis = {
        "score": lead.get("geo_score"),
        "content_quality": lead.get("content_quality"),
        "schema_markup": bool(lead.get("schema_markup")),
        "nap_consistency": lead.get("nap_consistency"),
        "media_quality": lead.get("media_quality"),
        "ai_citation_likelihood": lead.get("ai_citation_likelihood"),
        "issues": (json.loads(lead["issues"]) if isinstance(lead.get("issues"), str) else lead.get("issues", [])),
        "quick_wins": (json.loads(lead["quick_wins"]) if isinstance(lead.get("quick_wins"), str) else lead.get("quick_wins", [])),
    }

    lead_with_analysis = {**lead, **analysis}
    artifacts.set_lead(lead_with_analysis)

    print(f"[*] Generating outreach for: {lead.get('name')} (score: {lead.get('geo_score')}/100)")
    emails = step_outreach(lead_with_analysis, analysis, artifacts)

    out_path = os.path.join(REPORTS_DIR, f"outreach_{lead.get('id', 'unknown')}_{artifacts.run_id}.json")
    with open(out_path, "w") as f:
        json.dump({"lead": lead_with_analysis, "emails": emails, "artifacts": artifacts.summary()}, f, indent=2)
    artifacts.set("outreach_email", out_path)

    print(f"[+] Email sequence: {emails.get('subject', 'N/A')}")
    return emails


def cmd_full(args, artifacts: ArtifactManager):
    """
    full — end-to-end pipeline for a single business:
      1. Enrich the business
      2. Audit the website (score)
      3. Generate premium PDF
      4. Generate outreach emails

    Required: --url (website) --industry --client-name
    """
    init_db()

    # ── Build lead from args ──────────────────────────────────────────────────
    lead = {
        "name": args.client_name,
        "website": args.url,
        "industry": args.industry,
        "source": "pipeline_full",
        "status": "new",
    }
    print(f"\n{'=' * 60}")
    print(f"Full Pipeline: {args.client_name}")
    print(f"  URL:      {args.url}")
    print(f"  Industry: {args.industry}")
    print(f"{'=' * 60}\n")

    # ── Step 1: Enrich ────────────────────────────────────────────────────────
    print("[STEP 1/4] Enriching...")
    enriched = step_enrich(lead)
    if "error" in enriched:
        artifacts.add_error(f"Enrichment: {enriched['error']}")
    print(f"  [+] Enrichment complete (ID: {enriched.get('id', 'N/A')})")

    # ── Step 2: Score ────────────────────────────────────────────────────────
    print("\n[STEP 2/4] Auditing website...")
    scored = step_score(enriched, artifacts)
    score = scored.get("geo_score", scored.get("score"))
    issues = scored.get("issues", [])
    print(f"  [+] GEO Score: {score}/100" if score else "  [!] Score unavailable")

    # ── Step 3: Premium PDF ───────────────────────────────────────────────────
    print("\n[STEP 3/4] Generating premium PDF...")
    branding = {"agency_name": args.agency_name} if args.agency_name else None
    pdf_path = step_report(scored, scored, artifacts, branding=branding)
    if not pdf_path:
        print("  [!] PDF generation skipped (no errors logged)")

    # ── Step 4: Outreach ──────────────────────────────────────────────────────
    print("\n[STEP 4/4] Generating outreach emails...")
    emails = step_outreach(scored, scored, artifacts)
    if not emails:
        print("  [!] Outreach generation had issues")
    else:
        print(f"  [+] Email subject: {emails.get('subject', 'N/A')}")

    # ── Persist the lead with final status ────────────────────────────────────
    if scored.get("id"):
        update_lead_status(scored["id"], "outreach_ready")
        log_activity("full_pipeline_complete",
                     f"Full pipeline for {args.client_name} (score: {score}, pdf: {pdf_path})")

    artifacts.set_lead(scored)
    return artifacts.summary()


# ─── Utilities ────────────────────────────────────────────────────────────────

def progress(current: int, total: int, label: str = "", width: int = 36):
    filled = int(width * current / total) if total > 0 else 0
    bar = "█" * filled + "░" * (width - filled)
    pct = int(100 * current / total) if total > 0 else 0
    sys.stdout.write(f"\r  [{bar}] {pct:3d}%  {label} ({current}/{total})")
    sys.stdout.flush()
    if current >= total:
        sys.stdout.write("\n")


# ─── CLI Interface ────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="GeoAIAgent Master Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Commands:
  scrape    Scrape leads from Google Places / Yelp / YellowPages
  enrich    Enrich leads with tech stack, social, domain data
  score     Audit website and assign GEO scores
  report    Generate premium PDF report
  outreach  Generate cold email sequence
  full      End-to-end: enrich → audit → PDF → outreach (single business)

Examples:
  python3 scripts/pipeline.py full --url https://example.com \\
      --industry restaurants --client-name "Joe's Pizza"

  python3 scripts/pipeline.py scrape --category restaurants --location "Columbus, OH"

  python3 scripts/pipeline.py report --lead-id 5 --agency-name "MyAgency"
"""
    )

    parser.add_argument("command", choices=["scrape", "enrich", "score", "report", "outreach", "full"],
                        help="Pipeline command")
    parser.add_argument("--url", help="Business website URL (required for full)")
    parser.add_argument("--industry", default="local_business", help="Business industry")
    parser.add_argument("--client-name", "--name", dest="client_name", help="Business name")
    parser.add_argument("--location", default="Columbus, OH", help="Location for scraping")
    parser.add_argument("--category", default="restaurants", help="Category for scraping")
    parser.add_argument("--count", type=int, default=20, help="Max leads per source")
    parser.add_argument("--max", type=int, default=10, help="Alias for --count")
    parser.add_argument("--leads-file", help="JSON file with leads")
    parser.add_argument("--lead-id", type=int, help="Lead ID in database")
    parser.add_argument("--lead-json", help="Inline JSON lead data")
    parser.add_argument("--agency-name", help="Agency name for PDF branding")
    parser.add_argument("--output-dir", help="Output directory for artifacts")
    parser.add_argument("--no-llm", action="store_true", help="Skip LLM, use templates")
    parser.add_argument("--save-outreach", action="store_true", default=True,
                        help="Save outreach to database")

    args = parser.parse_args()

    os.makedirs(REPORTS_DIR, exist_ok=True)
    artifacts = ArtifactManager()

    # Command dispatch
    if args.command == "scrape":
        cmd_scrape(args, artifacts)

    elif args.command == "enrich":
        cmd_enrich(args, artifacts)

    elif args.command == "score":
        cmd_score(args, artifacts)

    elif args.command == "report":
        cmd_report(args, artifacts)

    elif args.command == "outreach":
        cmd_outreach(args, artifacts)

    elif args.command == "full":
        if not args.url or not args.client_name:
            print("[ERROR] full command requires --url and --client-name")
            sys.exit(1)
        result = cmd_full(args, artifacts)
        artifacts.print_summary()
        print("\n" + json.dumps(result, indent=2))
        return

    artifacts.print_summary()
    print("\n" + json.dumps(artifacts.summary(), indent=2))


if __name__ == "__main__":
    main()
