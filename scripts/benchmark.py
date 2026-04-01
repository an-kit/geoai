#!/usr/bin/env python3
"""
GeoAIAgent - Industry Benchmark Store
Stores and retrieves industry benchmarks from the database.
Benchmarks cover the 6 core GEO scoring factors.
"""

import os
import sys
import json
import sqlite3
import argparse
from typing import Dict, List, Optional

DB_PATH = "/Users/4155ivy/.openclaw/workspace/geoai/db/geoai.db"


# ─── Pre-seeded Industry Benchmarks ─────────────────────────────────────────

PRE_SEEDED_BENCHMARKS: Dict[str, Dict[str, Dict[str, float]]] = {
    "restaurants": {
        "content_quality":    {"avg": 58, "top_25": 72, "top_10": 85},
        "schema_markup":      {"avg": 45, "top_25": 65, "top_10": 80},
        "nap_consistency":    {"avg": 70, "top_25": 82, "top_10": 92},
        "media_quality":      {"avg": 62, "top_25": 75, "top_10": 88},
        "ai_citation_likelihood": {"avg": 48, "top_25": 65, "top_10": 80},
        "geo_score":          {"avg": 55, "top_25": 68, "top_10": 82},
    },
    "salons": {
        "content_quality":    {"avg": 55, "top_25": 70, "top_10": 82},
        "schema_markup":      {"avg": 40, "top_25": 60, "top_10": 78},
        "nap_consistency":    {"avg": 68, "top_25": 80, "top_10": 90},
        "media_quality":      {"avg": 72, "top_25": 85, "top_10": 93},
        "ai_citation_likelihood": {"avg": 45, "top_25": 62, "top_10": 78},
        "geo_score":          {"avg": 52, "top_25": 66, "top_10": 80},
    },
    "dentists": {
        "content_quality":    {"avg": 65, "top_25": 78, "top_10": 88},
        "schema_markup":      {"avg": 55, "top_25": 72, "top_10": 85},
        "nap_consistency":    {"avg": 80, "top_25": 90, "top_10": 96},
        "media_quality":      {"avg": 58, "top_25": 72, "top_10": 85},
        "ai_citation_likelihood": {"avg": 55, "top_25": 70, "top_10": 83},
        "geo_score":          {"avg": 62, "top_25": 75, "top_10": 87},
    },
    "plumbers": {
        "content_quality":    {"avg": 48, "top_25": 62, "top_10": 78},
        "schema_markup":      {"avg": 35, "top_25": 55, "top_10": 72},
        "nap_consistency":    {"avg": 65, "top_25": 78, "top_10": 88},
        "media_quality":      {"avg": 42, "top_25": 58, "top_10": 74},
        "ai_citation_likelihood": {"avg": 40, "top_25": 58, "top_10": 75},
        "geo_score":          {"avg": 45, "top_25": 60, "top_10": 76},
    },
    "real_estate": {
        "content_quality":    {"avg": 70, "top_25": 82, "top_10": 92},
        "schema_markup":      {"avg": 62, "top_25": 78, "top_10": 88},
        "nap_consistency":    {"avg": 75, "top_25": 86, "top_10": 94},
        "media_quality":      {"avg": 80, "top_25": 90, "top_10": 96},
        "ai_citation_likelihood": {"avg": 65, "top_25": 78, "top_10": 88},
        "geo_score":          {"avg": 68, "top_25": 80, "top_10": 90},
    },
    "lawyers": {
        "content_quality":    {"avg": 68, "top_25": 80, "top_10": 90},
        "schema_markup":      {"avg": 58, "top_25": 74, "top_10": 86},
        "nap_consistency":    {"avg": 78, "top_25": 88, "top_10": 95},
        "media_quality":      {"avg": 55, "top_25": 70, "top_10": 84},
        "ai_citation_likelihood": {"avg": 60, "top_25": 75, "top_10": 86},
        "geo_score":          {"avg": 64, "top_25": 77, "top_10": 88},
    },
    "gyms": {
        "content_quality":    {"avg": 58, "top_25": 72, "top_10": 85},
        "schema_markup":      {"avg": 42, "top_25": 62, "top_10": 78},
        "nap_consistency":    {"avg": 72, "top_25": 84, "top_10": 92},
        "media_quality":      {"avg": 75, "top_25": 87, "top_10": 95},
        "ai_citation_likelihood": {"avg": 52, "top_25": 68, "top_10": 82},
        "geo_score":          {"avg": 58, "top_25": 72, "top_10": 85},
    },
    "auto_repair": {
        "content_quality":    {"avg": 50, "top_25": 65, "top_10": 80},
        "schema_markup":      {"avg": 38, "top_25": 58, "top_10": 75},
        "nap_consistency":    {"avg": 68, "top_25": 80, "top_10": 90},
        "media_quality":      {"avg": 48, "top_25": 64, "top_10": 80},
        "ai_citation_likelihood": {"avg": 42, "top_25": 60, "top_10": 76},
        "geo_score":          {"avg": 48, "top_25": 63, "top_10": 78},
    },
}

VALID_FACTORS = [
    "content_quality", "schema_markup", "nap_consistency",
    "media_quality", "ai_citation_likelihood", "geo_score"
]


# ─── Database Layer ───────────────────────────────────────────────────────────

def _get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_table():
    """Create benchmarks table if it doesn't exist."""
    conn = _get_conn()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS industry_benchmarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            industry TEXT NOT NULL,
            factor TEXT NOT NULL,
            avg_score REAL NOT NULL,
            top_25_pct REAL NOT NULL,
            top_10_pct REAL NOT NULL,
            UNIQUE(industry, factor)
        )
    """)
    conn.commit()
    conn.close()


def seed_benchmarks():
    """Insert pre-seeded benchmarks into DB. Does not overwrite existing."""
    _ensure_table()
    conn = _get_conn()
    c = conn.cursor()

    total = 0
    for industry, factors in PRE_SEEDED_BENCHMARKS.items():
        for factor, values in factors.items():
            c.execute("""
                INSERT OR IGNORE INTO industry_benchmarks
                    (industry, factor, avg_score, top_25_pct, top_10_pct)
                VALUES (?, ?, ?, ?, ?)
            """, (industry, factor, values["avg"], values["top_25"], values["top_10"]))
            total += 1

    conn.commit()
    conn.close()
    print(f"[+] Seeded {total} benchmark rows for {len(PRE_SEEDED_BENCHMARKS)} industries.")


def upsert_benchmark(industry: str, factor: str,
                     avg: float, top_25: float, top_10: float):
    """Insert or update a single benchmark."""
    _ensure_table()
    if factor not in VALID_FACTORS:
        raise ValueError(f"Unknown factor: {factor}. Valid: {VALID_FACTORS}")

    conn = _get_conn()
    c = conn.cursor()
    c.execute("""
        INSERT INTO industry_benchmarks (industry, factor, avg_score, top_25_pct, top_10_pct)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(industry, factor) DO UPDATE SET
            avg_score = excluded.avg_score,
            top_25_pct = excluded.top_25_pct,
            top_10_pct = excluded.top_10_pct
    """, (industry.lower().strip(), factor, avg, top_25, top_10))
    conn.commit()
    conn.close()
    return {"industry": industry, "factor": factor, "avg": avg, "top_25": top_25, "top_10": top_10}


def get_benchmark(industry: str, factor: str = None) -> Dict:
    """
    Get benchmark(s) for an industry.
    If factor is None, returns all factors for that industry.
    Returns: {industry_avg, top_25th_pct, top_10th_pct} for each factor.
    """
    _ensure_table()
    conn = _get_conn()
    c = conn.cursor()

    if factor:
        c.execute("""
            SELECT * FROM industry_benchmarks
            WHERE industry = ? AND factor = ?
        """, (industry.lower().strip(), factor))
    else:
        c.execute("""
            SELECT * FROM industry_benchmarks
            WHERE industry = ?
            ORDER BY factor
        """, (industry.lower().strip(),))

    rows = c.fetchall()
    conn.close()

    if not rows:
        return {}

    if factor:
        row = rows[0]
        return {
            "industry": row["industry"],
            "factor": row["factor"],
            "industry_avg": row["avg_score"],
            "top_25th_pct": row["top_25_pct"],
            "top_10th_pct": row["top_10_pct"],
        }

    # All factors
    result = {}
    for row in rows:
        result[row["factor"]] = {
            "industry_avg": row["avg_score"],
            "top_25th_pct": row["top_25_pct"],
            "top_10th_pct": row["top_10_pct"],
        }
    return result


def get_all_industries() -> List[str]:
    """Return list of all industries in benchmarks table."""
    _ensure_table()
    conn = _get_conn()
    c = conn.cursor()
    c.execute("SELECT DISTINCT industry FROM industry_benchmarks ORDER BY industry")
    rows = c.fetchall()
    conn.close()
    return [r["industry"] for r in rows]


def compare_lead_to_benchmark(lead: Dict, industry: str = None) -> Dict:
    """
    Compare a lead's scores against industry benchmarks.
    Returns per-factor percentile info.
    """
    ind = (industry or lead.get("industry") or "restaurants").lower().strip()
    benchmark = get_benchmark(ind)

    if not benchmark:
        return {"error": f"No benchmarks for industry: {ind}", "available": get_all_industries()}

    score_fields = {
        "content_quality": lead.get("content_quality"),
        "schema_markup": lead.get("schema_markup"),
        "nap_consistency": lead.get("nap_consistency"),
        "media_quality": lead.get("media_quality"),
        "ai_citation_likelihood": lead.get("ai_citation_likelihood"),
        "geo_score": lead.get("geo_score"),
    }

    comparison = {}
    for factor, score in score_fields.items():
        if score is None:
            continue
        bm = benchmark.get(factor, {})
        avg = bm.get("industry_avg", 50)
        top25 = bm.get("top_25th_pct", 70)
        top10 = bm.get("top_10th_pct", 85)

        if score >= top10:
            percentile_label = "Top 10%"
            pct_estimate = min(99, int((score / 100) * 100))
        elif score >= top25:
            percentile_label = "Top 25%"
            pct_estimate = min(94, int(25 + ((score - top25) / (top10 - top25)) * 15))
        elif score >= avg:
            percentile_label = "Above Average"
            pct_estimate = int(50 + ((score - avg) / (top25 - avg)) * 25)
        else:
            percentile_label = "Below Average"
            pct_estimate = max(1, int((score / avg) * 50))

        comparison[factor] = {
            "lead_score": score,
            "industry_avg": avg,
            "top_25th_pct": top25,
            "top_10th_pct": top10,
            "percentile_label": percentile_label,
            "pct_estimate": pct_estimate,
            "gap_from_avg": score - avg,
            "gap_from_top25": score - top25,
        }

    return comparison


# ─── CLI Interface ───────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="GeoAIAgent Industry Benchmarks CLI"
    )
    sub = parser.add_subparsers(dest="command", help="Commands")

    # get
    get_p = sub.add_parser("get", help="Get benchmark(s) for an industry")
    get_p.add_argument("--industry", required=True, help="Industry name")
    get_p.add_argument("--factor", choices=VALID_FACTORS, help="Specific factor (default: all)")

    # upsert
    upsert_p = sub.add_parser("upsert", help="Add or update a benchmark")
    upsert_p.add_argument("--industry", required=True)
    upsert_p.add_argument("--factor", required=True, choices=VALID_FACTORS)
    upsert_p.add_argument("--avg", type=float, required=True, help="Industry average (0-100)")
    upsert_p.add_argument("--top-25", type=float, required=True, help="Top 25th percentile")
    upsert_p.add_argument("--top-10", type=float, required=True, help="Top 10th percentile")

    # seed
    sub.add_parser("seed", help="Load pre-seeded benchmarks into database")

    # list
    sub.add_parser("list", help="List all benchmarked industries")

    # compare
    compare_p = sub.add_parser("compare", help="Compare lead scores vs benchmark")
    compare_p.add_argument("--industry", required=True)
    compare_p.add_argument("--lead-scores", help="JSON dict of factor:score, e.g. '{\"content_quality\":55}'")

    args = parser.parse_args()

    if args.command == "seed":
        seed_benchmarks()
        return

    if args.command == "list":
        _ensure_table()
        industries = get_all_industries()
        if not industries:
            print("No benchmarks in DB. Run: python3 benchmark.py seed")
        else:
            print(f"Industries with benchmarks ({len(industries)}):")
            for ind in industries:
                print(f"  - {ind}")
        return

    if args.command == "get":
        result = get_benchmark(args.industry, args.factor)
        if not result:
            print(f"No benchmarks found for '{args.industry}'"
                  f"{' (factor: ' + args.factor + ')' if args.factor else ''}")
            print(f"Available: {get_all_industries()}")
        else:
            print(json.dumps(result, indent=2))
        return

    if args.command == "upsert":
        result = upsert_benchmark(
            args.industry, args.factor, args.avg, args.top_25, args.top_10
        )
        print(f"[✓] Saved benchmark: {result}")
        return

    if args.command == "compare":
        lead_scores = {}
        if args.lead_scores:
            try:
                lead_scores = json.loads(args.lead_scores)
            except json.JSONDecodeError:
                print("ERROR: --lead-scores must be valid JSON dict")
                sys.exit(1)

        mock_lead = {"industry": args.industry}
        mock_lead.update(lead_scores)

        comparison = compare_lead_to_benchmark(mock_lead, args.industry)
        print(json.dumps(comparison, indent=2))
        return

    parser.print_help()


if __name__ == "__main__":
    main()
