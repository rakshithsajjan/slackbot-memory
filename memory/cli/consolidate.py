#!/usr/bin/env python3
"""
Memory consolidation tool.

Runs periodic cleanup and optimization:
- Entity deduplication
- Session consolidation
- Pattern detection
- Memory compression

Usage:
    # Run all consolidation steps
    python cli/consolidate.py --db memory.sqlite
    
    # Dry run (see what would be done)
    python cli/consolidate.py --db memory.sqlite --dry-run
    
    # Run specific steps only
    python cli/consolidate.py --db memory.sqlite --entities-only
    python cli/consolidate.py --db memory.sqlite --sessions-only
    python cli/consolidate.py --db memory.sqlite --patterns-only
"""

import argparse
import logging
import sys
import os
from pathlib import Path

from dotenv import load_dotenv
import google.generativeai as genai

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.processing import tier3_consolidation as consolidator

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


def main():
    load_dotenv()
    
    parser = argparse.ArgumentParser(description="Consolidate and optimize memory database")
    parser.add_argument('--db', required=True, help='Database path')
    parser.add_argument('--dry-run', action='store_true', help='Show what would be done without making changes')
    parser.add_argument('--entities-only', action='store_true', help='Only deduplicate entities')
    parser.add_argument('--sessions-only', action='store_true', help='Only consolidate sessions')
    parser.add_argument('--patterns-only', action='store_true', help='Only detect patterns')
    parser.add_argument('--compress-only', action='store_true', help='Only compress old observations')
    parser.add_argument('--age-days', type=int, default=30, help='Age threshold for compression (default: 30 days)')
    
    args = parser.parse_args()
    
    # Setup Gemini (optional for entity deduplication)
    genai_client = None
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if api_key:
        genai.configure(api_key=api_key)
        genai_client = genai
    
    if args.dry_run:
        print("🔍 DRY RUN MODE - No changes will be made\n")
    
    print("="*60)
    print("MEMORY CONSOLIDATION")
    print("="*60)
    
    # Run specific steps or all
    if args.entities_only:
        merged = consolidator.deduplicate_entities(args.db, genai_client, args.dry_run)
        print(f"\n✅ Merged {merged} duplicate entities")
    
    elif args.sessions_only:
        merged = consolidator.consolidate_sessions(args.db, args.dry_run)
        print(f"\n✅ Merged {merged} fragmented sessions")
    
    elif args.patterns_only:
        patterns = consolidator.detect_patterns(args.db, args.dry_run)
        print(f"\n✅ Detected {patterns} patterns")
    
    elif args.compress_only:
        compressed = consolidator.compress_old_observations(args.db, args.dry_run, args.age_days)
        print(f"\n✅ Compressed {compressed} old observations")
    
    else:
        # Run all steps
        stats = consolidator.consolidate_memory(args.db, genai_client, args.dry_run)
        
        print("\n" + "="*60)
        print("CONSOLIDATION SUMMARY")
        print("="*60)
        print(f"  Entities merged:        {stats['entities_merged']}")
        print(f"  Sessions merged:        {stats['sessions_merged']}")
        print(f"  Patterns detected:      {stats['patterns_detected']}")
        print(f"  Observations archived:  {stats['observations_compressed']}")
        print("="*60)
    
    if not args.dry_run:
        # Show updated stats
        from core.retrieval import query
        print("\n📊 Updated Memory Statistics:")
        query.print_memory_stats(args.db)
    
    return 0


if __name__ == '__main__':
    sys.exit(main())

