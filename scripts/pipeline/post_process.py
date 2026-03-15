"""
post_process.py
===============
Post-processing for rendered 360 jewelry videos.

Operations:
- Frame sequence → MP4 (if Blender didn't compile)
- Color grading (tone mapping, contrast, saturation)
- Thumbnail extraction (cover image at frame 1)
- Quality variants (4K, 1080p, 720p, social media square/vertical)
- Watermark overlay
- Metadata embedding (title, artist, jewelry description)
"""

import argparse
import os
import subprocess
import shutil
from pathlib import Path


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def ffprobe_info(path: str) -> dict:
    """Get video metadata via ffprobe."""
    cmd = [
        "ffprobe", "-v", "quiet",
        "-print_format", "json",
        "-show_streams", "-show_format",
        path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        return {}
    import json
    return json.loads(result.stdout)


def frames_to_video(
    frames_dir: str,
    output_path: str,
    fps: int = 30,
    crf: int = 18,
    preset: str = "slow",
    start_number: int = 1,
):
    """Compile PNG frame sequence to H.264 MP4."""
    if not ffmpeg_available():
        print("[post_process] ERROR: FFmpeg not found.")
        return False

    frame_pattern = os.path.join(frames_dir, "frame_%04d.png")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(fps),
        "-start_number", str(start_number),
        "-i", frame_pattern,
        "-c:v", "libx264",
        "-crf", str(crf),
        "-preset", preset,
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        output_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"[post_process] FFmpeg error:\n{result.stderr}")
        return False
    print(f"[post_process] Video: {output_path}")
    return True


def extract_thumbnail(video_path: str, output_path: str, timestamp: str = "00:00:01"):
    """Extract a single frame as thumbnail (JPEG or PNG)."""
    if not ffmpeg_available():
        return False
    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-ss", timestamp,
        "-vframes", "1",
        "-q:v", "2",
        output_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    ok = result.returncode == 0
    if ok:
        print(f"[post_process] Thumbnail: {output_path}")
    return ok


def create_variants(input_video: str, output_dir: str, name: str):
    """
    Create multiple resolution variants for distribution.
    Generates: 4K, 1080p, 720p, square (1:1), vertical (9:16).
    """
    if not ffmpeg_available():
        return

    variants = [
        ("4k",       "3840:2160"),
        ("1080p",    "1920:1080"),
        ("720p",     "1280:720"),
        ("square",   "1080:1080"),
        ("vertical", "1080:1920"),
    ]

    os.makedirs(output_dir, exist_ok=True)

    for label, scale in variants:
        out_path = os.path.join(output_dir, f"{name}_{label}.mp4")

        # For square/vertical, center-crop; for others, scale
        if label in ("square", "vertical"):
            w, h = scale.split(":")
            vf = f"crop=min(iw\\,ih*(({w}/{h}))):min(ih\\,iw*(({h}/{w}))):0:0,scale={w}:{h}"
        else:
            vf = f"scale={scale}"

        cmd = [
            "ffmpeg", "-y",
            "-i", input_video,
            "-vf", f"{vf},eq=brightness=0.02:contrast=1.05:saturation=1.1",
            "-c:v", "libx264",
            "-crf", "20",
            "-preset", "fast",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            out_path,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            print(f"[post_process] Variant {label}: {out_path}")
        else:
            print(f"[post_process] Variant {label} failed: {result.stderr[-200:]}")


def add_watermark(
    input_video: str,
    output_video: str,
    watermark_text: str = "Adorn By You",
    position: str = "bottom_right",
    opacity: float = 0.6,
):
    """Burn a text watermark onto the video."""
    if not ffmpeg_available():
        return False

    positions = {
        "bottom_right": "x=w-tw-20:y=h-th-20",
        "bottom_left":  "x=20:y=h-th-20",
        "top_right":    "x=w-tw-20:y=20",
        "top_left":     "x=20:y=20",
        "center":       "x=(w-tw)/2:y=(h-th)/2",
    }
    pos = positions.get(position, positions["bottom_right"])

    drawtext = (
        f"drawtext=text='{watermark_text}':"
        f"fontsize=36:fontcolor=white@{opacity}:"
        f"font=Arial:{pos}"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", input_video,
        "-vf", drawtext,
        "-c:v", "libx264",
        "-crf", "18",
        "-preset", "fast",
        "-c:a", "copy",
        output_video,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    ok = result.returncode == 0
    if ok:
        print(f"[post_process] Watermarked: {output_video}")
    return ok


def embed_metadata(video_path: str, title: str, artist: str = "Adorn By You",
                   description: str = "", comment: str = ""):
    """Embed MP4 metadata tags in-place using FFmpeg."""
    if not ffmpeg_available():
        return False

    tmp_path = video_path + ".tmp.mp4"
    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-c", "copy",
        "-metadata", f"title={title}",
        "-metadata", f"artist={artist}",
        "-metadata", f"comment={comment or description}",
        "-metadata", f"description={description}",
        tmp_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        os.replace(tmp_path, video_path)
        print(f"[post_process] Metadata embedded: {video_path}")
        return True
    if os.path.exists(tmp_path):
        os.remove(tmp_path)
    return False


def process_all(output_dir: str, name: str, fps: int = 30, watermark: str = None):
    """
    Full post-processing pipeline for one piece:
    1. Frames → master 4K video
    2. Thumbnail
    3. Resolution variants
    4. Optional watermark
    5. Metadata
    """
    frames_dir = os.path.join(output_dir, "renders", name)
    master_path = os.path.join(output_dir, "videos", f"{name}_360.mp4")
    thumb_path  = os.path.join(output_dir, "videos", f"{name}_thumb.jpg")
    variants_dir = os.path.join(output_dir, "videos", "variants", name)

    # 1. Compile
    if not os.path.exists(master_path):
        frames_to_video(frames_dir, master_path, fps=fps)

    if not os.path.exists(master_path):
        print(f"[post_process] Master video not found, skipping: {master_path}")
        return

    # 2. Thumbnail
    extract_thumbnail(master_path, thumb_path, timestamp="00:00:01")

    # 3. Variants
    create_variants(master_path, variants_dir, name)

    # 4. Watermark (on 1080p variant)
    if watermark:
        v1080 = os.path.join(variants_dir, f"{name}_1080p.mp4")
        if os.path.exists(v1080):
            add_watermark(v1080, v1080.replace(".mp4", "_wm.mp4"), watermark_text=watermark)

    # 5. Metadata
    embed_metadata(master_path, title=name.replace("_", " ").title(),
                   description=f"360-degree product render of {name}")


# ------------------------------------------------------------------
# CLI
# ------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Post-process rendered jewelry videos")
    parser.add_argument("--output", default="output", help="Output root directory")
    parser.add_argument("--name", required=True, help="Piece name (e.g. ring_solitaire_diamond_yellow_gold)")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--watermark", default=None, help="Watermark text to overlay")
    parser.add_argument("--variants-only", action="store_true",
                        help="Only create resolution variants from existing master")
    args = parser.parse_args()

    if args.variants_only:
        master = os.path.join(args.output, "videos", f"{args.name}_360.mp4")
        variants_dir = os.path.join(args.output, "videos", "variants", args.name)
        create_variants(master, variants_dir, args.name)
    else:
        process_all(args.output, args.name, fps=args.fps, watermark=args.watermark)


if __name__ == "__main__":
    main()
