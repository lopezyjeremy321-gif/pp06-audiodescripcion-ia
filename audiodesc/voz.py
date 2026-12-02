"""Voces de la audiodescripción, locales y sin costo por minuto.
- Inglés: voz "Microsoft Zira Desktop" de Windows (System.Speech). Sin descargas.
- Español: Piper es_MX-ald-medium (la misma de PP05).
Con un cliente se puede cambiar por una voz neuronal de pago; el resto del sistema no cambia."""
from __future__ import annotations

import json
import subprocess
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIPER = ROOT / "modelos" / "piper" / "es_MX-ald-medium.onnx"
VOZ_EN = "Microsoft Zira Desktop"
RITMO_ES = 0.85  # <1 = más rápido; la audiodescripción profesional suele ir algo más ágil que la lectura normal

_PS = r"""
Add-Type -AssemblyName System.Speech
$jobs = Get-Content -Raw -Encoding UTF8 $args[0] | ConvertFrom-Json
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SelectVoice('%s')
$s.Rate = 1
foreach ($j in $jobs) { $s.SetOutputToWaveFile($j.out); $s.Speak($j.text) }
$s.SetOutputToNull(); $s.Dispose()
"""


def segundos(path: Path) -> float:
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def recortar_silencio(path: Path):
    """Quita el silencio inicial y final que añaden los motores de voz (cuenta para que la frase quepa)."""
    tmp = path.with_suffix(".tmp.wav")
    filtro = "silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-af", filtro, "-ar", "48000", "-ac", "1", str(tmp)], check=True)
    tmp.replace(path)


def sintetizar_en(trabajos: list[tuple[str, Path]]):
    if not trabajos:
        return
    with tempfile.TemporaryDirectory() as d:
        lista = Path(d) / "jobs.json"
        lista.write_text(json.dumps([{"text": t, "out": str(p)} for t, p in trabajos], ensure_ascii=False), encoding="utf-8")
        script = Path(d) / "tts.ps1"
        script.write_text(_PS % VOZ_EN, encoding="utf-8-sig")
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), str(lista)], check=True,
                       capture_output=True)
    for _, p in trabajos:
        recortar_silencio(p)


_piper = None


def sintetizar_es(trabajos: list[tuple[str, Path]]):
    global _piper
    if not trabajos:
        return
    from piper import PiperVoice, SynthesisConfig
    if _piper is None:
        _piper = PiperVoice.load(str(PIPER))
    for texto, p in trabajos:
        with wave.open(str(p), "wb") as wf:
            _piper.synthesize_wav(texto, wf, syn_config=SynthesisConfig(length_scale=RITMO_ES))
        recortar_silencio(p)


def sintetizar(idioma: str, trabajos: list[tuple[str, Path]]):
    {"en": sintetizar_en, "es": sintetizar_es}[idioma](trabajos)
