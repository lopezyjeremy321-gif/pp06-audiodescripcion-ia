"""Verificación de la página del caso y del reproductor (site/ servido en 127.0.0.1:4381):
- axe-core (WCAG 2.2 AA + buenas prácticas) en EN y ES, claro y oscuro.
- Reproductor solo con teclado: Tab hasta las versiones, flechas para cambiar, el video cambia y conserva el momento.
- Lectura de descripciones: con la casilla marcada, la región aria-live recibe el texto de la descripción activa.
- Móvil sin scroll horizontal. Capturas en docs/capturas/.
Usa Edge (H.264/AAC); el Chromium de Playwright no reproduce MP4. Salida: verificacion/sitio.json"""
import functools
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PORT = 4381
TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]
BASE = f"http://127.0.0.1:{PORT}"


class Q(SimpleHTTPRequestHandler):
    """Servidor estático con rangos de bytes (como Vercel); sin ellos el navegador no puede saltar en el video."""
    def log_message(self, *a):
        pass

    def send_head(self):
        rng = self.headers.get("Range")
        path = Path(self.translate_path(self.path))
        if not rng or not path.is_file():
            return super().send_head()
        size = path.stat().st_size
        a, _, b = rng.replace("bytes=", "").partition("-")
        a, b = int(a), (int(b) if b else size - 1)
        f = path.open("rb")
        f.seek(a)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(path)))
        self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        self.send_header("Content-Length", str(b - a + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        self._resto = b - a + 1
        return f

    def copyfile(self, source, outputfile):
        n = getattr(self, "_resto", None)
        if n is None:
            return super().copyfile(source, outputfile)
        while n > 0:
            chunk = source.read(min(65536, n))
            if not chunk:
                break
            outputfile.write(chunk)
            n -= len(chunk)


class S(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        pass   # el navegador corta conexiones de video al saltar: no es un error


def teclado(pg) -> dict:
    """Llega a las versiones con Tab y cambia con la flecha; comprueba el cambio de fuente y que se conserva el momento."""
    pg.goto(BASE + "/")
    pg.wait_for_load_state("networkidle")
    pg.eval_on_selector("video", "v => new Promise(r => { v.muted = true; v.currentTime = 60; v.addEventListener('seeked', r, {once: true}); })")
    for _ in range(60):
        pg.keyboard.press("Tab")
        if pg.evaluate("document.activeElement && document.activeElement.name === 'version'"):
            break
    llego = pg.evaluate("document.activeElement && document.activeElement.name === 'version'")
    antes = pg.evaluate("document.activeElement.value")
    pg.keyboard.press("ArrowDown")
    pg.wait_for_function("() => document.querySelector('video').currentSrc.includes('ad_es')", timeout=15000)
    pg.wait_for_function("() => document.querySelector('video').readyState >= 1 && document.querySelector('video').currentTime > 0", timeout=15000)
    t1 = pg.evaluate("document.querySelector('video').currentTime")
    pg.keyboard.press("ArrowDown")   # extendida en inglés: el momento se traduce a la línea extendida
    pg.wait_for_function("() => document.querySelector('video').currentSrc.includes('ext_en')", timeout=15000)
    pg.wait_for_function("() => document.querySelector('video').readyState >= 1 && document.querySelector('video').currentTime > 0", timeout=15000)
    t2 = pg.evaluate("document.querySelector('video').currentTime")
    estado = pg.inner_text(".ahora")
    return {"llega_con_tab": llego, "version_inicial": antes, "segundo_tras_cambio_es": round(t1, 2), "segundo_en_extendida_en": round(t2, 2),
            "estado_anunciado": estado, "conserva_el_momento": abs(t1 - 60) < 0.6 and 59.5 < t2 < 70}


def lectura(pg) -> dict:
    pg.goto(BASE + "/es/")
    pg.wait_for_load_state("networkidle")
    pg.check("#leer")
    pg.eval_on_selector("video", "v => { v.muted = true; v.currentTime = 25.2; return v.play(); }")
    pg.wait_for_function("() => document.querySelector('.leida').textContent.length > 0", timeout=15000)
    texto = pg.inner_text(".leida")
    pg.eval_on_selector("video", "v => v.pause()")
    pistas = pg.evaluate("[...document.querySelector('video').textTracks].map(t => [t.kind, t.language, t.mode])")
    return {"texto_leido": texto, "pistas": pistas}


def main():
    srv = S(("127.0.0.1", PORT), functools.partial(Q, directory=str(SITE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    shots = ROOT / "docs" / "capturas"
    shots.mkdir(parents=True, exist_ok=True)
    out = {"axe": {}}
    axe = Axe()
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")
        for scheme in ("light", "dark"):
            ctx = b.new_context(color_scheme=scheme, viewport={"width": 1280, "height": 900})
            pg = ctx.new_page()
            for path in ("/", "/es/"):
                pg.goto(BASE + path)
                pg.wait_for_load_state("networkidle")
                pg.click(".trans summary")  # también con la transcripción abierta
                res = axe.run(pg, options={"runOnly": {"type": "tag", "values": TAGS}})
                v = res.response["violations"]
                out["axe"][f"{path} {scheme}"] = [{"id": x["id"], "n": len(x["nodes"]), "target": x["nodes"][0]["target"]} for x in v]
            name = "oscuro" if scheme == "dark" else "claro"
            pg.goto(BASE + "/")
            pg.wait_for_load_state("networkidle")
            pg.screenshot(path=str(shots / f"pagina-{name}.png"), full_page=(scheme == "light"))
            ctx.close()
        ctx = b.new_context(viewport={"width": 1280, "height": 900})
        pg = ctx.new_page()
        out["teclado"] = teclado(pg)
        out["lectura_de_descripciones"] = lectura(pg)
        ctx.close()
        m = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg = m.new_page()
        for path in ("/", "/es/"):
            pg.goto(BASE + path)
            out[f"movil_sin_scroll_horizontal {path}"] = pg.evaluate("document.documentElement.scrollWidth <= innerWidth")
        pg.screenshot(path=str(shots / "pagina-movil.png"))
        b.close()
    srv.shutdown()
    out["axe_total"] = sum(sum(x["n"] for x in v) for v in out["axe"].values())
    (ROOT / "verificacion" / "sitio.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
