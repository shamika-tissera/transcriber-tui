import os
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg

AUDIO_EXTENSIONS = {".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".opus", ".wma"}
VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".ts", ".flv", ".wmv", ".m4v"}


def is_video(file_path: str) -> bool:
    return Path(file_path).suffix.lower() in VIDEO_EXTENSIONS


def extract_audio(file_path: str) -> str:
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp_path = tmp.name
    tmp.close()

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    result = subprocess.run(
        [
            ffmpeg_exe, "-y",
            "-i", file_path,
            "-vn",
            "-ar", "16000",
            "-ac", "1",
            "-f", "wav",
            tmp_path,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    if result.returncode != 0:
        os.unlink(tmp_path)
        raise RuntimeError(
            f"ffmpeg failed (exit {result.returncode}): "
            + result.stderr.decode(errors="replace").strip()
        )

    return tmp_path


def get_audio_path(file_path: str) -> tuple[str, bool]:
    if is_video(file_path):
        return extract_audio(file_path), True
    return file_path, False
