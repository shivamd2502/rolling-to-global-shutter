"""Write browser-playable H.264 mp4 files (uses the ffmpeg binary shipped with imageio-ffmpeg)."""
from __future__ import annotations

import subprocess
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np


def write_mp4(path, frames, fps: float, crf: int = 20):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    h, w = frames[0].shape[:2]
    color = frames[0].ndim == 3
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-vcodec", "rawvideo",
           "-s", f"{w}x{h}", "-pix_fmt", "bgr24" if color else "gray", "-r", str(fps), "-i", "-",
           "-an", "-vcodec", "libx264", "-pix_fmt", "yuv420p", "-crf", str(crf), "-preset", "slow",
           "-movflags", "+faststart", str(path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(np.ascontiguousarray(f).tobytes())
    p.stdin.close()
    p.wait()
    return path


def label(img: np.ndarray, text: str, scale: float = 0.6) -> np.ndarray:
    out = img.copy() if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    cv2.rectangle(out, (0, 0), (out.shape[1], 26), (255, 255, 255), -1)
    cv2.putText(out, text, (8, 19), cv2.FONT_HERSHEY_SIMPLEX, scale, (20, 20, 20), 1, cv2.LINE_AA)
    return out


def label2(img: np.ndarray, line1: str, line2: str = "", scale: float = 0.62, colour=(20, 20, 20)) -> np.ndarray:
    """Panel with a two-line white header (big enough to stay readable when the video is shown at page width)."""
    body = img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    head = np.full((58, body.shape[1], 3), 255, np.uint8)
    cv2.putText(head, line1, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, scale, colour, 1, cv2.LINE_AA)
    if line2:
        cv2.putText(head, line2, (8, 48), cv2.FONT_HERSHEY_SIMPLEX, scale * 0.95, (90, 90, 90), 1, cv2.LINE_AA)
    return np.vstack([head, body])


def side_by_side(panels: list[np.ndarray], titles: list[str]) -> np.ndarray:
    return np.hstack([label(p, t) for p, t in zip(panels, titles)])
