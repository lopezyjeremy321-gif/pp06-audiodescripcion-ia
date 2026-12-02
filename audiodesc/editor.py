"""Editor humano de audiodescripción (solo en esta computadora: 127.0.0.1:4380).
Línea de tiempo con diálogo, huecos y descripciones; cada descripción muestra el tiempo disponible, la duración real
de su voz en inglés y en español, y avisa si no cabe. Editar vuelve a medir la voz y anula la aprobación.
Uso: python -m audiodesc.editor [revisor]"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import expediente as E
from . import revision as R

ROOT = Path(__file__).resolve().parent.parent
UI = Path(__file__).resolve().parent / "editor_ui"
PORT = 4380
MAX_BODY = 20_000
VIDEO = E.REV / "clip_editor.mp4"
_lock = threading.Lock()
TIPOS = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".woff2": "font/woff2", ".wav": "audio/wav", ".mp4": "video/mp4", ".vtt": "text/vtt; charset=utf-8"}


def preparar_video():
    if not VIDEO.exists():
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(ROOT / "fuente" / "clip.mov"), "-vf", "scale=854:-2",
                        "-c:v", "libx264", "-crf", "26", "-preset", "veryfast", "-c:a", "aac", "-b:a", "128k",
                        "-movflags", "+faststart", str(VIDEO)], check=True)


def estado(review: dict) -> dict:
    for it in review["items"]:
        if it["kind"] == "desc":
            it["encaje"] = R.encaje(review, it)
    return {"review": review, "resumen": R.resumen(review)}


def make_handler(reviewer: str):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; media-src 'self'; frame-ancestors 'none'")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj):
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _file(self, f: Path):
            data = f.read_bytes()
            rng = self.headers.get("Range")
            m = re.match(r"bytes=(\d+)-(\d*)", rng or "")
            if m:   # el video necesita rangos para poder saltar a un momento
                a = int(m.group(1))
                b = int(m.group(2)) if m.group(2) else len(data) - 1
                part = data[a:b + 1]
                self.send_response(206)
                self.send_header("Content-Type", TIPOS.get(f.suffix, "application/octet-stream"))
                self.send_header("Content-Range", f"bytes {a}-{a + len(part) - 1}/{len(data)}")
                self.send_header("Content-Length", str(len(part)))
                self.send_header("Accept-Ranges", "bytes")
                self.end_headers()
                self.wfile.write(part)
                return
            self._send(200, data, TIPOS.get(f.suffix, "application/octet-stream"), {"Accept-Ranges": "bytes"})

        def do_GET(self):
            p = self.path.split("?")[0]
            if p == "/api/review":
                with _lock:
                    r = E.cargar()
                out = estado(r)
                out["reviewer"] = reviewer
                return self._json(200, out)
            if p == "/video.mp4":
                return self._file(VIDEO)
            m = re.fullmatch(r"/voz/(en|es)/(\d{1,3})\.wav", p)
            if m:
                f = E.wav(m.group(1), int(m.group(2)))
                return self._file(f) if f.is_file() else self._send(404, b"no", "text/plain")
            name = "index.html" if p == "/" else p.lstrip("/")
            f = (UI / name).resolve()
            if UI.resolve() not in f.parents or not f.is_file():
                return self._send(404, b"no", "text/plain")
            return self._send(200, f.read_bytes(), TIPOS.get(f.suffix, "application/octet-stream"))

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(min(n, MAX_BODY + 1))
            if self.headers.get("X-Revision") != "1" or n > MAX_BODY:
                return self._json(403, {"error": "petición no permitida"})
            try:
                data = json.loads(body or b"{}")
                with _lock:
                    r = E.cargar()
                    if self.path == "/api/tiempo":
                        R.sumar_tiempo(r, reviewer, data.get("s", 0))
                        E.guardar(r)
                        return self._json(200, {"ok": True})
                    m = re.fullmatch(r"/api/item/(\d+)", self.path)
                    if not m:
                        return self._json(404, {"error": "ruta"})
                    aprobar = data.pop("approved", None)
                    it = R.apply_change(r, int(m.group(1)), data, reviewer)
                    E.medir_pendientes(r)          # vuelve a sintetizar y medir lo editado
                    if aprobar is not None:
                        it = R.apply_change(r, it["i"], {"approved": aprobar}, reviewer)
                    E.guardar(r)
                    out = estado(r)
                return self._json(200, {"item": it, "resumen": out["resumen"], "items": out["review"]["items"]})
            except (KeyError, ValueError) as e:
                return self._json(400, {"error": str(e)})

    return H


def main(reviewer: str):
    preparar_video()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), make_handler(reviewer))
    print(f"Editor de audiodescripción en http://127.0.0.1:{PORT}  (revisor: {reviewer}; Ctrl+C para cerrar)")
    srv.serve_forever()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "Jeremy")
