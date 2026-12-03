"""SEO después del build: completa en cada página HTML de site/ lo que falte de
og:url, og:type, og:title, og:description, og:image, og:locale, twitter:card y datos estructurados JSON-LD
(WebPage + Organization y, si hay productos de Creem, Service con sus ofertas).
No cambia textos: solo añade etiquetas que faltan. Idempotente. Uso: import seo; seo.completar(ROOT)"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ORG = {"@type": "ProfessionalService", "name": "Jeiperd Solutions", "url": "https://jeiperd-servicios.vercel.app/", "founder": {"@type": "Person", "name": "Jeremy López"}}
MARCA = "seo-jsonld"
GOOGLE_VERIF = "google2cf860c57e9ffff8.html"
INDEXNOW_KEY = "82a7a7e989141bcb33c8e323d47e9f6c"  # gitleaks:allow (clave pública de IndexNow: se sirve en el sitio a propósito)
ANALYTICS = "/_vercel/insights/script.js"


def _meta(doc, clave):
    m = re.search(r'<meta\s+(?:name|property)="' + re.escape(clave) + r'"\s+content="([^"]*)"', doc, re.I) or \
        re.search(r'<meta\s+content="([^"]*)"\s+(?:name|property)="' + re.escape(clave) + r'"', doc, re.I)
    return html.unescape(m.group(1)) if m else None


def _canonical(doc):
    m = re.search(r'<link\s+rel="canonical"\s+href="([^"]+)"', doc, re.I) or re.search(r'<link\s+href="([^"]+)"\s+rel="canonical"', doc, re.I)
    return m.group(1) if m else None


def _host(site: Path):
    rb = site / "robots.txt"
    if rb.exists():
        m = re.search(r"Sitemap:\s*(https://[^/\s]+)", rb.read_text(encoding="utf-8"))
        if m:
            return m.group(1)
    return None


def _poner_meta(doc, clave, valor):
    v = html.escape(valor, quote=True)
    pat = re.compile(r'(<meta\s+(?:name|property)="' + re.escape(clave) + r'"\s+content=")[^"]*(")', re.I)
    if pat.search(doc):
        return pat.sub(lambda m: m.group(1) + v + m.group(2), doc, count=1)
    pat2 = re.compile(r'(<meta\s+content=")[^"]*("\s+(?:name|property)="' + re.escape(clave) + r'")', re.I)
    return pat2.sub(lambda m: m.group(1) + v + m.group(2), doc, count=1)


def completar(proyecto: Path) -> int:
    proyecto = Path(proyecto)
    site = proyecto / "site"
    host = _host(site)
    # verificación de Google Search Console (archivo de la cuenta de Jeremy; no lo borres o se pierde la verificación)
    (site / GOOGLE_VERIF).write_text(f"google-site-verification: {GOOGLE_VERIF}", encoding="utf-8")
    seo_dir = proyecto / "seo"
    if (seo_dir / "og.png").exists() and not (site / "og.png").exists():
        import shutil
        shutil.copy(seo_dir / "og.png", site / "og.png")
    textos = {}
    if (seo_dir / "textos.json").exists():
        textos = json.loads((seo_dir / "textos.json").read_text(encoding="utf-8"))
    links = []
    lj = proyecto / "negocio" / "creem-links.json"
    if lj.exists():
        links = json.loads(lj.read_text(encoding="utf-8"))
    sitemap = set()
    if (site / "sitemap.xml").exists():
        sitemap = {re.sub(r"^https://[^/]+", "", u) or "/" for u in re.findall(r"<loc>([^<]+)</loc>", (site / "sitemap.xml").read_text(encoding="utf-8"))}
    cambiadas = 0
    paginas = []
    for f in site.rglob("*.html"):
        doc = f.read_text(encoding="utf-8")
        if "</head>" not in doc or re.search(r'<meta\s+name="robots"\s+content="[^"]*noindex', doc, re.I):
            continue
        rel = f.relative_to(site).as_posix()
        ruta = "/" + (rel[:-len("index.html")] if rel.endswith("index.html") else rel)
        original = doc
        doc = re.sub(r'<script type="application/ld\+json" id="' + MARCA + r'">.*?</script>\n?', "", doc, flags=re.S)  # se regenera
        tx = textos.get(ruta)
        if tx and tx.get("canonical"):
            doc = re.sub(r'(<link\s+rel="canonical"\s+href=")[^"]+(")', lambda m: m.group(1) + tx["canonical"] + m.group(2), doc, count=1, flags=re.I)
            doc = _poner_meta(doc, "og:url", tx["canonical"])
        if tx:
            if tx.get("title"):
                doc = re.sub(r"<title>.*?</title>", lambda m: "<title>" + html.escape(tx["title"], quote=False) + "</title>", doc, count=1, flags=re.S | re.I)
                for k in ("og:title", "twitter:title"):
                    doc = _poner_meta(doc, k, tx["title"])
            if tx.get("description"):
                if not _meta(doc, "description"):
                    doc = doc.replace("</title>", f'</title>\n<meta name="description" content="{html.escape(tx["description"], quote=True)}">', 1)
                for k in ("description", "og:description", "twitter:description"):
                    doc = _poner_meta(doc, k, tx["description"])
        if not _meta(doc, "description") and ruta not in sitemap:
            # página auxiliar (muestra, formulario, panel) sin descripción y fuera del sitemap: que no compita en Google
            doc = doc.replace("</head>", '<meta name="robots" content="noindex, follow">\n</head>', 1)
            if doc != original:
                f.write_text(doc, encoding="utf-8")
                cambiadas += 1
            continue
        # enlace de vuelta al sitio central (ayuda a que Google descubra y relacione los sitios)
        if (host and "jeiperd-servicios" not in host and "jeiperd-servicios.vercel.app" not in doc
                and "</footer>" in doc and 'class="seo-red"' not in doc):
            es = (re.search(r'<html[^>]*\slang="([^"]+)"', doc, re.I) or [None, "en"])[1].startswith("es")
            enlace = (f'<p class="seo-red"><a href="{ORG["url"]}es/">Más servicios de Jeiperd Solutions</a></p>' if es
                      else f'<p class="seo-red"><a href="{ORG["url"]}">More services from Jeiperd Solutions</a></p>')
            i = doc.rfind("</footer>")
            doc = doc[:i] + enlace + doc[i:]
        canon = _canonical(doc)
        if not canon and host:
            canon = host + ruta
            doc = doc.replace("</head>", f'<link rel="canonical" href="{canon}">\n</head>', 1)
        url = canon or (host + ruta if host else None)
        titulo = (re.search(r"<title>(.*?)</title>", doc, re.S | re.I) or [None, ""])[1].strip()
        titulo = html.unescape(titulo)
        desc = _meta(doc, "description") or ""
        lang = (re.search(r'<html[^>]*\slang="([^"]+)"', doc, re.I) or [None, "en"])[1]
        es_articulo = "/blog/" in ruta
        nuevas = []
        if not _meta(doc, "og:title") and titulo:
            nuevas.append(("property", "og:title", titulo))
        if not _meta(doc, "og:description") and desc:
            nuevas.append(("property", "og:description", desc))
        if not _meta(doc, "og:url") and url:
            nuevas.append(("property", "og:url", url))
        if not _meta(doc, "og:type"):
            nuevas.append(("property", "og:type", "article" if es_articulo else "website"))
        if not _meta(doc, "og:locale"):
            nuevas.append(("property", "og:locale", "es_ES" if lang.startswith("es") else "en_US"))
        img = _meta(doc, "og:image")
        if not img and host and (site / "og.png").exists():
            img = host + "/og.png"
            nuevas.append(("property", "og:image", img))
        if not _meta(doc, "twitter:card"):
            nuevas.append(("name", "twitter:card", "summary_large_image" if img else "summary"))
        bloque = "".join(f'<meta {a}="{k}" content="{html.escape(v, quote=True)}">\n' for a, k, v in nuevas)
        if 'type="application/ld+json"' not in doc:
            grafo = [ORG | {"@id": ORG["url"] + "#org"},
                     {"@type": "BlogPosting" if es_articulo else "WebPage", "@id": (url or "") + "#pagina", "url": url, "name": titulo,
                      "description": desc, "inLanguage": lang, "publisher": {"@id": ORG["url"] + "#org"}}]
            if links and not es_articulo:
                grafo.append({"@type": "Service", "name": titulo.split("·")[0].split("|")[0].strip(), "description": desc,
                              "provider": {"@id": ORG["url"] + "#org"}, "url": url,
                              "offers": [{"@type": "Offer", "name": l["nombre"], "price": str(l["precio"]), "priceCurrency": "USD", "url": l["url"],
                                          **({"priceSpecification": {"@type": "UnitPriceSpecification", "price": str(l["precio"]), "priceCurrency": "USD",
                                                                     "unitCode": "MON"}} if l["tipo"] == "mensual" else {})} for l in links]})
            ld = json.dumps({"@context": "https://schema.org", "@graph": grafo}, ensure_ascii=False).replace("</", "<\\/")
            bloque += f'<script type="application/ld+json" id="{MARCA}">{ld}</script>\n'
        # Vercel Web Analytics: sin cookies ni datos personales (no en sitios que prometen «sin analítica hasta decidir»)
        if ANALYTICS not in doc and not (seo_dir / "sin-analytics").exists():
            bloque += f'<script defer src="{ANALYTICS}"></script>\n'
        if bloque:
            doc = doc.replace("</head>", bloque + "</head>", 1)
        if doc != original:
            f.write_text(doc, encoding="utf-8")
            cambiadas += 1
        if ruta in sitemap or ruta == "/":
            paginas.append((ruta, url, titulo, desc, lang))
    # IndexNow (Bing, Yandex, etc.; ChatGPT y Copilot buscan sobre el índice de Bing)
    (site / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY, encoding="utf-8")
    # llms.txt: resumen para asistentes de IA (si el sitio no trae uno propio)
    llms = site / "llms.txt"
    propio = llms.exists() and "generado por scripts/seo.py" not in llms.read_text(encoding="utf-8")
    if host and paginas and not propio:
        paginas.sort(key=lambda x: (x[0] != "/", x[0]))
        portada = next((p for p in paginas if p[0] == "/"), paginas[0])
        nombre = re.split(r"\s+[·|–—:]\s+", portada[2])[0] or host
        vistos, lineas = set(), []
        for ruta_p, u, t, d, l in paginas:
            if u in vistos:
                continue
            vistos.add(u)
            lineas.append(f"- [{t}]({u}): {d}")
        txt = (f"# {nombre}\n\n> {portada[3]}\n\n## Pages\n" + "\n".join(lineas) +
               f"\n\n## About\n- Built and operated by Jeiperd Solutions (Jeremy López, Dominican Republic). "
               f"All services and case studies: {ORG['url']}all-services/\n- Contact: jeremy@jeiperdservices.com\n"
               f"\n<!-- generado por scripts/seo.py -->\n")
        (site / "llms.txt").write_text(txt, encoding="utf-8")
    return cambiadas


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        print(p, completar(Path(p)))
