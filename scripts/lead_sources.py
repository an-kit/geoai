#!/usr/bin/env python3
"""
GeoAIAgent - Lead Source Scrapers
Google Places, Yelp, Bing, YellowPages, and directory scrapers.
All use Puppeteer headless Chrome (same approach as NBA proxy).
"""

import json
import os
import sys
import re
import time
import subprocess
import tempfile
from typing import List, Dict, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SCRAPER_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRAPER_DIR)
BROWSER_SCRIPT = os.path.join(PROJECT_DIR, "nbaquant", "scripts", "browser_scraper.js")

# Check if browser scraper exists (from NBA proxy build)
_has_puppeteer = os.path.exists(BROWSER_SCRIPT)


def _run_js(script: str, url: str, timeout: int = 30) -> Optional[dict]:
    """Run Puppeteer JS script and return parsed JSON output."""
    if not _has_puppeteer:
        return None
    try:
        result = subprocess.run(
            ["node", script, url, "--json"],
            capture_output=True, text=True, timeout=timeout,
            cwd=os.path.dirname(script)
        )
        if result.returncode == 0 and result.stdout.strip():
            return json.loads(result.stdout.strip())
    except Exception as e:
        print(f"  [WARN] Browser scrape failed: {e}")
    return None


def scrape_google_places(business_name: str, location: str, max_results: int = 20) -> List[Dict]:
    """
    Find local businesses via Google Places via direct URL scrape.
    Uses text search on Google Maps public endpoint.
    Falls back to directory listings if browser fails.
    """
    results = []
    query = f"{business_name} {location}".replace(' ', '+')
    
    # Try Google Maps text search via browser
    url = f"https://www.google.com/maps/search/{query}"
    data = _run_js(BROWSER_SCRIPT, url, timeout=30)
    
    if data and data.get('places'):
        for place in data['places'][:max_results]:
            results.append({
                'source': 'google_places',
                'name': place.get('name', ''),
                'address': place.get('address', ''),
                'phone': place.get('phone', ''),
                'rating': place.get('rating'),
                'reviews': place.get('reviews', 0),
                'category': place.get('category', ''),
                'url': place.get('url', ''),
            })
    else:
        # Fallback: direct Google Places API simulation via maps search URL
        # This gives us the URL to scrape, but content requires JS rendering
        print(f"  [INFO] Google Places: browser scrape returned no results, using URL-based approach")
        results.append({
            'source': 'google_places',
            'name': business_name,
            'address': location,
            'search_url': f"https://www.google.com/maps/search/{query}",
            'note': 'Requires JS rendering -- use browser tool for full data',
        })
    
    return results


def scrape_yelp(category: str, location: str, max_results: int = 20) -> List[Dict]:
    """
    Scrape Yelp business listings.
    Yelp blocks non-browser requests with Cloudflare.
    Use browser automation or the Yelp Fusion API (free tier: 5,000 calls/day).
    """
    results = []
    query = f"{category} {location}".replace(' ', '+')
    url = f"https://www.yelp.com/search?find_desc={query}&find_loc={location}"
    
    data = _run_js(BROWSER_SCRIPT, url, timeout=30)
    
    if data and data.get('businesses'):
        for biz in data['businesses'][:max_results]:
            results.append({
                'source': 'yelp',
                'name': biz.get('name', ''),
                'address': biz.get('address', ''),
                'phone': biz.get('phone', ''),
                'rating': biz.get('rating'),
                'reviews': biz.get('review_count', 0),
                'category': biz.get('category', ''),
                'url': biz.get('url', ''),
                'price_range': biz.get('price', ''),
            })
    else:
        print(f"  [INFO] Yelp: using search URL (browser rendering needed for full data)")
        results.append({
            'source': 'yelp',
            'category': category,
            'location': location,
            'search_url': url,
            'note': 'Yelp blocks non-browser scraping -- use browser tool or Yelp Fusion API',
        })
    
    return results


def scrape_yellowpages(category: str, location: str, max_results: int = 20) -> List[Dict]:
    """Scrape YellowPages.com listings."""
    results = []
    query = f"{category} {location}".replace(' ', '+')
    url = f"https://www.yellowpages.com/search?search_terms={category}&geo_location_terms={location}"
    
    data = _run_js(BROWSER_SCRIPT, url, timeout=30)
    
    if data and data.get('listings'):
        for listing in data['listings'][:max_results]:
            results.append({
                'source': 'yellowpages',
                'name': listing.get('name', ''),
                'address': listing.get('address', ''),
                'phone': listing.get('phone', ''),
                'rating': listing.get('rating'),
                'category': listing.get('category', ''),
                'url': listing.get('url', ''),
                'years_in_business': listing.get('years_in_business', ''),
            })
    else:
        results.append({
            'source': 'yellowpages',
            'category': category,
            'location': location,
            'search_url': url,
            'note': 'YellowPages blocks non-browser scraping',
        })
    
    return results


def scrape_bing_places(business_name: str, location: str, max_results: int = 20) -> List[Dict]:
    """Scrape Bing Places/Maps listings."""
    results = []
    query = f"{business_name} {location}".replace(' ', '+')
    url = f"https://www.bing.com/maps?q={query}"
    
    data = _run_js(BROWSER_SCRIPT, url, timeout=30)
    
    if data and data.get('places'):
        for place in data['places'][:max_results]:
            results.append({
                'source': 'bing_places',
                'name': place.get('name', ''),
                'address': place.get('address', ''),
                'phone': place.get('phone', ''),
                'url': place.get('url', ''),
            })
    else:
        results.append({
            'source': 'bing_places',
            'name': business_name,
            'search_url': f"https://www.bing.com/maps?q={query}",
            'note': 'Bing Maps blocks non-browser scraping',
        })
    
    return results


def scrape_all_sources(category: str, location: str, max_per_source: int = 10) -> List[Dict]:
    """
    Run all scrapers in parallel-ish (sequential for now) and aggregate leads.
    Returns deduplicated list by name + address.
    """
    all_leads = []
    
    scrapers = [
        ("Google Places", lambda: scrape_google_places(category, location, max_per_source)),
        ("Yelp",          lambda: scrape_yelp(category, location, max_per_source)),
        ("YellowPages",   lambda: scrape_yellowpages(category, location, max_per_source)),
        ("Bing Places",  lambda: scrape_bing_places(category, location, max_per_source)),
    ]
    
    seen = set()
    for name, fn in scrapers:
        print(f"  [*] Scraping {name}...")
        try:
            leads = fn()
            for lead in leads:
                key = (lead.get('name', '').lower(), lead.get('address', '').lower())
                if key not in seen and lead.get('name'):
                    seen.add(key)
                    all_leads.append(lead)
        except Exception as e:
            print(f"  [ERROR] {name} failed: {e}")
        time.sleep(1)  # Rate limiting
    
    print(f"  [+] Total unique leads: {len(all_leads)}")
    return all_leads


def leads_to_json(leads: List[Dict], output_path: str):
    """Save leads to JSON file."""
    with open(output_path, 'w') as f:
        json.dump(leads, f, indent=2)
    print(f"  [+] Saved {len(leads)} leads to {output_path}")


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='GeoAIAgent Lead Source Scraper')
    parser.add_argument('--category', default='restaurants', help='Business category')
    parser.add_argument('--location', default='Columbus, OH', help='Location')
    parser.add_argument('--max', type=int, default=10, help='Max per source')
    parser.add_argument('--output', default=None, help='Output JSON path')
    args = parser.parse_args()
    
    if args.output is None:
        args.output = os.path.join(PROJECT_DIR, f"leads_{args.category.replace(' ','_')}_{args.location.replace(' ','_')}_{int(time.time())}.json")
    
    print(f"Scraping {args.category} in {args.location}...")
    leads = scrape_all_sources(args.category, args.location, args.max)
    leads_to_json(leads, args.output)
    print(f"Done. {len(leads)} leads saved.")
