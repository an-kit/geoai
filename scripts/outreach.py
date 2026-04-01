#!/usr/bin/env python3
"""
GeoAIAgent - Cold Outreach Email System
3-email drip sequence: initial intro → value prop → final CTA
Personalized based on: business name, industry, website, score, top issues
Uses ollama_client.py for LLM generation
Saves emails to database (outreach table via database.py)
"""

import os
import sys
import json
import argparse
from datetime import datetime
from typing import Dict, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import (
    get_connection, get_lead, add_outreach, update_outreach_email_sent,
    update_lead_status, log_activity, init_db
)
from ollama_client import generate, MODELS


# ─── Default Email Templates (fallback when LLM unavailable) ─────────────────

DEFAULT_TEMPLATES = {
    "email1": {
        "subject": "Quick GEO Audit for {business_name}",
        "body": """Hi {owner_name},

I ran a free GEO audit on {business_name} and found something worth sharing.

{business_name} scored {score} on how well AI search tools (like ChatGPT, Gemini, Perplexity) can find and recommend your business. Most local businesses score around 40-55 — here's where you stand:

{top_issue_line}

The good news: fixing this is usually straightforward and doesn't require a website overhaul.

Would you be open to a 10-minute call this week? I'd love to show you exactly what I found — no strings attached.

Best,
Ankit
GeoAIAgent""",
    },
    "email2": {
        "subject": "Re: Quick GEO Audit for {business_name} — following up",
        "body": """Hi {owner_name},

Following up on my note about {business_name}.

I know you're busy — I kept it short this time. Here's the one thing I'd focus on first:

{top_issue_line}

That's typically a 2-4 hour fix that can meaningfully improve how AI tools mention your business.

If now isn't a good time, no worries — just let me know and I'll stop following up.

Best,
Ankit""",
    },
    "email3": {
        "subject": "One last thing for {business_name}",
        "body": """Hi {owner_name},

Last email from me — I promise.

I found one more issue worth mentioning:

{top_issue_line}

If you're curious, here's a quick explainer of why this matters for AI search: https://geoaiagent.ai/ai-search-explained

If not, totally understood. Best of luck with {business_name}.

Cheers,
Ankit""",
    },
}


# ─── LLM-Powered Email Generation ────────────────────────────────────────────

def _extract_issues(lead: Dict) -> list:
    """Parse issues from lead record."""
    raw = lead.get('issues', '[]')
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except Exception:
            return [raw] if raw else []
    return raw if isinstance(raw, list) else []


def _score_color(score: Optional[int]) -> str:
    if score is None:
        return "unknown"
    if score >= 70:
        return "strong"
    if score >= 50:
        return "moderate"
    return "needs work"


def _build_context(lead: Dict) -> str:
    """Build a context summary for the LLM prompt."""
    score = lead.get('geo_score')
    issues = _extract_issues(lead)[:3]
    industry = lead.get('industry', 'local business')
    website = lead.get('website', 'N/A')
    name = lead.get('name', 'the business')

    ctx = f"""Business: {name}
Industry: {industry}
Website: {website}
GEO Score: {score}/100 ( {_score_color(score)} )
Top Issues Found:
"""
    for issue in issues:
        ctx += f"  - {issue}\n"

    if not issues:
        ctx += "  (No critical issues found)\n"

    return ctx


def _generate_with_llm(lead: Dict) -> Dict:
    """Generate 3-email sequence using LLM."""
    ctx = _build_context(lead)
    prompt = f"""Write a 3-email cold outreach sequence for a local business. The goal is to offer a free GEO audit consultation.

CONTEXT:
{ctx}

Write exactly 3 emails:

EMAIL 1 - Initial Intro:
- Subject line (under 60 chars)
- Body: Value-first, mention the audit score, soft CTA for a 10-min call
- Keep under 120 words. Sound like a knowledgeable local consultant, not a salesperson.

EMAIL 2 - Follow-up (send 3 days later):
- Subject line (under 60 chars)
- Body: Acknowledge no reply, offer one specific actionable tip, lower-pressure CTA
- Keep under 100 words.

EMAIL 3 - Final (Breakup email, send 7 days after email 2):
- Subject line (under 60 chars)
- Body: One last useful insight, include a link mention, sign off permanently
- Keep under 80 words.

Return ONLY valid JSON with exactly these keys:
{{"email1": "...", "email2": "...", "email3": "...", "subject1": "...", "subject2": "...", "subject3": "..."}}

Do NOT use markdown code blocks. Return raw JSON only."""

    result = generate(
        model=MODELS["writing"],
        prompt=prompt,
        system=(
            "You write effective cold emails for local businesses. "
            "You are a GEO (Generative Engine Optimization) consultant. "
            "Your tone is: knowledgeable, helpful, direct, not salesy. "
            "Return ONLY valid JSON, no markdown, no commentary."
        ),
        temperature=0.7,
    )

    # Try to parse JSON
    try:
        # Sometimes model wraps in ```json blocks
        cleaned = result.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            cleaned = "\n".join(lines[1:-1] if lines[-1].startswith("```") else lines[1:])
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        print(f"  [WARN] LLM returned non-JSON, using template fallback: {e}")
        return _generate_from_template(lead)


def _generate_from_template(lead: Dict) -> Dict:
    """Generate emails using DEFAULT_TEMPLATES when LLM fails."""
    name = lead.get('name', 'your business')
    score = lead.get('geo_score')
    issues = _extract_issues(lead)
    top_issue = issues[0] if issues else "Your GEO presence could be stronger"
    owner_name = _guess_owner_name(name)

    # Build issue line
    score_str = f"{score}/100" if score else "low"
    top_issue_line = f"Top issue: {top_issue} (score: {score_str})"

    def fill(template: str) -> str:
        return (template
                .replace("{business_name}", name)
                .replace("{owner_name}", owner_name)
                .replace("{score}", score_str)
                .replace("{top_issue}", top_issue)
                .replace("{top_issue_line}", top_issue_line))

    return {
        "email1": fill(DEFAULT_TEMPLATES["email1"]["body"]),
        "email2": fill(DEFAULT_TEMPLATES["email2"]["body"]),
        "email3": fill(DEFAULT_TEMPLATES["email3"]["body"]),
        "subject1": fill(DEFAULT_TEMPLATES["email1"]["subject"]),
        "subject2": fill(DEFAULT_TEMPLATES["email2"]["subject"]),
        "subject3": fill(DEFAULT_TEMPLATES["email3"]["subject"]),
    }


def _guess_owner_name(business_name: str) -> str:
    """Heuristic: first word is usually the owner/brand name."""
    if not business_name:
        return "there"
    # Strip common business suffixes
    stripped = business_name.split()[0] if business_name.split() else "there"
    suffixes = {"the", "a", "an", "mr", "mrs", "dr"}
    if stripped.lower() not in suffixes:
        return stripped
    parts = business_name.split()
    return parts[1] if len(parts) > 1 else "there"


# ─── Core Email Generation ──────────────────────────────────────────────────

def generate_outreach_sequence(lead: Dict, use_llm: bool = True) -> Dict:
    """
    Generate 3-email drip sequence for a lead.
    Returns: {subject, body, sequence: [email1, email2, email3], subjects}
    """
    name = lead.get('name', 'the business')

    # Try LLM first, fall back to template
    if use_llm:
        try:
            emails = _generate_with_llm(lead)
            if not emails.get("email1"):
                raise ValueError("Empty email1 from LLM")
        except Exception as e:
            print(f"  [WARN] LLM generation failed ({e}), using template fallback")
            emails = _generate_from_template(lead)
    else:
        emails = _generate_from_template(lead)

    return {
        "subject": emails.get("subject1", f"GEO Audit for {name}"),
        "body": emails.get("email1", ""),
        "sequence": {
            "email1": {
                "subject": emails.get("subject1", ""),
                "body": emails.get("email1", ""),
                "send_after_days": 0,
            },
            "email2": {
                "subject": emails.get("subject2", ""),
                "body": emails.get("email2", ""),
                "send_after_days": 3,
            },
            "email3": {
                "subject": emails.get("subject3", ""),
                "body": emails.get("email3", ""),
                "send_after_days": 10,
            },
        },
        "raw": emails,
    }


# ─── Database Persistence ───────────────────────────────────────────────────

def save_outreach_to_db(lead_id: int, emails: Dict, email: str = None) -> int:
    """Save outreach record to database. Returns outreach_id."""
    conn = get_connection()
    c = conn.cursor()

    c.execute("""
        INSERT INTO outreach (lead_id, channel, email, notes)
        VALUES (?, 'email', ?, ?)
    """, (lead_id, email, json.dumps(emails.get("sequence", {}))))

    outreach_id = c.lastrowid
    conn.commit()
    conn.close()

    log_activity("outreach_generated", f"Generated 3-email sequence for lead {lead_id}")
    return outreach_id


def mark_email_sent(outreach_id: int, email_num: int):
    """Mark email N as sent in DB."""
    conn = get_connection()
    c = conn.cursor()
    field = f"email{email_num}_sent"
    c.execute(f"UPDATE outreach SET {field} = CURRENT_TIMESTAMP WHERE id = ?", (outreach_id,))
    conn.commit()
    conn.close()


# ─── CLI Interface ─────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="GeoAIAgent Cold Outreach Email Generator")
    parser.add_argument("--lead-id", type=int, required=True, help="Lead ID from database")
    parser.add_argument("--type", default="cold", choices=["cold", "warm", "followup"],
                        help="Outreach type")
    parser.add_argument("--no-llm", action="store_true", help="Skip LLM, use template only")
    parser.add_argument("--save", action="store_true", default=True, help="Save to database")
    parser.add_argument("--show-all", action="store_true", help="Print all 3 emails")
    args = parser.parse_args()

    init_db()

    # Fetch lead
    lead = get_lead(args.lead_id)
    if not lead:
        print(f"ERROR: Lead ID {args.lead_id} not found in database.")
        sys.exit(1)

    print(f"\n📧 Generating outreach for: {lead['name']}")
    print(f"   Industry: {lead.get('industry', 'N/A')}")
    print(f"   Website:  {lead.get('website', 'N/A')}")
    print(f"   GEO Score: {lead.get('geo_score', 'N/A')}/100")

    issues = _extract_issues(lead)
    if issues:
        print(f"   Top Issues:")
        for iss in issues[:3]:
            print(f"     - {iss}")

    # Generate
    print("\n[+] Generating email sequence...")
    sequence = generate_outreach_sequence(lead, use_llm=not args.no_llm)

    # Save to DB
    if args.save:
        outreach_id = save_outreach_to_db(
            args.lead_id,
            sequence,
            email=lead.get('website', '')
        )
        sequence["_outreach_id"] = outreach_id
        print(f"   [✓] Saved to DB (outreach_id={outreach_id})")

    # Output
    print("\n" + "=" * 60)
    print(f"EMAIL 1 (Subject): {sequence['subject']}")
    print("-" * 60)
    print(sequence['body'])

    if args.show_all:
        for i in range(2, 4):
            em = sequence['sequence'].get(f'email{i}')
            if em:
                print(f"\n{'=' * 60}")
                print(f"EMAIL {i} (Subject): {em['subject']}")
                print(f"Send after: {em['send_after_days']} days")
                print("-" * 60)
                print(em['body'])

    print("\n" + "=" * 60)
    print(f"\nReturned JSON keys: subject, body, sequence (email1/2/3), raw")
    print(json.dumps(sequence, indent=2)[:500] + "..." if len(json.dumps(sequence)) > 500 else json.dumps(sequence, indent=2))

    return sequence


if __name__ == "__main__":
    main()
