#!/usr/bin/env python3
"""
GeoAIAgent - Ollama Model Router
Uses different models for different tasks:
- qwen3:8b - Fast tasks (scraping, extraction, scoring)
- minimax-m2.7:cloud - Complex tasks (reasoning, writing)
- kimi-k2.5:cloud - Report writing
"""

import requests
import json
from typing import Optional

# Ubuntu Ollama server
OLLAMA_HOST = "http://192.168.1.111:11434"

# Model selection by task type
# Note: qwen3:8b times out from Mac due to GPU loading. Using cloud models only.
MODELS = {
    "fast": "minimax-m2.7:cloud",       # Fast enough for extraction
    "reasoning": "minimax-m2.7:cloud",  # Complex analysis
    "writing": "kimi-k2.5:cloud",      # Report generation, emails
    "default": "minimax-m2.7:cloud",
}

def generate(model: str, prompt: str, system: str = "", temperature: float = 0.7) -> str:
    """
    Generate text using specified model.
    
    Args:
        model: Model name (e.g., "qwen3:8b", "minimax-m2.7:cloud")
        prompt: User prompt
        system: System prompt (optional)
        temperature: Creativity level (0-1)
    
    Returns:
        Generated text response
    """
    url = f"{OLLAMA_HOST}/api/generate"
    
    full_prompt = f"{system}\n\n{prompt}" if system else prompt
    
    payload = {
        "model": model,
        "prompt": full_prompt,
        "stream": False,
        "options": {
            "temperature": temperature,
            "num_predict": 2048,
        }
    }
    
    try:
        response = requests.post(url, json=payload, timeout=120)
        response.raise_for_status()
        return response.json().get("response", "")
    except requests.exceptions.Timeout:
        return f"[ERROR: Timeout with model {model}]"
    except Exception as e:
        return f"[ERROR: {str(e)}]"


def chat(model: str, messages: list, temperature: float = 0.7) -> str:
    """
    Chat completion using specified model.
    
    Args:
        model: Model name
        messages: List of {"role": "user/assistant/system", "content": "..."}
        temperature: Creativity level (0-1)
    
    Returns:
        Assistant's response
    """
    url = f"{OLLAMA_HOST}/api/chat"
    
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": temperature,
        }
    }
    
    try:
        response = requests.post(url, json=payload, timeout=120)
        response.raise_for_status()
        return response.json().get("message", {}).get("content", "")
    except Exception as e:
        return f"[ERROR: {str(e)}]"


# Task-specific functions
def extract_business_info(html: str, model: str = "fast") -> dict:
    """Extract business info from Google Maps HTML"""
    prompt = f"""Extract business information from this Google Maps search results HTML.
Return a JSON array of businesses, each with: name, address, phone, website, rating.

HTML:
{html[:15000]}

Return ONLY valid JSON, no markdown."""
    
    result = generate(MODELS[model], prompt, system="You extract structured data from HTML. Always return valid JSON.")
    
    try:
        return json.loads(result)
    except:
        return {"error": "Failed to parse", "raw": result[:500]}


def analyze_website(content: str, url: str, model: str = "reasoning") -> dict:
    """Analyze a website for GEO score"""
    prompt = f"""Analyze this website for GEO (Generative Engine Optimization).
Return a JSON object with:
- score: 0-100 overall GEO score
- content_quality: 0-100
- schema_markup: true/false (is JSON-LD present?)
- nap_consistency: 0-100 (name, address, phone visible?)
- media_quality: 0-100 (images, video?)
- issues: array of top 3 problems
- quick_wins: array of top 3 easy fixes
- ai_citation_likelihood: 0-100 (would ChatGPT mention this business?)

Website: {url}
Content preview: {content[:8000]}

Return ONLY valid JSON."""
    
    result = generate(MODELS[model], prompt, system="You are a GEO expert. Return ONLY valid JSON.")
    
    try:
        return json.loads(result)
    except:
        return {"error": "Failed to analyze", "score": 50, "issues": [], "quick_wins": []}


def generate_report(business: dict, analysis: dict, model: str = "writing") -> str:
    """Generate a branded PDF report"""
    prompt = f"""Write a professional GEO audit report for {business['name']}.
Location: {business.get('address', 'N/A')}
Current GEO Score: {analysis.get('score', 'N/A')}/100

ISSUES FOUND:
{chr(10).join(f"- {i}" for i in analysis.get('issues', ['No major issues']))}

QUICK WINS:
{chr(10).join(f"- {w}" for w in analysis.get('quick_wins', ['Add schema markup']))}

Content quality: {analysis.get('content_quality', 'N/A')}/100
Schema markup: {'Present' if analysis.get('schema_markup') else 'Missing'}
NAP consistency: {analysis.get('nap_consistency', 'N/A')}/100

Write a professional report with:
1. Executive summary (2-3 sentences)
2. Score breakdown with explanations
3. Top 3 actionable recommendations
4. Soft CTA for consultation

Keep it under 500 words. Professional but approachable tone."""
    
    return generate(MODELS[model], prompt, temperature=0.6)


def write_outreach_email(business: dict, model: str = "writing") -> dict:
    """Write personalized cold email"""
    prompt = f"""Write a cold outreach email for a local business.
Business: {business['name']}
Industry: {business.get('industry', 'local business')}
Location: {business.get('address', 'N/A')}
Website: {business.get('website', 'N/A')}

Write 3 emails in a sequence:
1. Initial email: Value-first, free audit offer, soft CTA
2. Follow-up (3 days later): Different angle, didn't hear back?
3. Breakup email (7 days later): One last tip, Calendly link

Keep each under 100 words. Sound like a helpful local expert, not a salesperson.

Return JSON with keys: email1, email2, email3, subject1, subject2, subject3"""
    
    result = generate(MODELS[model], prompt, system="You write effective cold emails. Return ONLY valid JSON.")
    
    try:
        return json.loads(result)
    except:
        return {"email1": "Error generating email", "subject1": "Quick question"}


def test_models():
    """Test all models"""
    print("Testing Ollama models...\n")
    
    test_prompt = "What is 2+2? Answer in one word."
    
    for name, model in MODELS.items():
        print(f"Testing {name} ({model})...")
        result = generate(model, test_prompt)
        print(f"  Result: {result.strip()}\n")


if __name__ == "__main__":
    test_models()
