#!/usr/bin/env python3
"""
GeoAIAgent - Main Orchestrator
Finds leads → Audits websites → Generates reports → Sends outreach
"""

import os
import sys
import json
from datetime import datetime

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ollama_client import MODELS, generate, analyze_website, write_outreach_email
from database import (
    init_db, add_lead, update_lead_audit, get_leads_by_status,
    get_lead, update_lead_status, add_outreach, get_stats, get_top_leads,
    log_activity
)

REPORTS_DIR = "/Users/4155ivy/.openclaw/workspace/geoai/reports"


class GeoAIAgent:
    """Main agent that orchestrates the GEO pipeline"""
    
    def __init__(self):
        init_db()
        os.makedirs(REPORTS_DIR, exist_ok=True)
        
    def process_leads(self, limit: int = 10):
        """
        Main pipeline: Find leads → Audit → Generate reports
        """
        print("=" * 50)
        print("GeoAIAgent - Processing Pipeline")
        print("=" * 50)
        
        # Get new leads that haven't been audited
        leads = get_leads_by_status("new", limit)
        
        if not leads:
            print("No new leads to process.")
            return
        
        print(f"Found {len(leads)} new leads\n")
        
        for lead in leads:
            print(f"\nProcessing: {lead['name']}")
            print(f"  Website: {lead.get('website', 'N/A')}")
            
            # Step 1: Audit website
            if lead.get('website'):
                print("  [1/3] Auditing website...")
                analysis = analyze_website(
                    content=f"Name: {lead['name']}\nAddress: {lead.get('address', '')}\nWebsite: {lead['website']}",
                    url=lead['website'],
                    model="reasoning"  # Use minimax-m2.7:cloud
                )
                print(f"  [1/3] GEO Score: {analysis.get('score', 'N/A')}/100")
                
                # Save audit
                update_lead_audit(lead['id'], analysis)
            else:
                print("  [1/3] No website - skipping audit")
                analysis = {"score": None, "issues": ["No website found"]}
            
            # Step 2: Generate report (using writing model)
            print("  [2/3] Generating report...")
            from ollama_client import generate_report
            report_content = generate_report(lead, analysis, model="writing")
            print(f"  [2/3] Report generated ({len(report_content)} chars)")
            
            # Step 3: Generate outreach emails
            print("  [3/3] Writing outreach emails...")
            emails = write_outreach_email(lead, model="writing")
            print(f"  [3/3] Emails written")
            
            # Mark as processed
            update_lead_status(lead['id'], "processed")
            
            print(f"  ✓ Complete")
        
        print("\n" + "=" * 50)
        print("Pipeline complete!")
        print("=" * 50)
        
        # Show stats
        stats = get_stats()
        print(f"\nStats: {stats}")
    
    def add_lead_manual(self, name: str, website: str = None, 
                        address: str = None, phone: str = None,
                        industry: str = None):
        """Manually add a lead"""
        lead_id = add_lead(
            name=name,
            website=website,
            address=address,
            phone=phone,
            industry=industry,
            source="manual"
        )
        print(f"Added lead: {name} (ID: {lead_id})")
        return lead_id
    
    def add_leads_batch(self, leads: list):
        """Add multiple leads"""
        for lead in leads:
            add_lead(
                name=lead.get('name'),
                website=lead.get('website'),
                address=lead.get('address'),
                phone=lead.get('phone'),
                rating=lead.get('rating'),
                industry=lead.get('industry'),
                source="batch"
            )
        print(f"Added {len(leads)} leads")
    
    def show_top_leads(self, limit: int = 10):
        """Show top leads by lowest GEO score"""
        leads = get_top_leads(limit)
        
        if not leads:
            print("No audited leads yet.")
            return
        
        print(f"\n🏆 Top {len(leads)} Leads (Lowest GEO Score):\n")
        print(f"{'Name':<30} {'Score':<8} {'Industry':<15} {'Website'}")
        print("-" * 90)
        
        for lead in leads:
            score = lead.get('geo_score', 'N/A')
            score_str = f"{score}/100" if score else "N/A"
            print(f"{lead['name']:<30} {score_str:<8} {lead.get('industry', 'N/A'):<15} {lead.get('website', 'N/A')}")
    
    def show_stats(self):
        """Show overall statistics"""
        stats = get_stats()
        
        print("\n📊 GeoAIAgent Statistics\n")
        print(f"Total Leads: {stats.get('total_leads', 0)}")
        print(f"Average GEO Score: {stats.get('avg_geo_score', 'N/A')}/100")
        print(f"Emails Sent: {stats.get('emails_sent', 0)}")
        print(f"Interested: {stats.get('interested', 0)}")
        
        print("\nBy Status:")
        for status, count in stats.get('by_status', {}).items():
            print(f"  {status}: {count}")
    
    def daily_report(self) -> str:
        """Generate daily summary for Telegram"""
        stats = get_stats()
        leads = get_top_leads(5)
        
        report = f"""🦞 GeoAIAgent Daily Report - {datetime.now().strftime('%b %d')}

📊 Stats:
- Total Leads: {stats.get('total_leads', 0)}
- Avg GEO Score: {stats.get('avg_geo_score', 'N/A')}/100
- Emails Sent: {stats.get('emails_sent', 0)}

🏆 Top Opportunities:
"""
        for lead in leads:
            report += f"- {lead['name']}: {lead.get('geo_score', 'N/A')}/100\n"
        
        return report


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="GeoAIAgent")
    parser.add_argument("command", choices=["process", "add", "add-batch", "top", "stats", "report", "init"])
    parser.add_argument("--name", help="Business name")
    parser.add_argument("--website", help="Website URL")
    parser.add_argument("--address", help="Address")
    parser.add_argument("--phone", help="Phone number")
    parser.add_argument("--industry", help="Industry")
    parser.add_argument("--limit", type=int, default=10, help="Number of leads to process")
    parser.add_argument("--leads-file", help="JSON file with leads")
    
    args = parser.parse_args()
    
    agent = GeoAIAgent()
    
    if args.command == "init":
        print("Database initialized.")
        
    elif args.command == "process":
        agent.process_leads(limit=args.limit)
        
    elif args.command == "add":
        if not args.name:
            print("Error: --name required")
            return
        agent.add_lead_manual(
            name=args.name,
            website=args.website,
            address=args.address,
            phone=args.phone,
            industry=args.industry
        )
        
    elif args.command == "add-batch":
        if not args.leads_file:
            print("Error: --leads-file required")
            return
        with open(args.leads_file) as f:
            leads = json.load(f)
        agent.add_leads_batch(leads)
        
    elif args.command == "top":
        agent.show_top_leads(limit=args.limit)
        
    elif args.command == "stats":
        agent.show_stats()
        
    elif args.command == "report":
        print(agent.daily_report())


if __name__ == "__main__":
    main()
