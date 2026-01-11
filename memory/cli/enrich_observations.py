#!/usr/bin/env python3
"""
Background enrichment job for observations.

Processes observations that were quickly written during real-time capture,
adding entities, evidence, and graph relationships with full memory context.

Usage:
    # Enrich unprocessed observations
    python cli/enrich_observations.py --db memory.sqlite
    
    # Run continuously (for live streaming)
    python cli/enrich_observations.py --db memory.sqlite --watch
"""

import argparse
import logging
import sys
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.processing import tier2_enrichment

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def main():
    load_dotenv()
    
    parser = argparse.ArgumentParser(description="Enrich observations with entities and graph data")
    parser.add_argument('--db', required=True, help='Database path')
    parser.add_argument('--batch-size', type=int, default=10, help='Observations per batch')
    parser.add_argument('--watch', action='store_true', help='Run continuously (for live streaming)')
    parser.add_argument('--interval', type=int, default=30, help='Seconds between checks in watch mode')
    
    args = parser.parse_args()
    
    # Setup OpenAI
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY environment variable not set")
    openai_client = OpenAI(api_key=api_key)
    
    if args.watch:
        logger.info(f"👁️  Watching for unprocessed observations (checking every {args.interval}s)...")
        logger.info("Press Ctrl+C to stop")
        
        try:
            while True:
                stats = tier2_enrichment.enrich_unprocessed_observations(
                    args.db, openai_client, batch_size=args.batch_size
                )
                
                if stats['enriched'] > 0:
                    logger.info(f"✅ Enriched {stats['enriched']} observations")
                
                time.sleep(args.interval)
                
        except KeyboardInterrupt:
            logger.info("\n👋 Stopped watching")
    else:
        # One-time enrichment
        logger.info("Enriching unprocessed observations...")
        stats = tier2_enrichment.enrich_unprocessed_observations(
            args.db, openai_client, batch_size=args.batch_size
        )
        
        print(f"\n✅ Enrichment complete!")
        print(f"  Enriched: {stats.get('enriched', 0)} observations")
        print(f"  Entities: {stats.get('entities', 0)}")
        print(f"  Evidence: {stats.get('evidence', 0)}")
        print(f"  Sessions: {stats.get('sessions', 0)}")
        print(f"  Edges: {stats.get('edges', 0)}\n")
    
    return 0


if __name__ == '__main__':
    sys.exit(main())

