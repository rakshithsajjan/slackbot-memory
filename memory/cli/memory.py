#!/usr/bin/env python3
"""
Unified Memory System CLI.

Usage:
    python cli/memory.py process --video X.mp4 --db Y.sqlite [--fast]
    python cli/memory.py enrich --db Y.sqlite [--watch]
    python cli/memory.py consolidate --db Y.sqlite [--dry-run]
    python cli/memory.py query --db Y.sqlite --query "what happened?"
    python cli/memory.py stats --db Y.sqlite
    python cli/memory.py web --db Y.sqlite [--port 5000]
"""

import argparse
import sys
import os
from pathlib import Path

# Add parent directory and cli directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent))


def main():
    parser = argparse.ArgumentParser(
        description="Memory System - Store and query your digital life",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Commands')
    
    # ========================================================================
    # PROCESS command
    # ========================================================================
    process_parser = subparsers.add_parser('process', help='Process video into memory')
    process_parser.add_argument('--video', required=True, help='Video file path')
    process_parser.add_argument('--db', default='memory.sqlite', help='Database path')
    process_parser.add_argument('--fps', type=float, default=2.0, help='Downsampling FPS')
    process_parser.add_argument('--segment-duration', type=float, default=10.0, help='Segment duration (seconds)')
    process_parser.add_argument('--ocr-workers', type=int, default=1, help='OCR worker processes')
    process_parser.add_argument('--fast', action='store_true', help='Fast mode (summaries only, enrich later)')
    process_parser.add_argument('--skip-graph', action='store_true', help='Skip all extraction')
    process_parser.add_argument('--keep-downsampled', action='store_true', help='Keep downsampled video')
    
    # ========================================================================
    # ENRICH command
    # ========================================================================
    enrich_parser = subparsers.add_parser('enrich', help='Enrich observations with graph data')
    enrich_parser.add_argument('--db', required=True, help='Database path')
    enrich_parser.add_argument('--watch', action='store_true', help='Watch continuously')
    enrich_parser.add_argument('--batch-size', type=int, default=10, help='Batch size')
    enrich_parser.add_argument('--interval', type=int, default=30, help='Check interval (seconds)')
    
    # ========================================================================
    # CONSOLIDATE command
    # ========================================================================
    consolidate_parser = subparsers.add_parser('consolidate', help='Consolidate and optimize memory')
    consolidate_parser.add_argument('--db', required=True, help='Database path')
    consolidate_parser.add_argument('--dry-run', action='store_true', help='Show without making changes')
    consolidate_parser.add_argument('--entities-only', action='store_true', help='Only deduplicate entities')
    consolidate_parser.add_argument('--sessions-only', action='store_true', help='Only consolidate sessions')
    consolidate_parser.add_argument('--patterns-only', action='store_true', help='Only detect patterns')
    
    # ========================================================================
    # QUERY command
    # ========================================================================
    query_parser = subparsers.add_parser('query', help='Query your memories')
    query_parser.add_argument('--db', required=True, help='Database path')
    query_parser.add_argument('--query', help='Natural language query')
    query_parser.add_argument('--who', help='Query about a person')
    query_parser.add_argument('--whats-next', action='store_true', help='Show upcoming commitments')
    
    # ========================================================================
    # STATS command
    # ========================================================================
    stats_parser = subparsers.add_parser('stats', help='Show memory statistics')
    stats_parser.add_argument('--db', required=True, help='Database path')
    
    # ========================================================================
    # WEB command
    # ========================================================================
    web_parser = subparsers.add_parser('web', help='Start web visualization')
    web_parser.add_argument('--db', default='memory.sqlite', help='Database path')
    web_parser.add_argument('--host', default='127.0.0.1', help='Host')
    web_parser.add_argument('--port', type=int, default=5000, help='Port')
    web_parser.add_argument('--debug', action='store_true', help='Debug mode')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    # Route to appropriate handler
    if args.command == 'process':
        import process_video
        process_main = process_video.main
        sys.argv = ['process_video.py', '--video', args.video, '--db', args.db,
                    '--fps', str(args.fps), '--segment-duration', str(args.segment_duration),
                    '--ocr-workers', str(args.ocr_workers)]
        if args.fast:
            sys.argv.append('--fast')
        if args.skip_graph:
            sys.argv.append('--skip-graph')
        if args.keep_downsampled:
            sys.argv.append('--keep-downsampled')
        return process_main()
    
    elif args.command == 'enrich':
        import enrich_observations
        enrich_main = enrich_observations.main
        sys.argv = ['enrich_observations.py', '--db', args.db, '--batch-size', str(args.batch_size),
                    '--interval', str(args.interval)]
        if args.watch:
            sys.argv.append('--watch')
        return enrich_main()
    
    elif args.command == 'consolidate':
        import consolidate
        consolidate_main = consolidate.main
        sys.argv = ['consolidate.py', '--db', args.db]
        if args.dry_run:
            sys.argv.append('--dry-run')
        if args.entities_only:
            sys.argv.append('--entities-only')
        if args.sessions_only:
            sys.argv.append('--sessions-only')
        if args.patterns_only:
            sys.argv.append('--patterns-only')
        return consolidate_main()
    
    elif args.command == 'query':
        import query
        query_main = query.main
        sys.argv = ['query.py', '--db', args.db]
        if args.query:
            sys.argv.extend(['--query', args.query])
        elif args.who:
            sys.argv.extend(['--who', args.who])
        elif args.whats_next:
            sys.argv.append('--whats-next')
        else:
            sys.argv.append('--stats')
        return query_main()
    
    elif args.command == 'stats':
        from core.retrieval import query
        query.print_memory_stats(args.db)
        return 0
    
    elif args.command == 'web':
        sys.path.insert(0, str(Path(__file__).parent.parent / 'tests'))
        from web.app import main as web_main
        sys.argv = ['app.py', '--db', args.db, '--host', args.host, '--port', str(args.port)]
        if args.debug:
            sys.argv.append('--debug')
        return web_main()


if __name__ == '__main__':
    sys.exit(main())

