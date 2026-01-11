#!/usr/bin/env python3
"""
Reset all observations to unprocessed state and re-enrich everything.
"""

import sqlite3
import sys

def main():
    db_path = sys.argv[1] if len(sys.argv) > 1 else "slack_memory.sqlite"
    
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    # Count total observations
    cur.execute("SELECT COUNT(*) FROM observations")
    total = cur.fetchone()[0]
    
    print(f"Found {total} observations in database")
    print(f"Resetting all to unprocessed state...")
    
    # Reset all observations to unprocessed
    cur.execute("""
        UPDATE observations 
        SET metadata_json = json_set(
            COALESCE(metadata_json, '{}'),
            '$.processed',
            false
        )
    """)
    
    conn.commit()
    
    affected = cur.rowcount
    print(f"✅ Reset {affected} observations to unprocessed")
    
    conn.close()
    
    print(f"\nNow run:")
    print(f"  python3 memory/cli/enrich_observations.py --db {db_path}")
    print(f"\nThis will enrich all {total} observations from scratch.")


if __name__ == "__main__":
    main()
