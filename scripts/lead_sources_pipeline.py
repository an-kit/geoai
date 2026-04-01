#!/usr/bin/env python3
"""
GeoAIAgent - Full Lead Gen Pipeline
Orchestrator: scrape → enrich → score → outreach_ready
End-to-end: python3 scripts/lead_sources_pipeline.py --category "restaurants" --location "Columbus, OH" --count 20

Steps:
  1. Scrape leads (calls lead_sources.py)
  2. Enrich (calls enrich.py)
  3. Save to database (via database.py)
  4. Score (calls scoring_engine.py if available, else simple heuristic)
  5. Output CSV + JSON + SQLite export

Progress bar for each step.
Resume capability: skip already-enriched leads.
"""

import os
import sys
import json
import time
import argparse
import sqlite3
from datetime import datetime
from typing import List, Dict, Optional

# ─── Sibling Imports ─────────────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import init_db, add_lead, get_connection, update_lead_status, update_lead_audit
from lead_sources import scrape_all_sources
from enrich import enrich_batch


# ─── Progress Bar (no deps) ─────────────────────────────────────────────────

def progress_bar(current: int, total: int, label: str = "", width: int = 40) -> str:
    filled = int(width * current / total) if total > 0 else 0
    bar = "█" * filled + "░" * (width - filled)
    pct = int(100 * current / total) if total > 0 else 0
    line = f"\r  [{bar}] {pct:3d}%  {label} ({current}/{total})"
    sys.stdout.write(line)
    sys.stdout.flush()
    if current >= total:
        sys.stdout.write("\n")
    return line


# ─── Simple Scoring (fallback when scoring_engine unavailable) ───────────────

def score_lead_simple(lead: Dict) -> Dict:
    """
    Score a lead when scoring_engine.py is not available.
    Uses enrichment data and heuristics to compute GEO factors.
    """
    score = 50
    issues = []
    quick_wins = []

    website = lead.get('website', '')
    enrichment = lead.get('enrichment', {})
    name = lead.get('name', '').lower()
    industry = lead.get('industry', '').lower()

    # Website live check
    ws = enrichment.get('website_status', {})
    if not ws.get('live'):
        issues.append("Website is down or unreachable")
        score -= 15
    else:
        score += 5
        if ws.get('latency_ms', 9999) > 2000:
            issues.append(f"Slow website load time ({ws.get('latency_ms')}ms)")
            score -= 8
        elif ws.get('latency_ms', 9999) < 1000:
            score += 5

    # Tech stack checks
    tech = enrichment.get('tech_stack', [])
    if not tech:
        quick_wins.append("No detectable CMS or tech stack — manual review recommended")
        score -= 5
    else:
        score += 3
        if 'WordPress' in tech:
            score += 5  # WordPress is generally well-structured
        if 'Shopify' in tech or 'WooCommerce' in tech:
            score += 3  # E-commerce platforms often have good structure
        if 'Google Analytics' in tech or 'gtag' in tech:
            score += 3  # Indicates some SEO awareness

    # Social media
    socials = enrichment.get('socials', {})
    social_count = sum(1 for v in socials.values() if v)
    if social_count == 0:
        issues.append("No social media presence detected")
        score -= 8
    elif social_count >= 3:
        score += 5
    else:
        score += 2

    # Schema markup (heuristic: if website is live and has content, assume partial)
    if ws.get('live'):
        # Can't detect schema without scraping; make a reasonable guess
        score += 2  # Assume partial credit
        quick_wins.append("Add JSON-LD LocalBusiness schema markup to homepage")

    # NAP signals
    if not lead.get('phone'):
        issues.append("No phone number in lead record")
        score -= 5
    if not lead.get('address'):
        issues.append("No address in lead record")
        score -= 5

    # Industry-specific adjustments
    restaurant_signals = ['restaurant', 'cafe', 'pizza', 'sushi', 'grill', 'bakery', 'diner']
    if any(s in name for s in restaurant_signals):
        quick_wins.append("Add restaurant-specific structured data (Restaurant schema with menu, priceRange)")

    health_signals = ['dental', 'clinic', 'medical', 'doctor', 'health']
    if any(s in industry or s in name for s in health_signals):
        quick_wins.append("Add Physician/DentalProfessional schema with acceptedPayment and medicalSpecialty")

    home_signals = ['plumber', 'electrician', 'hvac', 'contractor', 'roofer', 'cleaning']
    if any(s in industry or s in name for s in home_signals):
        quick_wins.append("Add Service schema with areaServed and hasOfferCatalog")

    # Clamp score
    score = max(0, min(100, score))

    # Factor scores
    content_quality = min(100, score + 10)
    schema_markup = 40 if ws.get('live') else 0
    nap_consistency = 80 if (lead.get('phone') and lead.get('address')) else 50
    media_quality = 55 if social_count >= 3 else 35
    ai_citation_likelihood = max(0, min(100, score - 10))

    return {
        "score": score,
        "content_quality": content_quality,
        "schema_markup": schema_markup,
        "nap_consistency": nap_consistency,
        "media_quality": media_quality,
        "ai_citation_likelihood": ai_citation_likelihood,
        "issues": issues,
        "quick_wins": quick_wins,
    }


# ─── Try Import Scoring Engine ───────────────────────────────────────────────

_scoring_engine = None
try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from scoring_engine import score_lead as _scoring_score_lead
    _scoring_engine = _scoring_score_lead
    print("[+] scoring_engine.py found — will use advanced scoring")
except (ImportError, SyntaxError, Exception) as e:
    if "scoring_engine" in str(e) or isinstance(e, SyntaxError):
        print(f"[!] scoring_engine.py has an error ({e}) — using simple heuristic scoring")
    else:
        print(f"[i] scoring_engine.py not found — using simple heuristic scoring")


def score_lead(lead: Dict) -> Dict:
    """Score a lead using scoring_engine if available, else heuristic."""
    if _scoring_engine:
        try:
            return _scoring_engine(lead)
        except Exception as e:
            print(f"  [WARN] scoring_engine failed ({e}), falling back to simple")
    return score_lead_simple(lead)


# ─── Export Helpers ─────────────────────────────────────────────────────────

def export_to_csv(leads: List[Dict], path: str):
    """Export leads to CSV."""
    if not leads:
        return
    import csv
    keys = [
        "id", "name", "address", "phone", "website", "rating",
        "industry", "source", "geo_score", "content_quality",
        "schema_markup", "nap_consistency", "media_quality",
        "ai_citation_likelihood", "status", "enrichment_website_live"
    ]
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        writer.writeheader()
        for lead in leads:
            row = {k: lead.get(k, "") for k in keys}
            # Flatten enrichment
            if "enrichment" in lead:
                ws = lead["enrichment"].get("website_status", {})
                row["enrichment_website_live"] = ws.get("live", False)
            writer.writerow(row)
    print(f"  [+] CSV: {path}")


def export_to_json(leads: List[Dict], path: str):
    """Export leads to JSON."""
    with open(path, "w") as f:
        json.dump(leads, f, indent=2)
    print(f"  [+] JSON: {path}")


def export_to_sqlite(leads: List[Dict], db_path: str):
    """Export leads to a standalone SQLite file."""
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER, name TEXT, address TEXT, phone TEXT,
            website TEXT, rating REAL, industry TEXT, source TEXT,
            geo_score INTEGER, content_quality INTEGER, schema_markup INTEGER,
            nap_consistency INTEGER, media_quality INTEGER,
            ai_citation_likelihood INTEGER, status TEXT,
            issues TEXT, quick_wins TEXT, enrichment TEXT,
            created_at TEXT
        )
    """)
    for lead in leads:
        c.execute("""
            INSERT INTO leads VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            lead.get("id"), lead.get("name"), lead.get("address"),
            lead.get("phone"), lead.get("website"), lead.get("rating"),
            lead.get("industry"), lead.get("source"), lead.get("geo_score"),
            lead.get("content_quality"), lead.get("schema_markup"),
            lead.get("nap_consistency"), lead.get("media_quality"),
            lead.get("ai_citation_likelihood"), lead.get("status"),
            json.dumps(lead.get("issues", [])),
            json.dumps(lead.get("quick_wins", [])),
            json.dumps(lead.get("enrichment", {})),
            lead.get("created_at", datetime.now().isoformat()),
        ))
    conn.commit()
    conn.close()
    print(f"  [+] SQLite: {db_path}")


# ─── Resume Logic ────────────────────────────────────────────────────────────

def get_enriched_website_keys() -> set:
    """Return set of (name, address) tuples already enriched in DB."""
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT name, address FROM leads WHERE status != 'new' OR enrichment IS NOT NULL")
    rows = c.fetchall()
    conn.close()
    return {(r["name"].lower(), (r["address"] or "").lower()) for r in rows if r["name"]}


# ─── Main Pipeline ───────────────────────────────────────────────────────────

def run_pipeline(
    category: str,
    location: str,
    count: int = 20,
    output_dir: str = None,
    resume: bool = True,
) -> Dict:
    """
    Run the full lead gen pipeline: scrape → enrich → save → score → export.
    """
    start_time = time.time()
    ts = datetime.now().strftime("%Y%m%d_%H%M")

    if output_dir is None:
        output_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            f"pipeline_output_{category.replace(' ', '_')}_{ts}"
        )
    os.makedirs(output_dir, exist_ok=True)

    print("\n" + "=" * 60)
    print(f"GeoAIAgent Lead Pipeline")
    print(f"  Category:  {category}")
    print(f"  Location:   {location}")
    print(f"  Count:     {count}")
    print(f"  Output:    {output_dir}")
    print(f"  Resume:    {resume}")
    print("=" * 60 + "\n")

    # Init DB
    init_db()

    # Track which leads are already in DB for resume
    existing_keys = set()
    if resume:
        existing_keys = get_enriched_website_keys()
        print(f"[i] Resume: found {len(existing_keys)} existing leads to skip\n")

    # ── Step 1: Scrape ────────────────────────────────────────────────────────
    print("[STEP 1/5] Scraping lead sources...")
    try:
        raw_leads = scrape_all_sources(category, location, max_per_source=count)
    except Exception as e:
        print(f"  [ERROR] Scraping failed: {e}")
        raw_leads = []

    # Deduplicate
    seen = set()
    unique_leads = []
    for lead in raw_leads:
        key = (lead.get("name", "").lower(), lead.get("address", "").lower())
        if key not in seen and lead.get("name"):
            seen.add(key)
            unique_leads.append(lead)
    unique_leads = unique_leads[:count]

    print(f"  [+] Scraped {len(unique_leads)} unique leads (from {len(raw_leads)} total)")

    # Filter already-enriched
    if resume:
        to_process = [
            l for l in unique_leads
            if (l.get("name", "").lower(), l.get("address", "").lower()) not in existing_keys
        ]
        skipped = len(unique_leads) - len(to_process)
        print(f"  [i] Skipping {skipped} already-processed leads (resume mode)")
    else:
        to_process = unique_leads

    if not to_process:
        print("  [!] No new leads to process. All leads already exist in DB.")
        return {"output_dir": output_dir, "leads_processed": 0}

    # ── Step 2: Enrich ────────────────────────────────────────────────────────
    print(f"\n[STEP 2/5] Enriching {len(to_process)} leads...")
    enriched = []
    for i, lead in enumerate(to_process):
        progress_bar(i + 1, len(to_process), "Enriching")
        try:
            result = enrich_lead_wrapper(lead, category)
            enriched.append(result)
        except Exception as e:
            print(f"\n  [WARN] Failed to enrich {lead.get('name')}: {e}")
            enriched.append({**lead, "enrichment": {"error": str(e)}})
        time.sleep(0.3)  # Rate limit
    print()

    # ── Step 3: Save to DB ────────────────────────────────────────────────────
    print(f"\n[STEP 3/5] Saving {len(enriched)} leads to database...")
    saved_ids = []
    for i, lead in enumerate(enriched):
        progress_bar(i + 1, len(enriched), "Saving to DB")
        try:
            lead_id = save_lead_to_db(lead, category)
            lead["id"] = lead_id
            saved_ids.append(lead_id)
        except Exception as e:
            print(f"\n  [WARN] DB save failed for {lead.get('name')}: {e}")
    print()

    # ── Step 4: Score ──────────────────────────────────────────────────────────
    print(f"\n[STEP 4/5] Scoring {len(enriched)} leads...")
    scored = []
    for i, lead in enumerate(enriched):
        progress_bar(i + 1, len(enriched), "Scoring")
        try:
            score_result = score_lead(lead)
            lead_with_score = {**lead, **score_result}

            # Update DB with scores
            if lead.get("id"):
                update_lead_audit(lead["id"], score_result)
                update_lead_status(lead["id"], "outreach_ready")

            scored.append(lead_with_score)
        except Exception as e:
            print(f"\n  [WARN] Scoring failed for {lead.get('name')}: {e}")
            scored.append({**lead, "score": None})
    print()

    # ── Step 5: Export ────────────────────────────────────────────────────────
    print(f"\n[STEP 5/5] Exporting results...")

    # Per-lead outputs
    all_leads_path = os.path.join(output_dir, f"leads_{ts}.json")
    all_leads_csv = os.path.join(output_dir, f"leads_{ts}.csv")
    all_leads_db = os.path.join(output_dir, f"leads_{ts}.db")

    export_to_json(scored, all_leads_path)
    export_to_csv(scored, all_leads_csv)
    export_to_sqlite(scored, all_leads_db)

    # Summary JSON
    summary = {
        "pipeline_run_at": datetime.now().isoformat(),
        "category": category,
        "location": location,
        "requested_count": count,
        "scraped": len(unique_leads),
        "processed": len(to_process),
        "skipped": len(unique_leads) - len(to_process),
        "enriched": len(enriched),
        "scored": len(scored),
        "output_dir": output_dir,
        "artifacts": {
            "json": all_leads_path,
            "csv": all_leads_csv,
            "sqlite": all_leads_db,
        },
        "top_leads": [
            {
                "name": l.get("name"),
                "geo_score": l.get("score"),
                "issues": l.get("issues", [])[:3],
            }
            for l in sorted(scored, key=lambda x: x.get("score", 99))[:5]
        ],
    }

    summary_path = os.path.join(output_dir, "pipeline_summary.json")
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"  [+] Summary: {summary_path}")

    elapsed = time.time() - start_time
    print(f"\n{'=' * 60}")
    print(f"Pipeline complete in {elapsed:.1f}s")
    print(f"  Scraped:   {len(unique_leads)}")
    print(f"  Processed: {len(to_process)}")
    print(f"  Skipped:   {len(unique_leads) - len(to_process)} (resume)")
    print(f"  Enriched:  {len(enriched)}")
    print(f"  Scored:    {len(scored)}")
    print(f"  Output:    {output_dir}")
    print(f"{'=' * 60}\n")

    return summary


def enrich_lead_wrapper(lead: Dict, category: str) -> Dict:
    """Wrapper that calls enrich.py's enrich_lead and also sets industry."""
    from enrich import enrich_lead as _enrich_lead
    enriched = _enrich_lead(lead)
    if not enriched.get("industry"):
        enriched["industry"] = category
    return enriched


def save_lead_to_db(lead: Dict, category: str) -> int:
    """Save lead to DB, returns lead_id."""
    conn = get_connection()
    c = conn.cursor()

    c.execute("""
        INSERT INTO leads (name, address, phone, website, rating, industry, source, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        lead.get("name"),
        lead.get("address"),
        lead.get("phone"),
        lead.get("website"),
        lead.get("rating"),
        category,
        lead.get("source", "pipeline"),
        "enriched",
    ))

    lead_id = c.lastrowid
    conn.commit()
    conn.close()
    return lead_id


# ─── CLI Interface ───────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="GeoAIAgent Full Lead Gen Pipeline"
    )
    parser.add_argument("--category", default="restaurants",
                        help="Business category (e.g. restaurants, salons, dentists)")
    parser.add_argument("--location", default="Columbus, OH",
                        help="Location (e.g. Columbus, OH)")
    parser.add_argument("--count", type=int, default=20,
                        help="Target number of leads per source")
    parser.add_argument("--output-dir", help="Custom output directory")
    parser.add_argument("--no-resume", action="store_true",
                        help="Disable resume — reprocess all leads")
    parser.add_argument("--export-json", help="Additional JSON export path")
    parser.add_argument("--export-csv", help="Additional CSV export path")

    args = parser.parse_args()

    result = run_pipeline(
        category=args.category,
        location=args.location,
        count=args.count,
        output_dir=args.output_dir,
        resume=not args.no_resume,
    )

    # Extra exports
    if args.export_json and result.get("leads_processed", 0) > 0:
        print(f"\n[+] Extra JSON export not implemented in this run mode")

    return result


if __name__ == "__main__":
    main()
