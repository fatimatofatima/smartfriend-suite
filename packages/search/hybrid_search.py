#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HybridSearch - واجهة بحث موحدة فوق smartfriend_unified.db
تستخدم:
- kb_fts (FTS5) إن كانت متاحة
- ثم silver_docs
- ثم knowledge_base كملاذ أخير
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import List, Dict, Any
import sqlite3

DEFAULT_DB = "/opt/smartfriend-suite/data/smartfriend_unified.db"


@dataclass
class SearchResult:
    url: str
    title: str
    snippet: str
    score: float = 1.0


class HybridSearch:
    def __init__(self, db_path: str = DEFAULT_DB) -> None:
        self.db_path = db_path

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _table_exists(self, conn: sqlite3.Connection, name: str) -> bool:
        cur = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name = ? LIMIT 1",
            (name,),
        )
        return cur.fetchone() is not None

    def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        query = (query or "").strip()
        if not query:
            return []

        limit = max(1, min(int(limit), 50))

        conn = self._conn()
        try:
            # 1) kb_fts (المصدر الأساسي)
            if self._table_exists(conn, "kb_fts"):
                cur = conn.execute(
                    """
                    SELECT url,
                           title,
                           substr(content, 1, 200) AS snippet,
                           bm25(kb_fts) AS score
                    FROM kb_fts
                    WHERE kb_fts MATCH ?
                    ORDER BY bm25(kb_fts)
                    LIMIT ?
                    """,
                    (query, limit),
                )
                rows = cur.fetchall()
                if rows:
                    return [dict(r) for r in rows]

            # 2) silver_docs (نصوص مصفاة)
            if self._table_exists(conn, "silver_docs"):
                cur = conn.execute(
                    """
                    SELECT url,
                           title,
                           substr(text, 1, 200) AS snippet,
                           1.0 AS score
                    FROM silver_docs
                    WHERE text LIKE ? OR title LIKE ?
                    ORDER BY promoted_at DESC
                    LIMIT ?
                    """,
                    (f"%{query}%", f"%{query}%", limit),
                )
                rows = cur.fetchall()
                if rows:
                    return [dict(r) for r in rows]

            # 3) knowledge_base (الجدول الكلاسيكي)
            if self._table_exists(conn, "knowledge_base"):
                cur = conn.execute(
                    """
                    SELECT url,
                           title,
                           substr(content, 1, 200) AS snippet,
                           1.0 AS score
                    FROM knowledge_base
                    WHERE content LIKE ? OR title LIKE ?
                    LIMIT ?
                    """,
                    (f"%{query}%", f"%{query}%", limit),
                )
                rows = cur.fetchall()
                if rows:
                    return [dict(r) for r in rows]

            return []
        finally:
            conn.close()


if __name__ == "__main__":
    hs = HybridSearch(DEFAULT_DB)
    out = hs.search("test", limit=3)
    print(f"Found {len(out)} results")
    for r in out:
        print(f"- {r.get('title')}: {r.get('url')}")
