#!/usr/bin/env python3
"""
GeoAIAgent - Model Test Script
Tests all models and shows routing logic
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from geoai.scripts.ollama_client import (
    MODELS, generate, analyze_website, 
    write_outreach_email, generate_report
)

def test_fast_model():
    """Test qwen3:8b for fast tasks"""
    print("\n" + "=" * 50)
    print("Testing FAST model (qwen3:8b)")
    print("=" * 50)
    
    prompt = "Extract business info from this: 'Joe's Pizza, 123 Main St, Columbus OH, (614) 555-1234, rating 4.5'"
    
    result = generate(MODELS["fast"], prompt)
    print(f"\nInput: {prompt}")
    print(f"\nOutput:\n{result}")


def test_reasoning_model():
    """Test minimax-m2.7:cloud for reasoning"""
    print("\n" + "=" * 50)
    print("Testing REASONING model (minimax-m2.7:cloud)")
    print("=" * 50)
    
    prompt = """Analyze this local pizza restaurant for GEO:
Business: Joe's Pizza
Website: https://example.com
Content: Family-owned pizzeria serving Columbus since 1985. Best pizza in town!

Rate 0-100: content quality, schema markup likelihood, NAP consistency
Return brief JSON."""
    
    result = generate(MODELS["reasoning"], prompt, temperature=0.5)
    print(f"\nOutput:\n{result}")


def test_writing_model():
    """Test kimi-k2.5:cloud for writing"""
    print("\n" + "=" * 50)
    print("Testing WRITING model (kimi-k2.5:cloud)")
    print("=" * 50)
    
    prompt = """Write a short cold email for Joe's Pizza.
Value first, free audit offer, soft CTA.
Under 80 words."""
    
    result = generate(MODELS["writing"], prompt, temperature=0.6)
    print(f"\nOutput:\n{result}")


def test_full_pipeline():
    """Test full pipeline with sample lead"""
    print("\n" + "=" * 50)
    print("Testing FULL PIPELINE")
    print("=" * 50)
    
    business = {
        "name": "Smile Dental",
        "address": "456 Oak Ave, Columbus, OH",
        "website": "https://smiledental.example.com",
        "phone": "(614) 555-5678",
        "industry": "dentist"
    }
    
    analysis = analyze_website(
        content=f"Dentist website for {business['name']}",
        url=business['website'],
        model="reasoning"
    )
    print(f"\n1. Analysis Score: {analysis.get('score', 'N/A')}/100")
    
    report = generate_report(business, analysis, model="writing")
    print(f"\n2. Report generated ({len(report)} chars)")
    print(f"Preview: {report[:300]}...")
    
    emails = write_outreach_email(business, model="writing")
    print(f"\n3. Emails generated")
    print(f"   Subject 1: {emails.get('subject1', 'N/A')}")


def main():
    print("GeoAIAgent - Model Tests")
    print("=" * 50)
    
    # Test each model type
    test_fast_model()
    test_reasoning_model()
    test_writing_model()
    test_full_pipeline()
    
    print("\n" + "=" * 50)
    print("All tests complete!")
    print("=" * 50)


if __name__ == "__main__":
    main()
