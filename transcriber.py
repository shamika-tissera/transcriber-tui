from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import ctranslate2
from faster_whisper import WhisperModel


@dataclass
class Segment:
    index: int
    start: float
    end: float
    text: str


def get_device() -> tuple[str, str]:
    try:
        if ctranslate2.get_cuda_device_count() > 0:
            return "cuda", "float16"
    except Exception:
        pass
    return "cpu", "int8"


def load_model(model_name: str, device: str, compute_type: str) -> tuple[WhisperModel, str, str]:
    models_dir = Path(__file__).parent / "models"
    models_dir.mkdir(exist_ok=True)
    try:
        return WhisperModel(model_name, device=device, compute_type=compute_type, download_root=str(models_dir)), device, compute_type
    except Exception:
        if device != "cpu":
            return WhisperModel(model_name, device="cpu", compute_type="int8", download_root=str(models_dir)), "cpu", "int8"
        raise


def transcribe_stream(
    model: WhisperModel,
    audio_path: str,
    language: str | None,
    on_segment: Callable[[Segment], None],
) -> list[Segment]:
    lang = None if language == "auto" else language
    segments_gen, _ = model.transcribe(audio_path, language=lang, beam_size=5)

    results: list[Segment] = []
    for i, seg in enumerate(segments_gen):
        segment = Segment(index=i, start=seg.start, end=seg.end, text=seg.text)
        results.append(segment)
        on_segment(segment)

    return results
