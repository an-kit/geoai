#!/usr/bin/env python3
"""
GeoAIAgent - SQLite Database
Stores leads, audits, outreach status
"""

import sqlite3
from datetime import datetime
from typing import Optional, List, Dict
import json

DB_PATH = "/Users/4155ivy/.openclaw/workspace/geoai/db/geoai.db"


def get_connection():
    """Get database connection"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize database schema"""
    conn = get_connection()
    c = conn.cursor()
    
    # Leads table
    c.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            address TEXT,
            phone TEXT,
            website TEXT,
            rating REAL,
            industry TEXT,
            source TEXT,
            geo_score INTEGER,
            content_quality INTEGER,
            schema_markup INTEGER,
            nap_consistency INTEGER,
            media_quality INTEGER,
            ai_citation_likelihood INTEGER,
            issues TEXT,  -- JSON array
            quick_wins TEXT,  -- JSON array
            status TEXT DEFAULT 'new',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Outreach table
    c.execute("""
        CREATE TABLE IF NOT EXISTS outreach (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER,
            channel TEXT,  -- 'email' or 'whatsapp'
            email TEXT,
            email1_sent DATETIME,
            email1_opened DATETIME,
            email1_clicked DATETIME,
            email2_sent DATETIME,
            email3_sent DATETIME,
            whatsapp_sent DATETIME,
            response TEXT,
            interested INTEGER DEFAULT 0,
            meeting_booked DATETIME,
            notes TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (lead_id) REFERENCES leads(id)
        )
    """)
    
    # Reports table
    c.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER,
            file_path TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (lead_id) REFERENCES leads(id)
        )
    """)
    
    # Activity log
    c.execute("""
        CREATE TABLE IF NOT EXISTS activity_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT,
            details TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.commit()
    conn.close()
    print(f"Database initialized at {DB_PATH}")


def add_lead(name: str, address: str = None, phone: str = None, 
             website: str = None, rating: float = None, 
             industry: str = None, source: str = "google_maps") -> int:
    """Add a new lead"""
    conn = get_connection()
    c = conn.cursor()
    
    c.execute("""
        INSERT INTO leads (name, address, phone, website, rating, industry, source)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (name, address, phone, website, rating, industry, source))
    
    lead_id = c.lastrowid
    conn.commit()
    conn.close()
    
    log_activity("lead_added", f"Added lead: {name} (ID: {lead_id})")
    return lead_id


def update_lead_audit(lead_id: int, analysis: dict):
    """Update lead with GEO audit results"""
    conn = get_connection()
    c = conn.cursor()
    
    issues = json.dumps(analysis.get('issues', []))
    quick_wins = json.dumps(analysis.get('quick_wins', []))
    
    c.execute("""
        UPDATE leads SET
            geo_score = ?,
            content_quality = ?,
            schema_markup = ?,
            nap_consistency = ?,
            media_quality = ?,
            ai_citation_likelihood = ?,
            issues = ?,
            quick_wins = ?,
            status = 'audited',
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (
        analysis.get('score'),
        analysis.get('content_quality'),
        1 if analysis.get('schema_markup') else 0,
        analysis.get('nap_consistency'),
        analysis.get('media_quality'),
        analysis.get('ai_citation_likelihood'),
        issues,
        quick_wins,
        lead_id
    ))
    
    conn.commit()
    conn.close()
    log_activity("lead_audited", f"Audited lead ID: {lead_id}, Score: {analysis.get('score')}")


def get_leads_by_status(status: str = "new", limit: int = 50) -> List[Dict]:
    """Get leads by status"""
    conn = get_connection()
    c = conn.cursor()
    
    c.execute("""
        SELECT * FROM leads 
        WHERE status = ? 
        ORDER BY geo_score ASC, rating DESC 
        LIMIT ?
    """, (status, limit))
    
    rows = c.fetchall()
    conn.close()
    
    return [dict(row) for row in rows]


def get_lead(id: int) -> Optional[Dict]:
    """Get single lead by ID"""
    conn = get_connection()
    c = conn.cursor()
    
    c.execute("SELECT * FROM leads WHERE id = ?", (id,))
    row = c.fetchone()
    conn.close()
    
    return dict(row) if row else None


def update_lead_status(lead_id: int, status: str):
    """Update lead status"""
    conn = get_connection()
    c = conn.cursor()
    
    c.execute("""
        UPDATE leads SET status = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (status, lead_id))
    
    conn.commit()
    conn.close()


def add_outreach(lead_id: int, channel: str, email: str = None) -> int:
    """Add outreach record"""
    conn = get_connection()
    c = conn.cursor()
    
    c.execute("""
        INSERT INTO outreach (lead_id, channel, email)
        VALUES (?, ?, ?)
    """, (lead_id, channel, email))
    
    outreach_id = c.lastrowid
    conn.commit()
    conn.close()
    return outreach_id


def update_outreach_email_sent(outreach_id: int, email_num: int = 1):
    """Mark email as sent"""
    conn = get_connection()
    c = conn.cursor()
    
    field = f"email{email_num}_sent"
    c.execute(f"UPDATE outreach SET {field} = CURRENT_TIMESTAMP WHERE id = ?", (outreach_id,))
    
    conn.commit()
    conn.close()


def log_activity(action: str, details: str):
    """Log activity"""
    conn = get_connection()
    c = conn.cursor()
    
    c.execute("INSERT INTO activity_log (action, details) VALUES (?, ?)", (action, details))
    
    conn.commit()
    conn.close()


def get_stats() -> Dict:
    """Get database statistics"""
    conn = get_connection()
    c = conn.cursor()
    
    stats = {}
    
    # Total leads
    c.execute("SELECT COUNT(*) as count FROM leads")
    stats['total_leads'] = c.fetchone()['count']
    
    # By status
    c.execute("SELECT status, COUNT(*) as count FROM leads GROUP BY status")
    stats['by_status'] = {row['status']: row['count'] for row in c.fetchall()}
    
    # Average score
    c.execute("SELECT AVG(geo_score) as avg FROM leads WHERE geo_score IS NOT NULL")
    stats['avg_geo_score'] = round(c.fetchone()['avg'] or 0, 1)
    
    # Outreach
    c.execute("SELECT COUNT(*) as count FROM outreach WHERE email1_sent IS NOT NULL")
    stats['emails_sent'] = c.fetchone()['count']
    
    c.execute("SELECT COUNT(*) as count FROM outreach WHERE interested = 1")
    stats['interested'] = c.fetchone()['count']
    
    conn.close()
    return stats


def get_top_leads(limit: int = 10) -> List[Dict]:
    """Get top leads by lowest geo score (easiest wins)"""
    conn = get_connection()
    c = conn.cursor()
    
    c.execute("""
        SELECT * FROM leads 
        WHERE geo_score IS NOT NULL AND geo_score < 50
        ORDER BY geo_score ASC, rating DESC
        LIMIT ?
    """, (limit,))
    
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]


if __name__ == "__main__":
    init_db()
    print("\nStats:", get_stats())
