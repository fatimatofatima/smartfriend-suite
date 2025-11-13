#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SmartFriend Unified API
- Health check
- Hybrid search endpoints
- Optional quality system endpoint
"""

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import os
import sqlite3
import sys
import time
from typing import Optional, Dict, Any

DB = "/opt/smartfriend-suite/data/smartfriend_unified.db"
ADMIN_STATIC = "/opt/smartfriend-suite/apps/admin-ui"

# إضافة packages إلى مسار الاستيراد
sys.path.insert(0, "/opt/smartfriend-suite/packages")

# HybridSearch
try:
    from search.hybrid_search import HybridSearch  # type: ignore
    hybrid_search = HybridSearch(DB)
    HYBRID_SEARCH_AVAILABLE = True
except Exception as e:
    print(f"❌ Failed to import HybridSearch: {e}")
    hybrid_search = None
    HYBRID_SEARCH_AVAILABLE = False

# نظام الجودة (اختياري)
try:
    from cognitive_system.brain.quality_filter import Item, quality_score, accept  # type: ignore
    QUALITY_SYSTEM_AVAILABLE = True
except Exception as e:
    print(f"⚠️ Quality system import failed: {e}")
    QUALITY_SYSTEM_AVAILABLE = False

app = FastAPI(title="SmartFriend Unified API")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_db()
    try:
        conn.executescript(
            """
            PRAGMA journal_mode=WAL;
            PRAGMA busy_timeout=15000;

            CREATE TABLE IF NOT EXISTS knowledge_base(
              url TEXT PRIMARY KEY,
              title TEXT,
              content TEXT
            );

            CREATE TABLE IF NOT EXISTS memories(
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              content TEXT,
              importance REAL DEFAULT 1.0,
              created_at TEXT DEFAULT (datetime('now'))
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS kb_fts
            USING fts5(
              url,
              title,
              content,
              tokenize='porter unicode61'
            );
            """
        )
    finally:
        conn.close()


@app.on_event("startup")
async def on_startup() -> None:
    init_db()


# واجهة الإدارة إن وُجدت
if os.path.isdir(ADMIN_STATIC):
    app.mount("/admin", StaticFiles(directory=ADMIN_STATIC, html=True), name="admin")


@app.get("/health")
async def health() -> Dict[str, Any]:
    try:
        conn = get_db()
        cur = conn.execute(
            "SELECT count(1) FROM sqlite_master WHERE type='table'"
        )
        tables = cur.fetchone()[0]
        conn.close()
        return {
            "status": "healthy",
            "database": True,
            "hybrid_search": HYBRID_SEARCH_AVAILABLE,
            "quality_system": QUALITY_SYSTEM_AVAILABLE,
            "tables": tables,
        }
    except Exception as e:
        return {
            "status": "error",
            "database": False,
            "hybrid_search": HYBRID_SEARCH_AVAILABLE,
            "quality_system": QUALITY_SYSTEM_AVAILABLE,
            "error": str(e),
        }


@app.get("/search")
async def search_endpoint(
    query: str = Query(..., min_length=1, description="نص البحث"),
    limit: int = Query(10, ge=1, le=50, description="أقصى عدد للنتائج"),
) -> Dict[str, Any]:
    if not HYBRID_SEARCH_AVAILABLE or hybrid_search is None:
        raise HTTPException(status_code=503, detail="نظام HybridSearch غير متاح حالياً")

    try:
        results = hybrid_search.search(query, limit)
        return {
            "query": query,
            "limit": limit,
            "results_count": len(results),
            "results": results,
            "search_type": "hybrid",
            "timestamp": time.time(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في البحث: {e}")


@app.get("/search/debug")
async def search_debug(
    query: str = Query("test", min_length=1),
    limit: int = Query(5, ge=1, le=50),
) -> Dict[str, Any]:
    info: Dict[str, Any] = {
        "query": query,
        "limit": limit,
        "hybrid_search": HYBRID_SEARCH_AVAILABLE,
    }

    if not HYBRID_SEARCH_AVAILABLE or hybrid_search is None:
        info["error"] = "HybridSearch غير متاح"
        return info

    try:
        results = hybrid_search.search(query, limit)
        info["total_results"] = len(results)
        info["results_sample"] = results[:2]

        conn = get_db()
        rows = conn.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type='table'
              AND (name LIKE '%fts%' OR name LIKE '%search%')
            """
        ).fetchall()
        conn.close()

        info["fts_tables"] = [r[0] for r in rows]
        info["database_size_mb"] = round(os.path.getsize(DB) / (1024 * 1024), 2)
        return info
    except Exception as e:
        info["error"] = str(e)
        return info


@app.get("/quality/check")
async def quality_check(
    text: str = Query(..., min_length=10, description="النص المطلوب تقييم جودته"),
) -> Dict[str, Any]:
    if not QUALITY_SYSTEM_AVAILABLE:
        raise HTTPException(status_code=503, detail="نظام الجودة غير متاح حالياً")

    item = Item(id="api", text=text, conf=0.8, ts=time.time(), trust=0.7)
    score = float(quality_score(item))
    accepted = bool(accept(item))

    return {
        "text": text[:100] + "..." if len(text) > 100 else text,
        "quality_score": round(score, 3),
        "accepted": accepted,
    }
