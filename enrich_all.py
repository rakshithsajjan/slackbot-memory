#!/usr/bin/env python3
"""
Enrich ALL observations in the database.
Runs enrichment in a loop until all observations are processed.
"""

import sys
import sqlite3
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
import os
from openai import OpenAI
from memory.core.processing import tier2_enrichment

load_dotenv()

def main():
    db_path = sys.argv[1] if len(sys.argv) > 1 else "slack_memory.sqlite"
    
    # Setup OpenAI
    openai_client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
    
    # Count total unprocessed
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("""
        SELECT COUNT(*) FROM observations 
        WHERE metadata_json IS NULL 
           OR metadata_json LIKE '%"processed": false%'
           OR metadata_json NOT LIKE '%processed%'
    """)
    total = cur.fetchone()[0]
    conn.close()
    
    print(f"📊 Total unprocessed observations: {total}")
    print(f"🚀 Starting enrichment...\n")
    
    processed = 0
    batch_num = 1
    
    while True:
        print(f"\n{'='*60}")
        print(f"Batch {batch_num} (processed {processed}/{total} so far)")
        print(f"{'='*60}")
        
        # Run enrichment on next batch
        stats = tier2_enrichment.enrich_unprocessed_observations(
            db_path, openai_client, batch_size=10
        )
        
        if stats['enriched'] == 0:
            print(f"\n✅ All done! Processed {processed} observations total")
            break
        
        processed += stats['enriched']
        batch_num += 1
        
        print(f"✓ Batch complete: +{stats['entities']} entities, +{stats['evidence']} evidence")
    
    print(f"\n{'='*60}")
    print(f"🎉 Enrichment complete!")
    print(f"   Total processed: {processed}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
