"""
Video processing utilities (downsampling, slicing, frame iteration).
"""

import os
import subprocess
import logging
from typing import Iterator
from dataclasses import dataclass

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class Frame:
    """A single video frame with timestamp."""
    time_sec: float
    image: np.ndarray


def downsample_video(input_path: str, fps: float = 2.0, max_height: int = 720) -> str:
    """
    Create a downsampled copy of the video at low FPS and lower resolution.
    Returns path to the downsampled video.
    
    Args:
        input_path: Path to input video file
        fps: Target frames per second for downsampled video
        max_height: Maximum height for downsampled video (width calculated automatically)
    
    Returns:
        Path to the downsampled video file
    """
    base, ext = os.path.splitext(input_path)
    output_path = f"{base}_downsampled{ext}"

    cmd = [
        "ffmpeg",
        "-y",
        "-i", input_path,
        "-vf", f"fps={fps},scale=640:-2",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "28",
        "-an",
        output_path,
    ]
    
    logger.info(f"Downsampling video to {output_path}")
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        logger.error(f"ffmpeg failed: {e.stderr}")
        raise RuntimeError(f"Video downsampling failed: {e}")
    
    return output_path


def slice_video(input_path: str, start_sec: float, duration_sec: float, output_path: str) -> str:
    """
    Create a slice of the video from start_sec for duration_sec seconds.
    
    Args:
        input_path: Path to input video file.
        start_sec: Start time in seconds.
        duration_sec: Duration of the slice in seconds.
        output_path: Path to the sliced video file.
        
    Returns:
        Path to the sliced video file.
    """
    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        str(start_sec),
        "-t",
        str(duration_sec),
        "-i",
        input_path,
        "-c",
        "copy",
        output_path,
    ]

    logger.info(f"Slicing video {input_path} -> {output_path} [{start_sec}s + {duration_sec}s]")
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        logger.error(f"ffmpeg slice failed: {e.stderr}")
        raise RuntimeError(f"Video slicing failed: {e}")

    return output_path


def iter_video_frames(video_path: str) -> Iterator[Frame]:
    """
    Iterate through video frames with timestamps.
    
    Args:
        video_path: Path to video file
        
    Yields:
        Frame objects with timestamp and image data
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_idx = 0
    
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            time_sec = frame_idx / fps
            yield Frame(time_sec=time_sec, image=frame)
            frame_idx += 1

    finally:
        cap.release()
