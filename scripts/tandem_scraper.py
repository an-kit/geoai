#!/usr/bin/env python3
"""
GeoAIAgent - Google Maps Scraper using Tandem Browser
Uses the Tandem Browser API (Electron/Chrome with your Google account logged in)
to scrape Google Maps for local business leads.

Verified API (Mar 25, 2026):
  POST /tabs/open         - Open URL (becomes active tab)
  GET  /snapshot          - Get accessibility snapshot of active tab
  POST /act               - Perform actions (scroll/evaluate)
  DELETE /tabs/{id}       - Close tab

The accessibility snapshot contains structured data where each business entry
looks like:
  InlineTextBox "Business Name" [@eN]       <- name (just before rating)
  image "4.5 stars 108 Reviews" [@eN]       <- rating block marker
  StaticText "Bar & grill"                  <- category
  StaticText "5242 Cemetery Road"            <- address
  StaticText "Open" / "Closed"              <- status
"""

import requests
import json
import time
import re
import sys
import os
from typing import List, Dict, Optional


TANDEM_HOST = "http://localhost:8765"
TANDEM_TOKEN_FILE = os.path.expanduser("~/.tandem/api-token")


def get_headers():
    with open(TANDEM_TOKEN_FILE) as f:
        return {"Authorization": f"Bearer {f.read().strip()}"}


def list_tabs() -> List[Dict]:
    try:
        return requests.get(f"{TANDEM_HOST}/tabs/list", headers=get_headers(), timeout=10).json().get("tabs", [])
    except Exception as e:
        print(f"Error listing tabs: {e}")
        return []


def open_url(url: str) -> Optional[str]:
    try:
        r = requests.post(f"{TANDEM_HOST}/tabs/open", headers=get_headers(),
                         json={"url": url}, timeout=30)
        data = r.json()
        if data.get("ok"):
            return data["tab"]["id"]
        print(f"open_url error: {data}")
        return None
    except Exception as e:
        print(f"open_url exception: {e}")
        return None


def close_tab(tab_id: str) -> bool:
    try:
        return requests.delete(f"{TANDEM_HOST}/tabs/{tab_id}", headers=get_headers(), timeout=10).json().get("ok", False)
    except:
        return False


def get_snapshot() -> Dict:
    try:
        return requests.get(f"{TANDEM_HOST}/snapshot", headers=get_headers(), timeout=15).json()
    except Exception as e:
        return {"error": str(e)}


def act(kind: str, **kwargs) -> Dict:
    try:
        payload = {"kind": kind}
        payload.update(kwargs)
        return requests.post(f"{TANDEM_HOST}/act", headers=get_headers(), json=payload, timeout=30).json()
    except Exception as e:
        return {"error": str(e)}


def scroll_down(pixels: int = 1000) -> Dict:
    return act("evaluate", fn=f"window.scrollBy(0, {pixels})")


def parse_maps_snapshot(snapshot_text: str) -> List[Dict]:
    """
    Parse the accessibility snapshot to extract business data.
    
    The snapshot is a text tree where each business entry contains:
    - Name: InlineTextBox just before the stars image
    - Rating: image "X.X stars Y Reviews"
    - Category: StaticText after the rating
    - Price: StaticText "$X–Y" 
    - Address: StaticText with street number + street name
    - Status: StaticText "Open" or "Closed"
    """
    lines = snapshot_text.split('\n')
    businesses = []
    
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        
        # Look for the rating block marker: image "4.5 stars 108 Reviews"
        if re.match(r'- image "(\d+\.?\d*)\s*stars?\s*([\d,]+)\s*Reviews?"', line):
            match = re.search(r'- image "(\d+\.?\d*)\s*stars?\s*([\d,]+)\s*Reviews?"', line)
            rating = float(match.group(1))
            reviews = int(match.group(2).replace(',', ''))
            
            name = None
            category = None
            price = None
            address = None
            status = None
            
            # Look backwards (within ~15 lines) for the name
            # The name is typically in an InlineTextBox just before this image
            for j in range(i - 1, max(0, i - 20), -1):
                prev = lines[j].strip()
                # Skip generic wrappers and whitespace
                if prev in ('- none', '- generic', ''):
                    continue
                # Look for InlineTextBox with business name
                m = re.search(r'InlineTextBox "([^"]{3,100})"', prev)
                if m:
                    candidate = m.group(1).strip()
                    # Filter out common UI elements
                    skip = {'Menu', 'Search', 'Close', 'Price', 'Rating', 'Results',
                            'Open', 'Closed', 'Directions', 'Share', 'Hours', 'More',
                            'More info', 'Next page', 'Previous page', ' '}
                    if candidate and candidate not in skip and len(candidate) > 2:
                        # Avoid the "Sponsored" name as business name
                        if candidate != 'Sponsored':
                            name = candidate
                            break
            
            # Look forwards (within ~20 lines) for category, price, address, status
            for j in range(i + 1, min(len(lines), i + 25)):
                fwd = lines[j].strip()
                
                # Skip wrappers
                if fwd in ('- none', '- generic', '') or fwd.startswith('- '):
                    if not re.search(r'[A-Za-z]', fwd):
                        continue
                
                # Extract StaticText values
                sm = re.search(r'StaticText "([^"]+)"', fwd)
                im = re.search(r'InlineTextBox "([^"]+)"', fwd)
                
                value = None
                if sm:
                    value = sm.group(1).strip()
                elif im:
                    value = im.group(1).strip()
                
                if not value or value == ' ' or not re.search(r'[A-Za-z0-9]', value):
                    continue
                
                # Status
                if value in ('Open', 'Closed', 'Open 24 hours'):
                    status = value
                    continue
                
                # Price range
                if re.match(r'\$[\d]+[–-]\$?[\d]+', value) or re.match(r'\$[\d]+', value):
                    price = value
                    continue
                
                # Category indicators
                if value.lower() in ('restaurant', 'bar & grill', 'bar', 'pub',
                                     'pizza', 'fast food', 'cafe', 'diner', 'bakery',
                                     'indian restaurant', 'chinese restaurant', 'mexican restaurant',
                                     'thai restaurant', 'japanese restaurant', 'sushi restaurant',
                                     'american restaurant', 'italian restaurant', 'mediterranean restaurant'):
                    category = value
                    continue
                
                # Address: starts with number + street name
                if re.match(r'^\d+\s+[\w\s]+(Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Way|Ct|Court|Ohio|OH)', value):
                    address = value
                    continue
                
                # Generic text (could be description or other info)
                if len(value) > 3 and len(value) < 80:
                    # Could be address spread across multiple InlineTextBox lines
                    if re.match(r'^\d+\s+', value):
                        address = value
            
            if name:
                businesses.append({
                    'name': name,
                    'rating': rating,
                    'reviews': reviews,
                    'category': category,
                    'price': price,
                    'address': address,
                    'status': status,
                })
        
        i += 1
    
    # Deduplicate + filter false positives
    false_positives = {'Hilliard', 'Run', 'Pub', 'Ohio', 'Columbus', 'Reviews',
                       'Sponsored', 'Results', 'Open', 'Closed', 'More', 'Next page',
                       'Previous page', 'Menu', 'Search'}
    
    seen = set()
    unique = []
    for biz in businesses:
        name = biz['name']
        # Filter: name must be 3+ chars and not a false positive
        if name not in seen and name not in false_positives and len(name) >= 3:
            # Additional filter: name shouldn't be purely a city/neighborhood
            if not re.match(r'^[A-Z][a-z]+$', name):  # Single capitalized word (like "Hilliard")
                seen.add(name)
                unique.append(biz)
    
    return unique


def scrape_google_maps(query: str, num_pages: int = 3, delay: float = 2.0) -> List[Dict]:
    """Scrape Google Maps for business leads."""
    print(f"\n{'='*60}")
    print(f"GeoAIAgent Scraper - Google Maps")
    print(f"Query: {query}")
    print(f"{'='*60}\n")
    
    all_businesses = []
    tab_ids = []
    
    for page in range(num_pages):
        encoded = requests.utils.quote(query)
        url = f"https://www.google.com/maps/search/{encoded}"
        if page > 0:
            # Append pagination parameter
            url = f"https://www.google.com/maps/search/{encoded}/@?force=ll&start={page * 20}"
        
        print(f"[{page+1}/{num_pages}] Opening: {query}")
        tab_id = open_url(url)
        if not tab_id:
            print("  ERROR: Could not open tab")
            continue
        tab_ids.append(tab_id)
        
        print(f"  Waiting for Google Maps to load...")
        time.sleep(6)
        
        # Scroll to trigger lazy loading of results
        print(f"  Scrolling to load results...")
        for scroll_i in range(6):
            scroll_down(1000)
            time.sleep(delay)
        
        # Get accessibility snapshot
        print(f"  Taking snapshot...")
        snap = get_snapshot()
        if "error" in snap:
            print(f"  Snapshot error: {snap['error']}")
            continue
        
        count = snap.get("count", 0)
        snapshot_text = snap.get("snapshot", "")
        print(f"  Snapshot: {count} elements")
        
        # Parse
        businesses = parse_maps_snapshot(snapshot_text)
        print(f"  → {len(businesses)} businesses extracted")
        
        for biz in businesses:
            print(f"    • {biz['name']} | ⭐ {biz['rating']} ({biz['reviews']} reviews) | {biz.get('status', '?')} | {biz.get('address', '')}")
        
        all_businesses.extend(businesses)
        
        if page < num_pages - 1:
            time.sleep(2)
    
    # Cleanup
    print(f"\nCleaning up {len(tab_ids)} tabs...")
    for tid in tab_ids:
        close_tab(tid)
    
    # Final dedup across pages
    seen = set()
    unique = []
    for biz in all_businesses:
        if biz['name'] not in seen:
            seen.add(biz['name'])
            unique.append(biz)
    
    print(f"\n{'='*60}")
    print(f"COMPLETE: {len(unique)} unique businesses")
    print(f"{'='*60}\n")
    
    return unique


def scrape_by_industry(industry: str, location: str = "Hilliard Ohio", **kwargs) -> List[Dict]:
    return scrape_google_maps(f"{industry} near {location}", **kwargs)


def demo():
    print("=" * 60)
    print("GeoAIAgent - Tandem Browser Scraper Demo")
    print("=" * 60)
    
    tabs = list_tabs()
    print(f"\nCurrent tabs ({len(tabs)}):")
    for t in tabs:
        active = " [ACTIVE]" if t.get("active") else ""
        print(f"  [{t['id']}]{active} {t.get('title', 'No title')[:60]}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python3 tandem_scraper.py demo")
        print("  python3 tandem_scraper.py scrape 'pizza near Hilliard OH'")
        print("  python3 tandem_scraper.py industry 'pizza' 'Columbus Ohio'")
        sys.exit(1)
    
    cmd = sys.argv[1]
    
    if cmd == "demo":
        demo()
    elif cmd == "scrape":
        query = sys.argv[2] if len(sys.argv) > 2 else "restaurants near Hilliard OH"
        results = scrape_google_maps(query, num_pages=2)
        print(json.dumps(results, indent=2))
    elif cmd == "industry":
        industry = sys.argv[2] if len(sys.argv) > 2 else "pizza"
        location = sys.argv[3] if len(sys.argv) > 3 else "Hilliard Ohio"
        results = scrape_by_industry(industry, location, num_pages=2)
        print(json.dumps(results, indent=2))
    else:
        print(f"Unknown: {cmd}")
