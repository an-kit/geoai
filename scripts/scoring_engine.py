#!/usr/bin/env python3
"""
GeoAIAgent - GEO Scoring Engine
Scores local business websites on how well-positioned they are
to be cited by AI chatbots (ChatGPT, Gemini, Perplexity, etc.).

Usage:
    python3 scripts/scoring_engine.py <url>
    python3 scripts/scoring_engine.py https://example.com

Output JSON:
    {score, grade, factors: [{name, score, weight, notes}], quick_wins: [], issues: []}
"""

import sys
import os
import json
import re
import math
import ssl
import urllib.request
import urllib.error
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from html.parser import HTMLParser

# ─── Setup sibling import ──────────────────────────────────────────────────────
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

# ─── Optional dependencies ─────────────────────────────────────────────────────
try:
    import textstat
    TEXTSTAT_OK = True
except ImportError:
    TEXTSTAT_OK = False

try:
    from bs4 import BeautifulSoup
    BS4_OK = True
except ImportError:
    BS4_OK = False

try:
    import requests
    REQUESTS_OK = True
except ImportError:
    REQUESTS_OK = False

# ─── Industry Benchmarks (fallback) ───────────────────────────────────────────
INDUSTRY_BENCHMARKS = {
    "default": {
        "content_quality": 55,
        "schema_markup": 30,
        "nap_consistency": 60,
        "authority_signals": 40,
        "content_freshness": 45,
        "multimedia": 40,
        "page_experience": 60,
        "business_info": 55,
        "ai_citation_score": 30,
        "local_relevance": 50,
    },
    "restaurant": {
        "content_quality": 50,
        "schema_markup": 35,
        "nap_consistency": 70,
        "authority_signals": 35,
        "content_freshness": 40,
        "multimedia": 55,
        "page_experience": 55,
        "business_info": 60,
        "ai_citation_score": 25,
        "local_relevance": 60,
    },
    "home_service": {
        "content_quality": 45,
        "schema_markup": 25,
        "nap_consistency": 65,
        "authority_signals": 30,
        "content_freshness": 35,
        "multimedia": 30,
        "page_experience": 50,
        "business_info": 55,
        "ai_citation_score": 20,
        "local_relevance": 65,
    },
    "healthcare": {
        "content_quality": 65,
        "schema_markup": 50,
        "nap_consistency": 70,
        "authority_signals": 55,
        "content_freshness": 50,
        "multimedia": 45,
        "page_experience": 65,
        "business_info": 70,
        "ai_citation_score": 45,
        "local_relevance": 40,
    },
    "retail": {
        "content_quality": 50,
        "schema_markup": 40,
        "nap_consistency": 65,
        "authority_signals": 45,
        "content_freshness": 55,
        "multimedia": 60,
        "page_experience": 60,
        "business_info": 50,
        "ai_citation_score": 30,
        "local_relevance": 45,
    },
    "legal": {
        "content_quality": 70,
        "schema_markup": 45,
        "nap_consistency": 75,
        "authority_signals": 60,
        "content_freshness": 40,
        "multimedia": 25,
        "page_experience": 55,
        "business_info": 75,
        "ai_citation_score": 50,
        "local_relevance": 55,
    },
}

# ─── Weight definitions ────────────────────────────────────────────────────────
WEIGHTS = {
    "content_quality": 0.20,
    "schema_markup": 0.15,
    "nap_consistency": 0.15,
    "authority_signals": 0.15,
    "content_freshness": 0.10,
    "multimedia": 0.10,
    "page_experience": 0.05,
    "business_info": 0.05,
    "ai_citation_score": 0.03,
    "local_relevance": 0.02,
}

FACTOR_META = {
    "content_quality": {"name": "Content Quality", "weight": 20, "icon": "📝"},
    "schema_markup": {"name": "Schema Markup", "weight": 15, "icon": "🏷️"},
    "nap_consistency": {"name": "NAP Consistency", "weight": 15, "icon": "📍"},
    "authority_signals": {"name": "Authority Signals", "weight": 15, "icon": "🔗"},
    "content_freshness": {"name": "Content Freshness", "weight": 10, "icon": "🕐"},
    "multimedia": {"name": "Multimedia", "weight": 10, "icon": "🎥"},
    "page_experience": {"name": "Page Experience", "weight": 5, "icon": "⚡"},
    "business_info": {"name": "Business Info", "weight": 5, "icon": "🏪"},
    "ai_citation_score": {"name": "AI Citation Score", "weight": 3, "icon": "🤖"},
    "local_relevance": {"name": "Local Relevance", "weight": 2, "icon": "🗺️"},
}


# ─── Web Fetcher ──────────────────────────────────────────────────────────────

class SimpleHTMLFetcher:
    """Fetch HTML from a URL using stdlib (no external deps required)."""

    def __init__(self, timeout: int = 15):
        self.timeout = timeout
        self._session_headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }

    def fetch(self, url: str) -> Tuple[str, str, int]:
        """Returns (html, content_type, status_code). Falls back through http/https."""
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        for scheme in ("https", "http"):
            try:
                target = scheme + "://" + url.replace("https://", "").replace("http://", "")
                req = urllib.request.Request(target, headers=self._session_headers)
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                with urllib.request.urlopen(req, timeout=self.timeout, context=ctx) as resp:
                    status = resp.status
                    content_type = resp.headers.get("Content-Type", "text/html")
                    raw = resp.read()
                    # Try UTF-8, fall back to latin-1
                    try:
                        html = raw.decode("utf-8", errors="replace")
                    except Exception:
                        html = raw.decode("latin-1", errors="replace")
                    return html, content_type, status
            except urllib.error.HTTPError as e:
                if e.code in (301, 302, 303, 307, 308):
                    # Follow redirects manually
                    location = e.headers.get("Location", "")
                    if location:
                        url = location
                        continue
                if e.code == 403 or e.code == 404:
                    return "", "", e.code
                continue
            except Exception:
                continue

        return "", "", 0

    def fetch_with_requests(self, url: str) -> Tuple[str, str, int]:
        """Fetch using requests library if available."""
        if not REQUESTS_OK:
            return self.fetch(url)

        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        try:
            resp = requests.get(
                url,
                headers=self._session_headers,
                timeout=self.timeout,
                allow_redirects=True,
                verify=False,
            )
            return resp.text, resp.headers.get("Content-Type", "text/html"), resp.status_code
        except Exception:
            return self.fetch(url)


# ─── HTML Parsing Utilities ───────────────────────────────────────────────────

def strip_tags(html: str) -> str:
    """Remove HTML tags and decode entities."""
    html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<noscript[^>]*>.*?</noscript>', '', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<[^>]+>', ' ', html)
    html = re.sub(r'&nbsp;', ' ', html)
    html = re.sub(r'&[a-z]+;', ' ', html)
    html = re.sub(r'&#\d+;', ' ', html)
    html = re.sub(r'\s+', ' ', html).strip()
    return html


def extract_json_ld(html: str) -> List[Dict]:
    """Extract JSON-LD structured data."""
    json_lds = []
    # Match <script type="application/ld+json">...</script>
    pattern = r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>'
    for match in re.finditer(pattern, html, re.DOTALL | re.IGNORECASE):
        try:
            json_lds.append(json.loads(match.group(1)))
        except Exception:
            pass
    # Also try generic script tags containing JSON-LD
    pattern2 = r'<script[^>]*>(.*?"@context"\s*:\s*"[^"]*").*?</script>'
    for match in re.finditer(pattern2, html, re.DOTALL | re.IGNORECASE):
        try:
            json_lds.append(json.loads(match.group(0)))
        except Exception:
            pass
    return json_lds


def extract_microdata(html: str) -> List[Dict]:
    """Extract microdata itemscope items."""
    items = []
    # Simple extraction of itemscope blocks
    pattern = r'<[^>]*itemsope[^>]*>'  # typo variant
    for m in re.finditer(pattern, html, re.IGNORECASE):
        pass  # just check presence
    # Check for itemtype attributes
    if re.search(r'itemtype=["\']https?://schema\.org/', html, re.IGNORECASE):
        items.append({"type": "microdata", "found": True})
    return items


def extract_rdfa(html: str) -> bool:
    """Check for RDFa markup."""
    return bool(re.search(r'vocab=["\']https?://schema\.org/', html, re.IGNORECASE))


# ─── Scoring Functions ─────────────────────────────────────────────────────────

def score_content_quality(text: str, raw_html: str) -> Tuple[int, str]:
    """Score content quality: readability, word count, uniqueness."""
    if not text or len(text.strip()) < 50:
        return 0, "No/minimal text content found"

    # Word count
    words = re.findall(r'\b\w+\b', text)
    word_count = len(words)
    char_count = len(text)

    # Content length scoring
    if word_count < 100:
        length_score = 10
        length_note = f"Thin content ({word_count} words)"
    elif word_count < 300:
        length_score = 30
        length_note = f"Short content ({word_count} words)"
    elif word_count < 600:
        length_score = 60
        length_note = f"Moderate content ({word_count} words)"
    elif word_count < 1000:
        length_score = 80
        length_note = f"Good content ({word_count} words)"
    else:
        length_score = 95
        length_note = f"Comprehensive content ({word_count} words)"

    # Readability score
    readability_score = 50
    readability_note = "Readability check unavailable (textstat not installed)"
    if TEXTSTAT_OK and len(words) > 30:
        try:
            grade = textstat.text_standard(text, float_output=True)
            # textstat returns grade level (e.g. 7.0 = 7th grade)
            # Lower is better; 6-8 is ideal for general web
            if grade <= 6:
                readability_score = 90
                readability_note = f"Very easy to read (grade level {grade:.1f})"
            elif grade <= 8:
                readability_score = 85
                readability_note = f"Easy to read (grade level {grade:.1f})"
            elif grade <= 10:
                readability_score = 70
                readability_note = f"Moderate readability (grade level {grade:.1f})"
            elif grade <= 12:
                readability_score = 55
                readability_note = f"Difficult readability (grade level {grade:.1f})"
            else:
                readability_score = 40
                readability_note = f"Very difficult (grade level {grade:.1f})"
        except Exception:
            readability_note = "Readability analysis failed"

    # Sentence variety (unique words ratio)
    if word_count > 0:
        unique_ratio = len(set(w.lower() for w in words)) / word_count
        uniqueness_score = min(100, int(unique_ratio * 150))
    else:
        uniqueness_score = 0

    # Paragraph structure
    paragraphs = [p.strip() for p in text.split('\n\n') if len(p.strip()) > 100]
    structure_score = min(100, len(paragraphs) * 10 + 20) if paragraphs else 10

    # Penalize for excessive keyword stuffing signals
    density_score = 100
    if len(raw_html) > 0:
        visible_text_ratio = char_count / max(1, len(raw_html))
        if visible_text_ratio < 0.05:
            density_score = 20
        elif visible_text_ratio < 0.15:
            density_score = 50

    # Combined weighted score
    score = (
        length_score * 0.30 +
        readability_score * 0.25 +
        uniqueness_score * 0.20 +
        structure_score * 0.15 +
        density_score * 0.10
    )
    score = min(100, max(0, int(score)))

    notes = f"{length_note}. {readability_note}"
    return score, notes


def score_schema_markup(html: str) -> Tuple[int, str]:
    """Score structured data: JSON-LD, microdata, RDFa."""
    score = 0
    notes = []

    # JSON-LD
    json_lds = extract_json_ld(html)
    json_ld_count = len(json_lds)
    if json_ld_count == 0:
        notes.append("No JSON-LD found")
    elif json_ld_count == 1:
        score += 40
        notes.append("1 JSON-LD block found")
    else:
        score += 40 + min(30, (json_ld_count - 1) * 15)
        notes.append(f"{json_ld_count} JSON-LD blocks")

    # Check schema types
    schema_types_found = set()
    for ld in json_lds:
        if isinstance(ld, dict):
            t = ld.get("@type", "")
            if isinstance(t, list):
                schema_types_found.update(t)
            elif t:
                schema_types_found.add(t)

    important_types = {
        "LocalBusiness", "Restaurant", "ProfessionalService",
        "MedicalBusiness", "LegalService", "Store",
        "Organization", "WebSite", "BreadcrumbList",
        "FAQPage", "Review", "AggregateRating",
    }
    found_important = schema_types_found & important_types
    if found_important:
        score += 15
        notes.append(f"Schema types: {', '.join(found_important)}")
    else:
        notes.append(f"Schema types found: {', '.join(schema_types_found) if schema_types_found else 'none notable'}")

    # Microdata
    microdata = extract_microdata(html)
    if microdata:
        score += 10
        notes.append("Microdata found")

    # RDFa
    if extract_rdfa(html):
        score += 5
        notes.append("RDFa found")

    # Organization schema is very important for AI
    if "Organization" in schema_types_found or "LocalBusiness" in schema_types_found:
        score += 10

    score = min(100, score)
    notes_str = "; ".join(notes) if notes else "No structured data"
    return score, notes_str


def score_nap_consistency(html: str, text: str) -> Tuple[int, str]:
    """Score NAP (Name, Address, Phone) consistency on page."""
    notes = []

    # Extract phone patterns
    phone_patterns = [
        r'\+1?\s*\(?[2-9]\d{2}\)?[\s.-]*\d{3}[\s.-]*\d{4}',
        r'\(?\d{3}\)?[\s.-]*\d{3}[\s.-]*\d{4}',
    ]
    phones = set()
    for pat in phone_patterns:
        for m in re.finditer(pat, text):
            p = re.sub(r'[^\d]', '', m.group())
            if len(p) == 10 or (len(p) == 11 and p[0] == '1'):
                phones.add(p[-10:])

    phone_count = len(phones)
    if phone_count == 0:
        notes.append("No phone found")
    elif phone_count == 1:
        notes.append(f"Phone found: {list(phones)[0]}")
    else:
        notes.append(f"Multiple phones ({phone_count}) - check consistency")

    # Extract address patterns
    addr_patterns = [
        r'\d+\s+[\w\s]+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Way|Ct|Court|Circle|Cir)[,\s]+(?:[A-Z][a-z]+\s+)+[A-Z]{2}\s+\d{5}(?:-\d{4})?',
        r'\d+\s+[\w\s]+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Way|Ct|Court)[,\s]+[A-Z][a-z]+,\s*[A-Z]{2}\s+\d{5}',
        r'\d+\s+[\w\s]+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Way)[,\s]+[A-Z][a-z]+[,\s]+[A-Z]{2}',
    ]
    addresses = set()
    for pat in addr_patterns:
        for m in re.finditer(pat, text, re.IGNORECASE):
            addresses.add(m.group().strip())

    addr_count = len(addresses)
    if addr_count == 0:
        notes.append("No address found")
    elif addr_count == 1:
        notes.append(f"Address found")
    else:
        notes.append(f"Multiple addresses ({addr_count})")

    # ZIP code
    zips = re.findall(r'\b\d{5}(?:-\d{4})?\b', text)
    zip_set = set(zips)
    if zips:
        notes.append(f"ZIP(s): {', '.join(list(zip_set)[:3])}")

    # Hours
    hours_patterns = [
        r'(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[^,\n]{0,30}(?:Open|Closed|am|pm|\d{1,2}:\d{2})',
        r'(?:Open|Closed)\s*(?:Today|Tomorrow|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)',
    ]
    hours_found = False
    for pat in hours_patterns:
        if re.search(pat, text, re.IGNORECASE):
            hours_found = True
            break

    if hours_found:
        notes.append("Hours mentioned")

    # Calculate score
    score = 0
    if phone_count == 1:
        score += 35
    elif phone_count > 1:
        score += 20  # Multiple phones but need to verify
    else:
        score += 0

    if addr_count == 1:
        score += 40
    elif addr_count > 1:
        score += 20
    else:
        score += 0

    if len(zip_set) == 1:
        score += 10
    elif len(zip_set) > 1:
        score += 5

    if hours_found:
        score += 15

    score = min(100, score)
    notes_str = "; ".join(notes) if notes else "No NAP data"
    return score, notes_str


def score_authority_signals(html: str, text: str, url: str) -> Tuple[int, str]:
    """Score authority signals: domain age (mock), backlinks indicators, citations."""
    score = 0
    notes = []

    # Domain-level signals
    domain = re.sub(r'^https?://(www\.)?', '', url).split('/')[0].lower()

    # Internal link count (good for site structure)
    internal_links = re.findall(r'href=["\'](/[^"\']*)["\']', html)
    external_links = re.findall(r'href=["\'](https?://[^"\']+)["\']', html)
    link_count = len(internal_links) + len(external_links)

    if link_count > 50:
        score += 20
        notes.append(f"Rich linking ({link_count} links)")
    elif link_count > 20:
        score += 12
        notes.append(f"Moderate linking ({link_count} links)")
    elif link_count > 5:
        score += 5
        notes.append(f"Few links ({link_count})")
    else:
        notes.append("Minimal internal/external linking")

    # Meta description (important for SEO/AI)
    meta_desc = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)["\']',
                          html, re.IGNORECASE)
    if not meta_desc:
        meta_desc = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']description["\']',
                              html, re.IGNORECASE)
    if meta_desc and len(meta_desc.group(1)) > 50:
        score += 15
        notes.append("Meta description present")
    else:
        notes.append("No/wrong meta description")

    # Title
    title = re.search(r'<title[^>]*>([^<]+)</title>', html, re.IGNORECASE)
    if title and len(title.group(1).strip()) > 10:
        score += 10
        notes.append("Page title present")
    else:
        notes.append("Missing page title")

    # Heading structure (H1, H2)
    h1s = re.findall(r'<h1[^>]*>([^<]+)</h1>', html, re.IGNORECASE)
    h2s = re.findall(r'<h2[^>]*>([^<]+)</h2>', html, re.IGNORECASE)
    if h1s:
        score += 15
        notes.append(f"H1 present ({len(h1s)})")
    else:
        notes.append("No H1 heading")
    if h2s:
        score += 10
        notes.append(f"H2s present ({len(h2s)})")
    else:
        notes.append("No H2 headings")

    # Author/byline signals
    author_signals = re.search(
        r'(?:author|by|written by|posted by|name)[:\s]+([A-Z][a-z]+\s+[A-Z][a-z]+)',
        text, re.IGNORECASE
    )
    if author_signals:
        score += 10
        notes.append("Author byline found")

    # SSL/HTTPS (implied by our fetching)
    if url.startswith("https"):
        score += 10
        notes.append("HTTPS enabled")

    score = min(100, score)
    notes_str = "; ".join(notes)
    return score, notes_str


def score_content_freshness(html: str, text: str, headers: Dict) -> Tuple[int, str]:
    """Score content freshness: dates, copyright, CMS hints."""
    score = 0
    notes = []

    # Last-modified from HTTP headers
    last_mod = headers.get("Last-Modified", "") or headers.get("date", "")
    if last_mod:
        notes.append(f"Last-Mod header: {last_mod[:16]}")
        try:
            dt = datetime.strptime(last_mod[:16], "%a, %d %b %Y %H:%M")
            age_days = (datetime.now() - dt).days
            if age_days < 30:
                score += 50
                notes.append("Content appears fresh (<30 days)")
            elif age_days < 180:
                score += 35
                notes.append(f"Content ~{age_days} days old")
            elif age_days < 365:
                score += 20
                notes.append(f"Content ~{age_days} days old")
            else:
                score += 5
                notes.append(f"Content >1 year old")
        except Exception:
            pass
    else:
        notes.append("No Last-Modified header")

    # Copyright year
    copyright_year = re.search(r'©?\s*(?:copyright)?\s*©?\s*(\d{4})', text, re.IGNORECASE)
    if copyright_year:
        yr = int(copyright_year.group(1))
        current_year = datetime.now().year
        if yr == current_year:
            score += 30
            notes.append(f"Copyright {yr} (current)")
        elif yr == current_year - 1:
            score += 20
            notes.append(f"Copyright {yr} (1 yr old)")
        elif yr >= current_year - 2:
            score += 10
            notes.append(f"Copyright {yr}")
        else:
            score += 5
            notes.append(f"Copyright {yr} (old)")

    # "Last updated" / "Updated" / "Posted" text patterns
    date_patterns = [
        r'last\s*(?:updated|modified|posted|published)[:\s]+([A-Z][a-z]+\s+\d{1,2},?\s+\d{4})',
        r'updated[:\s]+(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})',
        r'published[:\s]+(\w+\s+\d{1,2},?\s+\d{4})',
        r'date[:\s]+(\d{4}-\d{2}-\d{2})',
    ]
    date_found = False
    for pat in date_patterns:
        if re.search(pat, text, re.IGNORECASE):
            date_found = True
            score += 20
            notes.append("Content date found in text")
            break

    # CMS generator meta tag
    cms = re.search(r'<meta[^>]+name=["\']generator["\'][^>]+content=["\']([^"\']+)["\']',
                    html, re.IGNORECASE)
    if not cms:
        cms = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']generator["\']',
                        html, re.IGNORECASE)
    if cms:
        notes.append(f"CMS: {cms.group(1)[:50]}")

    # Schema datePublished
    schema_dates = re.findall(r'"datePublished"\s*:\s*"([^"]+)"', html)
    if schema_dates:
        score += 25
        notes.append(f"Schema datePublished: {schema_dates[0][:10]}")

    score = min(100, score)
    notes_str = "; ".join(notes) if notes else "No freshness signals"
    return score, notes_str


def score_multimedia(html: str, text: str) -> Tuple[int, str]:
    """Score multimedia: images, videos, alt text."""
    score = 0
    notes = []

    # Images
    imgs = re.findall(r'<img[^>]+>', html, re.IGNORECASE)
    img_count = len(imgs)

    # Alt text coverage
    imgs_with_alt = [img for img in imgs if re.search(r'alt=["\'][^"\']+["\']', img, re.IGNORECASE)]
    imgs_with_descriptive_alt = [
        img for img in imgs_with_alt
        if len(re.search(r'alt=["\']([^"\']+)["\']', img, re.IGNORECASE).group(1)) > 3
    ]

    if img_count == 0:
        notes.append("No images found")
    else:
        alt_ratio = len(imgs_with_descriptive_alt) / img_count if img_count > 0 else 0
        notes.append(f"{img_count} images, {len(imgs_with_descriptive_alt)} with descriptive alt")
        if img_count >= 5:
            score += 25
        elif img_count >= 2:
            score += 15
        else:
            score += 5

        if alt_ratio >= 0.8:
            score += 30
        elif alt_ratio >= 0.5:
            score += 20
        elif alt_ratio > 0:
            score += 10
        else:
            notes.append("Missing alt text on all images")

    # Videos
    videos = (
        re.findall(r'<video[^>]+>', html, re.IGNORECASE) +
        re.findall(r'<iframe[^>]+youtube[^>]+>', html, re.IGNORECASE) +
        re.findall(r'<iframe[^>]+vimeo[^>]+>', html, re.IGNORECASE) +
        re.findall(r'<source[^>]+type=["\']video/', html, re.IGNORECASE)
    )
    video_count = len(videos)
    if video_count > 0:
        score += 20
        notes.append(f"{video_count} video(s) found")
    else:
        notes.append("No videos found")

    # Audio
    audio = re.findall(r'<audio[^>]+>', html, re.IGNORECASE) + re.findall(r'<source[^>]+type=["\']audio/', html)
    if audio:
        score += 10
        notes.append("Audio content found")

    # Infographics/charts (SVG, canvas)
    svg_count = len(re.findall(r'<svg[^>]+>', html, re.IGNORECASE))
    canvas_count = len(re.findall(r'<canvas[^>]+>', html, re.IGNORECASE))
    if svg_count > 0:
        score += 10
        notes.append(f"{svg_count} SVG(s) found")
    if canvas_count > 0:
        score += 5

    score = min(100, score)
    notes_str = "; ".join(notes)
    return score, notes_str


def score_page_experience(html: str, raw_size: int) -> Tuple[int, str]:
    """Score page experience: load speed estimate, mobile-friendliness."""
    score = 0
    notes = []

    # Page size (rough)
    size_kb = raw_size / 1024
    if size_kb < 500:
        score += 20
        notes.append(f"Page size: {size_kb:.0f}KB (good)")
    elif size_kb < 1500:
        score += 12
        notes.append(f"Page size: {size_kb:.0f}KB (moderate)")
    else:
        score += 5
        notes.append(f"Page size: {size_kb:.0f}KB (heavy)")

    # Mobile viewport meta
    if re.search(r'<meta[^>]+name=["\']viewport["\'][^>]+width=["\']device-width["\']', html, re.IGNORECASE):
        score += 30
        notes.append("Mobile viewport set")
    elif re.search(r'<meta[^>]+name=["\']viewport["\'][^>]+content=["\'][^"\']*width[^"\']*["\']', html, re.IGNORECASE):
        score += 25
        notes.append("Viewport meta present")
    else:
        notes.append("No mobile viewport meta")

    # Viewport meta is essential for mobile experience score
    # Open Graph tags (social/preview)
    og_tags = re.findall(r'<meta[^>]+property=["\']og:[^"\']+["\']', html, re.IGNORECASE)
    if og_tags:
        score += 15
        notes.append(f"Open Graph tags ({len(og_tags)})")
    else:
        notes.append("No Open Graph tags")

    # Twitter cards
    twitter_card = re.search(r'<meta[^>]+name=["\']twitter:card["\']', html, re.IGNORECASE)
    if twitter_card:
        score += 10
        notes.append("Twitter Card meta")
    else:
        notes.append("No Twitter Card")

    # Resource hints (preconnect, preload)
    resource_hints = (
        len(re.findall(r'<link[^>]+rel=["\'](?:preconnect|preload|dns-prefetch)["\']', html, re.IGNORECASE))
    )
    if resource_hints > 0:
        score += 10
        notes.append(f"{resource_hints} resource hint(s)")

    # Lazy loading images
    lazy_imgs = re.findall(r'loading=["\']lazy["\']', html, re.IGNORECASE)
    if lazy_imgs:
        score += 5
        notes.append(f"{len(lazy_imgs)} lazy-loaded images")

    score = min(100, score)
    notes_str = "; ".join(notes)
    return score, notes_str


def score_business_info(html: str, text: str) -> Tuple[int, str]:
    """Score business info completeness: hours, services, team, testimonials."""
    score = 0
    notes = []

    # Hours of operation
    hours_patterns = [
        r'hours?[:\s]*\d{1,2}[.:]?\d{0,2}\s*(?:am|pm)[^\n]{5,50}\d{1,2}[.:]?\d{0,2}\s*(?:am|pm)',
        r'opening\s*hours?[:\s]*\d',
        r'<time[^>]+datetime="[^"]+"',
        r'(?:mon|tue|wed|thu|fri|sat|sun)[^\n]{5,80}(?:am|pm)',
    ]
    hours_found = any(re.search(p, text[:5000], re.IGNORECASE) for p in hours_patterns)
    if hours_found:
        score += 25
        notes.append("Hours of operation found")
    else:
        notes.append("No hours found")

    # Services list (multiple service mentions)
    service_patterns = [
        r'(?:services?|we offer|our services|what we do)[:\s]+[^\n]{50,500}',
        r'<li[^>]*>(?:<[^>]+>)*[A-Z][^\n<]{10,100}',
    ]
    services_found = sum(1 for p in service_patterns if re.search(p, text, re.IGNORECASE))
    if services_found > 0:
        score += 20
        notes.append("Services info found")
    else:
        notes.append("No services section")

    # Team / staff
    team_signals = ["team", "our staff", "our team", "meet the", "our doctors",
                    "our attorneys", "our professionals", "about us"]
    team_count = sum(1 for sig in team_signals if sig in text.lower())
    if team_count > 0:
        score += 20
        notes.append("Team/staff info found")
    else:
        notes.append("No team/staff section")

    # Testimonials / reviews on-page
    testimonial_patterns = [
        r'"testimonial"',
        r'"review"[^>]{0,20}>[^<]{20,500}',
        r'customers?[:\s]+["\'][^"\']{20,200}["\']',
    ]
    testimonial_count = sum(1 for p in testimonial_patterns
                           if re.search(p, text, re.IGNORECASE))
    if testimonial_count > 0:
        score += 20
        notes.append("On-page testimonials")
    else:
        notes.append("No testimonials found")

    # About page signal
    about_patterns = [r'about\s+us', r'our\s+story', r'who\s+we\s+are', r'about\s+our']
    about_found = any(re.search(p, text, re.IGNORECASE) for p in about_patterns)
    if about_found:
        score += 15
        notes.append("About page/section found")
    else:
        notes.append("No about content")

    score = min(100, score)
    notes_str = "; ".join(notes)
    return score, notes_str


def score_ai_citation(html: str, text: str) -> Tuple[int, str]:
    """Score AI citation likelihood: E-E-A-T signals, FAQ content, answer density."""
    score = 0
    notes = []

    # FAQ schema/page
    faq_schema = re.search(r'"@type"\s*:\s*"FAQPage"', html, re.IGNORECASE)
    faq_text = re.search(r'<h[1-3][^>]*>[^<]*faq', text, re.IGNORECASE)
    qa_blocks = re.findall(r'<p[^>]*><strong[^>]*>([^<]{5,200})</strong>', html)
    if faq_schema:
        score += 25
        notes.append("FAQPage schema found")
    elif faq_text:
        score += 20
        notes.append("FAQ heading found")
    elif len(qa_blocks) >= 3:
        score += 15
        notes.append(f"Q&A blocks ({len(qa_blocks)})")
    elif len(qa_blocks) >= 1:
        score += 8
        notes.append(f"Q&A blocks ({len(qa_blocks)})")
    else:
        notes.append("No FAQ content")

    # E-E-A-T signals
    eat_score = 0
    eat_notes = []

    # Experience: years in business, "since [year]"
    since = re.search(r'(?:since|est\.?|established|founded)\s+(\d{4})', text, re.IGNORECASE)
    if since:
        eat_score += 15
        eat_notes.append(f"Years in business ({since.group(1)})")
    else:
        since2 = re.search(r'since\s+(\d{4})', text, re.IGNORECASE)
        if since2:
            eat_score += 10
            eat_notes.append(f"Since {since2.group(1)}")

    # Expertise: author/credentials
    cred_patterns = [
        r'(?:MD|DO|PhD|RN|NP|MPH|MBA|CPA|JD|PE)[^<"\n]{0,30}',
        r'(?:certified|licensed|accredited|board\s+certified)',
        r'(?:specialist|expert|professional)',
    ]
    creds = sum(1 for p in cred_patterns if re.search(p, text, re.IGNORECASE))
    if creds >= 2:
        eat_score += 20
        eat_notes.append(f"Credentials ({creds} signals)")
    elif creds == 1:
        eat_score += 12
        eat_notes.append("Credential found")

    # Trust: awards, affiliations
    trust_patterns = [
        r'(?:award|accredit|affiliat|associat|member|recogni)',
        r'(?:BBB|Angie|HomeAdvisor|Yelp|Google\s+Guaranteed)',
    ]
    trust = sum(1 for p in trust_patterns if re.search(p, text, re.IGNORECASE))
    if trust >= 2:
        eat_score += 15
        eat_notes.append("Trust/affiliation signals")
    elif trust == 1:
        eat_score += 8

    score += eat_score
    notes.extend(eat_notes)

    # Answer density: short paragraphs that directly answer questions
    short_paragraphs = [p.strip() for p in text.split('\n') if 50 < len(p.strip()) < 200]
    if len(short_paragraphs) >= 5:
        score += 20
        notes.append(f"Answer-dense content ({len(short_paragraphs)} paragraphs)")
    elif len(short_paragraphs) >= 2:
        score += 10
        notes.append("Some answer-style paragraphs")
    else:
        notes.append("Lacks answer-style content")

    # "How to" / step-by-step content
    howto = re.search(r'(?:how\s+to|step\s+by\s+step|instructions?|guide|tutorial)',
                      text, re.IGNORECASE)
    if howto:
        score += 10
        notes.append("How-to/guide content")

    # Cite/reference signals
    citations = re.findall(r'(?:source|reference|citation)[:\s]+\w+\.\s+\d{4}', text, re.IGNORECASE)
    if len(citations) >= 3:
        score += 10
        notes.append("Citations/references found")
    elif len(citations) >= 1:
        score += 5

    score = min(100, score)
    notes_str = "; ".join(notes)
    return score, notes_str


def score_local_relevance(text: str, html: str) -> Tuple[int, str]:
    """Score local relevance: city/state in content."""
    score = 0
    notes = []

    states = [
        "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado",
        "Connecticut", "Delaware", "Florida", "Georgia", "Hawaii", "Idaho",
        "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana",
        "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota",
        "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada",
        "New Hampshire", "New Jersey", "New Mexico", "New York",
        "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon",
        "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota",
        "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington",
        "West Virginia", "Wisconsin", "Wyoming", "DC", "D.C.",
    ]
    state_abbrevs = [
        "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
        "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
        "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
        "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
        "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
    ]

    states_found = set()
    for s in states:
        if re.search(r'\b' + s + r'\b', text):
            states_found.add(s)
    for sa in state_abbrevs:
        if re.search(r'\b' + sa + r'\b', text):
            states_found.add(sa)

    if states_found:
        score += 40
        notes.append(f"State(s): {', '.join(list(states_found)[:3])}")
    else:
        notes.append("No state mentioned")

    # City detection
    city_patterns = [
        r'(?:in|near|at|around|for|of)\s+([A-Z][a-z]{2,30})',
        r'([A-Z][a-z]{2,30}),\s*(?:OH|PA|TX|CA|FL|NY|NJ|VA|GA|IL)',
    ]
    cities_found = set()
    for pat in city_patterns:
        for m in re.finditer(pat, text):
            cities_found.add(m.group(1).strip())

    if cities_found:
        score += 30
        notes.append(f"City(s): {', '.join(list(cities_found)[:3])}")
    else:
        notes.append("No clear city name")

    # ZIP code
    zips = re.findall(r'\b\d{5}(?:-\d{4})?\b', text)
    if zips:
        score += 20
        notes.append(f"ZIP(s): {', '.join(list(set(zips))[:3])}")

    # Neighborhood
    neighborhoods = []
    for m in re.finditer(r'(?:neighborhood|area|community|district|borough)\s+(?:of\s+)?([A-Z][a-z]+)', text):
        n = m.group(1).strip()
        if len(n) > 2:
            neighborhoods.append(n)
    if neighborhoods:
        score += 10
        notes.append(f"Neighborhood(s): {', '.join(list(set(neighborhoods))[:3])}")

    score = min(100, score)
    notes_str = "; ".join(notes)
    return score, notes_str


# ─── Benchmark helpers ─────────────────────────────────────────────────────────

def get_benchmark(industry: str) -> Dict:
    """Fetch industry benchmark from database or use fallback."""
    try:
        sys.path.insert(0, os.path.dirname(__file__))
        from database import get_connection
        conn = get_connection()
        c = conn.cursor()
        c.execute("""
            SELECT AVG(geo_score) as score, COUNT(*) as count
            FROM leads WHERE geo_score IS NOT NULL
        """)
        row = c.fetchone()
        conn.close()
        if row and row['count'] >= 3:
            return {"db_avg_score": row['score'], "db_count": row['count']}
    except Exception:
        pass

    return INDUSTRY_BENCHMARKS.get(
        industry.lower().replace(" ", "_"),
        INDUSTRY_BENCHMARKS["default"]
    )


def detect_industry(html: str, text: str) -> str:
    """Heuristically detect industry from page content."""
    text_lower = text.lower()
    signals = {
        "restaurant": ["menu", "reservations", "catering", "dining", "appetizer", "entree", "chef"],
        "home_service": ["plumbing", "hvac", "electrician", "contractor", "roofing", "landscaping", "cleaning"],
        "healthcare": ["doctor", "medical", "clinic", "patient", "health", "wellness", "therapy", "dental"],
        "retail": ["shop", "store", "products", "sale", "buy", "price", "cart", "checkout"],
        "legal": ["attorney", "lawyer", "legal", "court", "law", "case", "client", "practice"],
    }
    best = "default"
    best_score = 0
    for industry, keywords in signals.items():
        count = sum(1 for kw in keywords if kw in text_lower)
        if count > best_score:
            best_score = count
            best = industry
    return best


def compute_grade(score: float) -> str:
    """Convert numeric score to letter grade."""
    if score >= 90: return "A+"
    elif score >= 85: return "A"
    elif score >= 80: return "A-"
    elif score >= 75: return "B+"
    elif score >= 70: return "B"
    elif score >= 65: return "B-"
    elif score >= 60: return "C+"
    elif score >= 55: return "C"
    elif score >= 50: return "C-"
    elif score >= 40: return "D"
    else: return "F"


# ─── Quick Wins & Issues ───────────────────────────────────────────────────────

def generate_quick_wins(factors: List[Dict], text: str, html: str) -> List[str]:
    """Generate actionable quick wins based on factor scores."""
    wins = []
    for f in factors:
        key = f["key"]
        sc = f["score"]
        if key == "schema_markup" and sc < 50:
            wins.append("Add LocalBusiness or Restaurant JSON-LD schema markup")
            wins.append("Include FAQPage schema for AI-friendly Q&A")
        if key == "content_quality" and sc < 50:
            if not TEXTSTAT_OK:
                wins.append("Install textstat: pip install textstat")
            if len(re.findall(r'\b\w+\b', text)) < 300:
                wins.append("Expand page content to 600+ words with substantive paragraphs")
        if key == "multimedia" and sc < 50:
            imgs = re.findall(r'<img[^>]+>', html, re.IGNORECASE)
            with_alt = [i for i in imgs if re.search(r'alt=["\'][^"\']+["\']', i, re.IGNORECASE)]
            if len(imgs) > len(with_alt):
                wins.append("Add descriptive alt text to all images")
        if key == "page_experience":
            if not re.search(r'<meta[^>]+name=["\']viewport["\']', html, re.IGNORECASE):
                wins.append("Add <meta name='viewport' content='width=device-width'> for mobile")
        if key == "ai_citation_score" and sc < 40:
            wins.append("Add an FAQ section with 5+ question-answer pairs")
            wins.append("Include author credentials and years of experience on the page")
            wins.append("Add 'How to' or step-by-step content sections")
        if key == "content_freshness" and sc < 40:
            wins.append("Add 'Last updated' date to page content or schema")
        if key == "business_info" and sc < 50:
            wins.append("Add clear business hours to the homepage")
        if key == "local_relevance" and sc < 50:
            wins.append("Mention your city and state explicitly in page content")
        if key == "nap_consistency" and sc < 60:
            wins.append("Ensure NAP (Name, Address, Phone) appears in footer and contact page")
        if key == "authority_signals" and sc < 50:
            wins.append("Add an 'About' page with author byline and credentials")
            wins.append("Ensure meta description is 120-160 characters")
    return wins[:8]


def generate_issues(factors: List[Dict]) -> List[str]:
    """Generate critical issues from low-scoring factors."""
    issues = []
    critical = {
        "schema_markup": "No structured data — AI chatbots cannot easily parse business info",
        "content_quality": "Thin or poor-quality content — unlikely to be cited",
        "ai_citation_score": "Lacks E-E-A-T signals — AI systems deprioritize without trust signals",
        "nap_consistency": "Missing or inconsistent NAP — critical for local AI citations",
    }
    for f in factors:
        if f["score"] < 25 and f["key"] in critical:
            issues.append(critical[f["key"]])
    return issues[:5]


# ─── Main scoring function ─────────────────────────────────────────────────────

def score_website(url: str) -> Dict:
    """
    Main entry point. Scrapes and scores a website URL.
    Returns: Dict with score, grade, factors, quick_wins, issues, benchmark, industry
    """
    # Step 1: Fetch HTML
    fetcher = SimpleHTMLFetcher(timeout=20)
    html, content_type, status = fetcher.fetch_with_requests(url)
    if not html or status == 0:
        html, content_type, status = fetcher.fetch(url)

    if not html:
        return {
            "error": f"Failed to fetch URL (status {status})",
            "url": url,
            "score": None,
            "grade": None,
            "factors": [],
            "quick_wins": [],
            "issues": ["Could not fetch website — it may be down or blocking requests"],
        }

    # Step 2: Parse
    text = strip_tags(html)
    raw_size = len(html.encode('utf-8', errors='ignore'))
    headers = {}

    # Step 3: Detect industry
    industry = detect_industry(html, text)
    benchmark = get_benchmark(industry)

    # Step 4: Score each factor
    factor_scores = {}
    factor_scores["content_quality"] = score_content_quality(text, html)
    factor_scores["schema_markup"] = score_schema_markup(html)
    factor_scores["nap_consistency"] = score_nap_consistency(html, text)
    factor_scores["authority_signals"] = score_authority_signals(html, text, url)
    factor_scores["content_freshness"] = score_content_freshness(html, text, headers)
    factor_scores["multimedia"] = score_multimedia(html, text)
    factor_scores["page_experience"] = score_page_experience(html, raw_size)
    factor_scores["business_info"] = score_business_info(text, html)
    factor_scores["ai_citation_score"] = score_ai_citation(html, text)
    factor_scores["local_relevance"] = score_local_relevance(text, html)

    # Step 5: Compute weighted total
    weighted_score = 0.0
    factors_out = []
    for key, (raw_score, notes) in factor_scores.items():
        weight = WEIGHTS.get(key, 0)
        clamped = max(0, min(100, raw_score))
        weighted_score += clamped * weight
        factors_out.append({
            "key": key,
            "name": FACTOR_META.get(key, {}).get("name", key),
            "icon": FACTOR_META.get(key, {}).get("icon", ""),
            "score": clamped,
            "weight": int(weight * 100),
            "weighted": round(clamped * weight, 2),
            "notes": notes,
            "benchmark": benchmark.get(key, 50),
        })

    # Step 6: Sort by weighted contribution
    factors_out.sort(key=lambda f: f["weighted"], reverse=True)

    # Step 7: Quick wins & issues
    quick_wins = generate_quick_wins(factors_out, text, html)
    issues = generate_issues(factors_out)

    # Step 8: Format output
    total_score = int(round(weighted_score))
    grade = compute_grade(total_score)

    return {
        "url": url,
        "score": total_score,
        "grade": grade,
        "industry_detected": industry,
        "factors": factors_out,
        "quick_wins": quick_wins,
        "issues": issues,
        "benchmark_avg": benchmark,
        "page_size_kb": round(raw_size / 1024, 1),
        "word_count": len(re.findall(r'\b\w+\b', text)),
    }


# ─── CLI Entry Point ───────────────────────────────────────────────────────────

def main():
    """CLI entry point."""
    if len(sys.argv) < 2:
        print("Usage: python3 scripts/scoring_engine.py <url>", file=sys.stderr)
        print("Example: python3 scripts/scoring_engine.py https://example.com", file=sys.stderr)
        sys.exit(1)

    url = sys.argv[1]
    print("\n" + "=" * 60)
    print("GeoAIAgent - GEO Scoring Engine")
    print(f"URL: {url}")
    print("=" * 60 + "\n")

    print("Scoring in progress...")
    result = score_website(url)

    if result.get("error") and result.get("score") is None:
        print(f"\nERROR: {result['error']}")
        print(json.dumps(result, indent=2))
        sys.exit(1)

    print(f"\n{'-' * 50}")
    print(f"  GEO SCORE: {result['score']}/100  [{result['grade']}]")
    print(f"{'-' * 50}")
    print(f"  Industry: {result['industry_detected']}")
    print(f"  Words: {result['word_count']} | Page: {result['page_size_kb']} KB")
    print(f"\n  Factor Breakdown:")
    for f in result["factors"]:
        bar = "█" * (f["score"] // 5) + "░" * (20 - f["score"] // 5)
        print(f"  {f['icon']} {f['name']:<22} [{bar}] {f['score']:>3}/100")

    if result["quick_wins"]:
        print(f"\n  Quick Wins:")
        for w in result["quick_wins"]:
            print(f"    - {w}")

    if result["issues"]:
        print(f"\n  Critical Issues:")
        for iss in result["issues"]:
            print(f"    x {iss}")

    print(f"\n{'-' * 50}")
    print("JSON output:")
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    main()
