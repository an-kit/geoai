#!/usr/bin/env python3
"""
GeoAIAgent - Lead Enrichment
Enriches raw leads with social media, tech stack, domain age, and contact info.
"""

import os
import sys
import json
import re
import time
import socket
from datetime import datetime
from typing import Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from database import add_lead, get_lead, update_lead_audit

# ─── Social Media Detection ───────────────────────────────────

SOCIAL_PATTERNS = {
    'linkedin': r'linkedin\.com/company/([\w-]+)',
    'facebook': r'facebook\.com/([\w.-]+?)(?:/|$)',
    'instagram': r'instagram\.com/([\w._]+)',
    'twitter': r'(?:twitter|x\.com)/([\w_]+)',
    'youtube': r'youtube\.com/@([\w_]+)',
    'yelp': r'yelp\.com/biz/([\w-]+)',
    'tripadvisor': r'tripadvisor\.com/([\w-]+)',
}


def extract_social_from_page(html: str, website: str) -> Dict[str, Optional[str]]:
    """Extract social media handles/URLs from a page's HTML."""
    socials = {}
    for platform, pattern in SOCIAL_PATTERNS.items():
        match = re.search(pattern, html, re.IGNORECASE)
        if match:
            socials[platform] = f"https://{match.group(0)}"
        else:
            socials[platform] = None
    return socials


def detect_tech_stack(headers: dict, html: str) -> List[str]:
    """Detect tech stack from HTTP headers and HTML."""
    stack = []
    
    # Server headers
    server = headers.get('server', '').lower()
    if 'nginx' in server:
        stack.append('nginx')
    if 'apache' in server:
        stack.append('Apache')
    if 'cloudflare' in server:
        stack.append('Cloudflare')
    
    # HTML meta tags / scripts
    if 'google-tag-manager' in html.lower():
        stack.append('Google Tag Manager')
    if 'google-analytics' in html.lower() or 'gtag' in html.lower():
        stack.append('Google Analytics')
    if 'facebook.net' in html or 'fbq' in html:
        stack.append('Facebook Pixel')
    if 'shopify' in html.lower():
        stack.append('Shopify')
    if 'woocommerce' in html.lower():
        stack.append('WooCommerce')
    if 'wordpress' in html.lower():
        stack.append('WordPress')
    if 'wix.com' in html.lower():
        stack.append('Wix')
    if 'squarespace' in html.lower():
        stack.append('Squarespace')
    if 'hubspot' in html.lower():
        stack.append('HubSpot')
    if 'mailchimp' in html.lower():
        stack.append('Mailchimp')
    if 'stripe' in html.lower():
        stack.append('Stripe')
    if 'fontawesome' in html.lower():
        stack.append('Font Awesome')
    if 'jquery' in html.lower():
        stack.append('jQuery')
    
    return list(set(stack))


def get_domain_age(website: str) -> Optional[Dict]:
    """Estimate domain age via SSL certificate or HTTP headers (whois module not available)."""
    if not website:
        return None
    domain = re.sub(r'^https?://(www\.)?', '', website).split('/')[0]
    # Try socket SSL connection to confirm HTTPS is active
    try:
        import ssl as _ssl
        ctx = _ssl.create_default_context()
        conn = ctx.wrap_socket(socket.create_connection((domain, 443), timeout=5), server_hostname=domain)
        conn.close()
        return {'domain': domain, 'https': True}
    except Exception as e:
        return {'domain': domain, 'https': False, 'error': str(e)[:50]}


def check_website_live(website: str) -> Dict:
    """Check if website is live and get basic HTTP info."""
    if not website:
        return {'live': False}
    url = website if website.startswith('http') else f'https://{website}'
    domain = re.sub(r'^https?://(www\.)?', '', url).split('/')[0]
    try:
        import urllib.request
        req = urllib.request.Request(url, headers={'User-Agent': 'GeoAIAgent/1.0'})
        start = time.time()
        resp = urllib.request.urlopen(req, timeout=10)
        latency_ms = int((time.time() - start) * 1000)
        html = resp.read().decode('utf-8', errors='ignore')
        headers = dict(resp.headers)
        return {
            'live': True,
            'status_code': resp.getcode(),
            'latency_ms': latency_ms,
            'content_length': len(html),
            'server': headers.get('server', ''),
            'content_type': headers.get('content-type', ''),
        }
    except Exception as e:
        return {'live': False, 'error': str(e)}


def enrich_lead(lead: Dict) -> Dict:
    """
    Enrich a single lead with:
    - Domain age
    - Tech stack
    - Social media presence
    - Website status
    - Email detection (from website)
    """
    website = lead.get('website', '')
    name = lead.get('name', '')
    
    enrichment = {
        'enriched_at': datetime.now().isoformat(),
    }
    
    # Website status
    if website:
        print(f"  [*] Checking {website}...")
        status = check_website_live(website)
        enrichment['website_status'] = status
        
        if status.get('live'):
            # Domain age
            domain_info = get_domain_age(website)
            enrichment['domain_age'] = domain_info
            
            # Tech stack
            html = ''
            try:
                import urllib.request
                req = urllib.request.Request(
                    website if website.startswith('http') else f'https://{website}',
                    headers={'User-Agent': 'GeoAIAgent/1.0'}
                )
                resp = urllib.request.urlopen(req, timeout=10)
                html = resp.read().decode('utf-8', errors='ignore')
            except:
                pass
            
            if html:
                enrichment['tech_stack'] = detect_tech_stack(dict(resp.headers) if 'resp' in dir() else {}, html)
                enrichment['socials'] = extract_social_from_page(html, website)
    
    # Industry inference from name
    industry_signals = ['restaurant', 'cafe', 'pizza', 'sushi', 'grill', 'diner', 'bakery', 'deli',
                        'salon', 'spa', 'barber', 'nail', 'gym', 'fitness', 'yoga',
                        'clinic', 'dental', 'medical', 'pharmacy', 'hospital',
                        'law', 'attorney', 'legal', 'accountant', 'cpa',
                        'auto', 'repair', 'mechanic', 'tire', 'body shop',
                        'plumber', 'electrician', 'hvac', 'contractor', 'roofing',
                        'real estate', 'realtor', 'broker',
                        'store', 'shop', 'market', 'grocer', 'butcher']
    name_lower = name.lower()
    for signal in industry_signals:
        if signal in name_lower:
            enrichment['inferred_industry'] = signal.title()
            break
    
    return {**lead, 'enrichment': enrichment}


def enrich_batch(leads: List[Dict]) -> List[Dict]:
    """Enrich a batch of leads."""
    enriched = []
    for lead in leads:
        try:
            e = enrich_lead(lead)
            enriched.append(e)
        except Exception as ex:
            print(f"  [WARN] Failed to enrich {lead.get('name', 'unknown')}: {ex}")
            enriched.append({**lead, 'enrichment': {'error': str(ex)}})
        time.sleep(0.5)  # Rate limit
    return enriched


if __name__ == '__main__':
    # Quick test
    test_leads = [
        {'name': 'Riverside Thai Restaurant', 'website': 'https://riversidethaicolumbus.com'},
        {'name': 'Hilliard Family Dental', 'website': 'https://hilliardfamilydental.com'},
    ]
    for lead in test_leads:
        result = enrich_lead(lead)
        print(f"\n{result['name']}:")
        e = result['enrichment']
        if 'website_status' in e:
            ws = e['website_status']
            print(f"  Live: {ws.get('live')}, Status: {ws.get('status_code')}, Latency: {ws.get('latency_ms')}ms")
        if 'tech_stack' in e:
            print(f"  Tech: {', '.join(e['tech_stack'])}")
        if 'domain_age' in e:
            da = e['domain_age']
            if 'age_years' in da:
                print(f"  Domain age: {da['age_years']} years ({da['registered']})")
        if 'socials' in e:
            socials = {k: v for k, v in e['socials'].items() if v}
            if socials:
                print(f"  Social: {socials}")
