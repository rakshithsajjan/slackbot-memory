#!/usr/bin/env python3
"""
Process video recordings into the comprehensive memory system.

This script bridges the existing video processing pipeline with the new
multi-layered memory architecture, creating observations, evidence objects,
memory graph nodes/edges, and patterns.

Usage:
    python process_video_to_memory.py --video path/to/video.mov --db memory_v2.sqlite
"""

import argparse
import logging
import sys
import os

from dotenv import load_dotenv
from openai import OpenAI

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.processing import utils, tier1_realtime, processor
from core import database

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main() -> int:
    """Command-line interface."""
    load_dotenv()
    
    parser = argparse.ArgumentParser(
        description="Process iPhone screen recordings into the comprehensive memory system"
    )
    parser.add_argument("--video", required=True, help="Path to input video file")
    parser.add_argument("--db", default="memory_v2.sqlite", help="Path to SQLite database")
    parser.add_argument("--fps", type=float, default=2.0, help="Downsampling FPS (default: 2.0)")
    parser.add_argument("--keep-downsampled", action="store_true", help="Keep downsampled video file")
    parser.add_argument(
        "--ocr-workers",
        type=int,
        default=1,
        help="Number of parallel OCR worker processes (default: 1)",
    )
    parser.add_argument(
        "--segment-duration",
        type=float,
        default=10.0,
        help="Fixed segment duration in seconds (default: 10.0)",
    )
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Fast mode: create observations with summaries immediately, enrich graph later",
    )
    parser.add_argument(
        "--skip-graph",
        action="store_true",
        help="Skip all extraction (observations only, no summaries)",
    )
    
    args = parser.parse_args()
    
    try:
        # Initialize memory database
        logger.info("Initializing memory database...")
        database.init_memory_db(args.db)
        
        # Setup OpenAI
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY environment variable not set")
        openai_client = OpenAI(api_key=api_key)
        
        # Process video
        logger.info(f"Processing video: {args.video}")
        
        # Downsample video
        downsampled = utils.downsample_video(args.video, fps=args.fps)
        
        try:
            # Extract OCR
            logger.info("Step 1/2: Extracting OCR...")
            frame_log = utils.extract_ocr_from_video(downsampled, num_workers=args.ocr_workers)
            
            if not frame_log:
                logger.error("No OCR frames extracted")
                return 1
            
            # Create fixed-duration segments
            logger.info(f"Step 2/2: Creating fixed {args.segment_duration}s segments...")
            segments = utils.create_fixed_segments(frame_log, args.segment_duration)
            
            if not segments:
                logger.error("No segments returned from Gemini")
                return 1
            
            logger.info(f"Created {len(segments)} segments")
            
            # Create video clips (optional - can skip for live streaming)
            logger.info("Creating video clips...")
            clips_dir = os.path.join(os.path.dirname(args.db), "clips")
            os.makedirs(clips_dir, exist_ok=True)
            
            clip_paths = []
            for i, seg in enumerate(segments):
                duration = seg.end_time - seg.start_time
                if duration <= 0:
                    clip_paths.append(None)
                    continue
                
                clip_filename = f"segment_{i:04d}_{seg.start_time:.1f}-{seg.end_time:.1f}.mp4"
                clip_path = os.path.join(clips_dir, clip_filename)
                
                try:
                    utils.slice_video(downsampled, seg.start_time, duration, clip_path)
                    clip_paths.append(clip_path)
                except Exception as e:
                    logger.warning(f"Failed to create clip {i}: {e}")
                    clip_paths.append(None)
            
            # Process into memory system
            if args.fast:
                # Fast mode: summaries only, enrich later
                logger.info("Fast mode: Creating observations with summaries...")
                stats = tier1_realtime.process_segments_fast(
                    args.db, segments, args.video, clip_paths, openai_client
                )
                
                print(f"\n✅ Fast processing complete!")
                print(f"  Observations: {stats['observations']}")
                print(f"\n💡 Run enrichment in background:")
                print(f"  python cli/enrich_observations.py --db {args.db}")
                print(f"  python cli/enrich_observations.py --db {args.db} --watch  # Continuous")
                
            elif args.skip_graph:
                # Fast mode: just create observations (no graph extraction)
                logger.info("Creating observations only (skip-graph mode)...")
                for i, seg in enumerate(segments):
                    blob_id = database.insert_blob(args.db, uri=args.video, blob_type='video')
                    database.insert_observation(
                        args.db,
                        t_start=seg.start_time,
                        t_end=seg.end_time,
                        ocr_text=seg.ocr,
                        mini_summary=f"Activity {i+1}"
                    )
                logger.info(f"Created {len(segments)} observations")
            else:
                # Full mode: smart processing with context
                logger.info("Processing with contextual awareness (1 LLM call per segment)...")
                stats = processor.process_segments_with_context(
                    args.db, segments, args.video, clip_paths, openai_client, embedding_model="text-embedding-3-small"
                )
                
                logger.info(f"""
Memory system processing complete!
  Observations: {stats['observations']}
  Evidence objects: {stats['evidence']}
  Entities: {stats['entities']}
  Topics: {stats['topics']}
  Sessions: {stats['sessions']}
  Edges: {stats['edges']}
                """)
            
            # Print memory stats
            from core.retrieval import print_memory_stats
            print_memory_stats(args.db)
            
            print(f"\n✅ Processing complete! Memory stored in {args.db}")
            print(f"\nYou can now query your memories with:")
            print(f"  python cli/query.py --db {args.db} --query 'what happened at 5pm?'")
            
        finally:
            # Cleanup downsampled video
            if not args.keep_downsampled and os.path.exists(downsampled):
                os.remove(downsampled)
                logger.info(f"Cleaned up downsampled video: {downsampled}")
        
        return 0
        
    except Exception as e:
        logger.error(f"Processing failed: {e}", exc_info=True)
        print(f"❌ Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

