"""How much processor time does each second of video cost the detector, on this machine?

    python3 bench/bench.py            measures and prints
    python3 bench/bench.py --save     also writes bench/results.json, which the chart is drawn from

Makes its own test video with ffmpeg (H.264, a moving pattern with noise), in a temporary folder of about 30 MB
that is deleted at the end. Decodes in software, on one thread. Needs ffmpeg with libx264.

Starting ffmpeg costs as much as decoding several seconds of the small stream, and a camera starts it only once.
So each job runs on the whole video and on its first two seconds, and the difference is what counts.
"""
import argparse
import json
import platform
import resource
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

SECONDS, SHORT, RUNS = 22, 2, 7
MAIN, SUB = (2560, 1440, 25, "5000k"), (640, 360, 10, "400k")  # invented, but usual for a camera
LOOK = "fps=5,scale=640:360"                                   # what the detector gets, in every case
FFMPEG = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]


def make(path, video, seconds=SECONDS):
    """A camera-like file: one key frame every two seconds, no B-frames."""
    w, h, fps, rate = video
    return FFMPEG + ["-f", "lavfi", "-i", f"testsrc2=size={w}x{h}:rate={fps},noise=alls=6:allf=t", "-t", str(seconds),
                     "-c:v", "libx264", "-preset", "veryfast", "-bf", "0", "-g", str(2 * fps), "-pix_fmt", "yuv420p",
                     "-b:v", rate, "-maxrate", rate, "-bufsize", rate, "-threads", "4", str(path)]


def look(path, seconds):
    """Decode every frame, keep 5 a second at 640x360: the job done for the detector."""
    return FFMPEG + ["-threads", "1", "-filter_threads", "1", "-t", str(seconds), "-i", str(path), "-an", "-vf", LOOK,
                     "-f", "rawvideo", "-pix_fmt", "yuv420p", "/dev/null"]


def record(path, seconds, out):
    """Copy the compressed bytes to a file, decode nothing."""
    return FFMPEG + ["-t", str(seconds), "-i", str(path), "-c", "copy", str(out)]


def cpu(command):
    """Processor seconds used by one command, all threads together."""
    a = resource.getrusage(resource.RUSAGE_CHILDREN)
    subprocess.run(command, check=True, stdin=subprocess.DEVNULL)
    b = resource.getrusage(resource.RUSAGE_CHILDREN)
    return b.ru_utime + b.ru_stime - a.ru_utime - a.ru_stime


def measure(seconds=SECONDS, short=SHORT, runs=RUNS, main=MAIN, sub=SUB):
    with tempfile.TemporaryDirectory() as d:
        big, small, copy = Path(d, "main.mp4"), Path(d, "sub.mp4"), Path(d, "copy.mp4")
        subprocess.run(make(big, main, seconds), check=True)
        subprocess.run(make(small, sub, seconds), check=True)
        jobs = {"look_main": lambda t: look(big, t), "look_sub": lambda t: look(small, t),
                "record_main": lambda t: record(big, t, copy)}
        times = {k: [] for k in jobs}
        for _ in range(runs):  # in turn, so that a busy moment doesn't hit one job only
            for k, job in jobs.items():
                times[k].append(1000 * (cpu(job(seconds)) - cpu(job(short))) / (seconds - short))
        sizes = {"main": big.stat().st_size, "sub": small.stat().st_size}
    version = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.split()[2]
    return {
        "unit": "ms of processor time per second of video", "seconds": seconds - short, "runs": runs,
        "machine": platform.machine(), "ffmpeg": version, "codec": "h264, software, 1 thread",
        "streams": {k: {"width": v[0], "height": v[1], "fps": v[2], "kbit_s": round(sizes[k] * 8 / seconds / 1000)}
                    for k, v in (("main", main), ("sub", sub))},
        "jobs": {k: {"median": round(statistics.median(t), 2), "min": round(min(t), 2), "max": round(max(t), 2)}
                 for k, t in times.items()},
    }


def show(r):
    m, s, c = (r["jobs"][k]["median"] for k in ("look_main", "look_sub", "record_main"))
    px = [v["width"] * v["height"] * v["fps"] for v in r["streams"].values()]
    rows = [f"{k:<12} {v['median']:7.2f}   ({v['min']:.2f} to {v['max']:.2f})" for k, v in r["jobs"].items()]
    return "\n".join([f"{r['unit']}, median of {r['runs']} runs ({r['machine']}, ffmpeg {r['ffmpeg']}, {r['codec']})",
                      *rows, "",
                      f"one stream for both   {m + c:7.2f}", f"two streams           {s + c:7.2f}",
                      f"looking costs {m / s:.1f} times less; the pixel count alone predicts {px[0] / px[1]:.0f} times"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--save", action="store_true", help="write bench/results.json")
    a = p.parse_args()
    try:
        result = measure()
    except (FileNotFoundError, subprocess.CalledProcessError) as e:
        sys.exit(f"ffmpeg with libx264 is needed: {e}")
    print(show(result))
    if a.save:
        Path(__file__).with_name("results.json").write_text(json.dumps(result, indent=1) + "\n")
