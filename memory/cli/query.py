#!/usr/bin/env python3
"""
Query the comprehensive memory system.

This script provides a command-line interface to query different types
of memories: episodic, semantic, procedural, resource, vault, and prospective.

Usage:
    python query_memory.py --db memory_v2.sqlite --query "what did I do at 5pm?"
    python query_memory.py --db memory_v2.sqlite --who "Adam"
    python query_memory.py --db memory_v2.sqlite --stats
"""

import argparse
import logging
import sys
from typing import Optional

from dotenv import load_dotenv

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.retrieval import query

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def main() -> int:
    """Command-line interface."""
    load_dotenv()
    
    parser = argparse.ArgumentParser(description="Query the comprehensive memory system")
    parser.add_argument("--db", default="memory_v2.sqlite", help="Path to SQLite database")
    
    # Query modes
    query_group = parser.add_mutually_exclusive_group(required=True)
    query_group.add_argument("--query", help="Natural language query")
    query_group.add_argument("--who", help="Query information about a person/entity")
    query_group.add_argument("--how", help="Query how to do something")
    query_group.add_argument("--find", help="Find a resource (document, article, etc.)")
    query_group.add_argument("--whats-next", action="store_true", help="Show upcoming commitments")
    query_group.add_argument("--stats", action="store_true", help="Show memory statistics")
    
    # Additional filters
    parser.add_argument(
        "--types",
        nargs="+",
        choices=['episodic', 'semantic', 'procedural', 'resource', 'vault', 'prospective'],
        help="Specific memory types to query"
    )
    parser.add_argument("--time", type=float, help="Query around a specific time (seconds)")
    parser.add_argument("--window", type=float, default=300.0, help="Time window (seconds, default 300)")
    parser.add_argument("--format", choices=['llm', 'json'], default='llm', help="Output format")
    
    args = parser.parse_args()
    
    try:
        # Statistics mode
        if args.stats:
            query.print_memory_stats(args.db)
            return 0
        
        # Query modes
        result = None
        
        if args.query:
            if args.time is not None:
                # Time-specific query
                result = query.what_happened_at(args.db, args.time, args.window)
            else:
                # General query
                result = query.query_memory(
                    args.db,
                    args.query,
                    memory_types=args.types,
                    format_for_llm=(args.format == 'llm')
                )
        
        elif args.who:
            result = query.who_is(args.db, args.who)
        
        elif args.how:
            result = query.how_do_i(args.db, args.how)
        
        elif args.find:
            result = query.find_resource(args.db, args.find)
        
        elif args.whats_next:
            result = query.whats_next(args.db)
        
        # Print result
        if result:
            print("\n" + "="*60)
            print(result)
            print("="*60 + "\n")
        else:
            print("No results found.")
        
        return 0
        
    except FileNotFoundError:
        print(f"❌ Error: Database not found at {args.db}")
        print("   Have you processed a video yet? Run process_video_to_memory.py first.")
        return 1
    
    except Exception as e:
        logger.error(f"Query failed: {e}", exc_info=True)
        print(f"❌ Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

