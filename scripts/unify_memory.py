#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
unify_memory.py
سكربت قراءة/تشخيص لتوحيد الذاكرة بين قواعد البيانات المختلفة.
لا يقوم بأي تعديل (READ-ONLY) في هذه النسخة.
"""

import sqlite3
from pathlib import Path

SOURCES = [
    "/opt/smartfriend-suite/data/smartfriend_unified.db",
    "/opt/smartfriend-suite/cognitive_system/memory/smartfriend_memory.db",
    "/opt/smartfriend-suite/data/neural_memory.db",
    "/opt/smartfriend-suite/bots/data/smartfrind.db",
]

def inspect_db(path: str) -> None:
    p = Path(path)
    if not p.exists():
        print(f"⚠️  تخطي (غير موجود): {p}")
        return

    print(f"\n📊 قاعدة البيانات: {p} ({p.stat().st_size/1024/1024:.2f} MB)")
    conn = sqlite3.connect(str(p))
    conn.row_factory = sqlite3.Row
    try:
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        for row in tables:
            name = row["name"]
            try:
                cnt = conn.execute(f"SELECT COUNT(1) FROM {name}").fetchone()[0]
            except Exception:
                cnt = "N/A"
            print(f"   - {name}: {cnt} rows")
    finally:
        conn.close()

def main() -> None:
    print("🔍 بدء فحص قواعد بيانات الذاكرة (قراءة فقط)...")
    for src in SOURCES:
        inspect_db(src)
    print("\n✅ انتهى الفحص (لم يتم إجراء أي تعديلات).")

if __name__ == "__main__":
    main()
