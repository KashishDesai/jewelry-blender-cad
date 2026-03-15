"""
batch_render.py
===============
Unattended batch render pipeline for multiple jewelry pieces.
Spawns individual Blender processes per piece (isolates memory, prevents crashes).

Usage:
    python scripts/pipeline/batch_render.py \
        --blender /path/to/blender \
        --pieces ring:solitaire_diamond:yellow_gold ring:halo:white_gold \
        --output output/ \
        --samples 512 \
        --resolution 1920x1080

Or with a batch config JSON:
    python scripts/pipeline/batch_render.py \
        --blender /path/to/blender \
        --batch-config batch_jobs.json \
        --output output/
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RenderJob:
    jewelry_type: str
    preset: str
    metal: str
    output_dir: str
    samples: Optional[int] = None
    resolution: Optional[str] = None
    frames: Optional[int] = None
    extra_args: list = field(default_factory=list)


class BatchRenderer:
    def __init__(self, blender_path: str, script_path: str, output_dir: str):
        self.blender = blender_path
        self.script = script_path
        self.output_dir = output_dir
        self.results = []

    def run_jobs(self, jobs: list[RenderJob], max_parallel: int = 1):
        """
        Execute all render jobs.

        Args:
            jobs:         List of RenderJob instances.
            max_parallel: Number of parallel Blender processes (default 1 for GPU stability).
        """
        print(f"[batch] {len(jobs)} jobs queued. Parallel: {max_parallel}")
        total = len(jobs)

        if max_parallel == 1:
            for i, job in enumerate(jobs):
                print(f"\n[batch] Job {i+1}/{total}: {job.jewelry_type}:{job.preset}:{job.metal}")
                result = self._run_single(job)
                self.results.append((job, result))
        else:
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_parallel) as pool:
                futures = {pool.submit(self._run_single, job): job for job in jobs}
                for future in concurrent.futures.as_completed(futures):
                    job = futures[future]
                    result = future.result()
                    self.results.append((job, result))

        self._print_summary()

    def _run_single(self, job: RenderJob) -> dict:
        """Invoke Blender subprocess for one render job."""
        cmd = [
            self.blender,
            "--background",
            "--python", self.script,
            "--",
            "--type",    job.jewelry_type,
            "--preset",  job.preset,
            "--metal",   job.metal,
            "--output",  job.output_dir or self.output_dir,
        ]

        if job.samples:
            cmd += ["--samples", str(job.samples)]
        if job.resolution:
            cmd += ["--resolution", job.resolution]
        if job.frames:
            cmd += ["--frames", str(job.frames)]
        if job.extra_args:
            cmd += job.extra_args

        label = f"{job.jewelry_type}_{job.preset}_{job.metal}"
        start = time.time()
        print(f"[batch] Starting: {label}")

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=7200,  # 2 hour timeout per piece
            )
            elapsed = time.time() - start
            success = result.returncode == 0
            if not success:
                print(f"[batch] FAILED: {label}\n{result.stderr[-2000:]}")
            else:
                print(f"[batch] Done: {label} ({elapsed:.0f}s)")
            return {
                "label": label,
                "success": success,
                "elapsed_s": elapsed,
                "stdout": result.stdout[-500:],
                "stderr": result.stderr[-500:] if not success else "",
            }
        except subprocess.TimeoutExpired:
            return {"label": label, "success": False, "elapsed_s": 7200, "error": "timeout"}
        except Exception as e:
            return {"label": label, "success": False, "error": str(e)}

    def _print_summary(self):
        success = [r for _, r in self.results if r.get("success")]
        failed  = [r for _, r in self.results if not r.get("success")]
        print(f"\n{'='*50}")
        print(f"Batch Complete: {len(success)}/{len(self.results)} succeeded")
        if failed:
            print("Failed jobs:")
            for r in failed:
                print(f"  - {r['label']}: {r.get('error', 'non-zero exit')}")
        total_time = sum(r.get("elapsed_s", 0) for _, r in self.results)
        print(f"Total render time: {total_time/3600:.2f} hours")
        print(f"{'='*50}\n")


def parse_job(job_str: str, output_dir: str) -> RenderJob:
    """Parse 'type:preset:metal' string into a RenderJob."""
    parts = job_str.split(":")
    if len(parts) < 3:
        raise ValueError(f"Job format must be 'type:preset:metal', got: {job_str}")
    return RenderJob(
        jewelry_type=parts[0],
        preset=parts[1],
        metal=parts[2],
        output_dir=output_dir,
    )


def load_batch_config(config_path: str, output_dir: str) -> list[RenderJob]:
    """Load a JSON batch config file."""
    with open(config_path) as f:
        data = json.load(f)
    jobs = []
    for item in data.get("jobs", []):
        jobs.append(RenderJob(
            jewelry_type=item["type"],
            preset=item["preset"],
            metal=item.get("metal", "yellow_gold"),
            output_dir=item.get("output_dir", output_dir),
            samples=item.get("samples"),
            resolution=item.get("resolution"),
            frames=item.get("frames"),
            extra_args=item.get("extra_args", []),
        ))
    return jobs


def find_blender() -> str:
    """Try to auto-detect Blender installation."""
    import shutil
    candidates = [
        shutil.which("blender"),
        "/Applications/Blender.app/Contents/MacOS/Blender",
        "/usr/bin/blender",
        "/usr/local/bin/blender",
        "C:\\Program Files\\Blender Foundation\\Blender 4.0\\blender.exe",
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return "blender"   # Hope it's on PATH


def main():
    parser = argparse.ArgumentParser(description="Jewelry batch render pipeline")
    parser.add_argument("--blender", default=None,
                        help="Path to Blender executable (auto-detected if not specified)")
    parser.add_argument("--pieces", nargs="+", default=[],
                        help="Pieces to render: 'type:preset:metal' ...")
    parser.add_argument("--batch-config", default=None,
                        help="Path to JSON batch config file")
    parser.add_argument("--output", default="output",
                        help="Output directory")
    parser.add_argument("--samples", type=int, default=None)
    parser.add_argument("--resolution", default=None)
    parser.add_argument("--frames", type=int, default=None)
    parser.add_argument("--parallel", type=int, default=1,
                        help="Number of parallel Blender processes")
    args = parser.parse_args()

    blender = args.blender or find_blender()
    script = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "blender_scripts", "jewelry_generator.py")
    )
    output_dir = os.path.abspath(args.output)

    # Collect jobs
    jobs: list[RenderJob] = []

    if args.batch_config:
        jobs += load_batch_config(args.batch_config, output_dir)

    for piece_str in args.pieces:
        job = parse_job(piece_str, output_dir)
        if args.samples:
            job.samples = args.samples
        if args.resolution:
            job.resolution = args.resolution
        if args.frames:
            job.frames = args.frames
        jobs.append(job)

    if not jobs:
        # Default: render all ring presets
        defaults = [
            ("ring", "solitaire_diamond", "yellow_gold"),
            ("ring", "pave_band", "white_gold"),
            ("ring", "eternity_band", "platinum"),
            ("ring", "halo", "white_gold"),
            ("earring", "stud_round", "white_gold"),
            ("necklace", "solitaire_pendant", "yellow_gold"),
        ]
        for t, p, m in defaults:
            jobs.append(RenderJob(jewelry_type=t, preset=p, metal=m, output_dir=output_dir))

    renderer = BatchRenderer(blender, script, output_dir)
    renderer.run_jobs(jobs, max_parallel=args.parallel)


if __name__ == "__main__":
    main()
