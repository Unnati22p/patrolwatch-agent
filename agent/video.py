"""Sample frames from a short video clip for Gemini Vision."""
import os
import tempfile

import cv2


def sample_frames(video_bytes, suffix=".mp4", max_frames=6):
    """Return up to max_frames evenly spaced (seconds_from_start, jpeg_bytes) pairs."""
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(video_bytes)
        path = tmp.name
    cap = cv2.VideoCapture(path)
    try:
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        if total <= 0 or fps <= 0:
            return []
        count = min(max_frames, total)
        frames = []
        for i in range(count):
            index = int((i + 0.5) * total / count)
            cap.set(cv2.CAP_PROP_POS_FRAMES, index)
            ok, image = cap.read()
            if not ok:
                continue
            h, w = image.shape[:2]
            if w > 960:
                image = cv2.resize(image, (960, int(h * 960 / w)))
            ok, jpg = cv2.imencode(".jpg", image)
            if ok:
                frames.append((index / fps, jpg.tobytes()))
        return frames
    finally:
        cap.release()
        os.remove(path)
