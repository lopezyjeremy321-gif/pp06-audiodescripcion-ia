"""Reconocimiento de voz con faster-whisper ("small", local) y marcas de tiempo por palabra."""
from __future__ import annotations

import subprocess
from functools import lru_cache
from pathlib import Path

MODELOS = Path(__file__).resolve().parent.parent / "modelos"


@lru_cache(maxsize=1)
def modelo(tam: str = "small"):
    from faster_whisper import WhisperModel
    return WhisperModel(tam, device="cpu", compute_type="int8", download_root=str(MODELOS))


def cargar_audio(path: Path):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def transcribir(audio: Path, idioma: str) -> list[dict]:
    segs, _ = modelo().transcribe(cargar_audio(audio), language=idioma, word_timestamps=True, vad_filter=True, beam_size=5,
                                  condition_on_previous_text=False)
    return [{"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip(),
             "words": [{"w": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3), "p": round(w.probability, 3)}
                       for w in (s.words or [])]} for s in segs]
