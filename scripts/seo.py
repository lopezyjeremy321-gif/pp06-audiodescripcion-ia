"""SEO después del build: completa en cada página HTML de site/ lo que falte de
og:url, og:type, og:title, og:description, og:image, og:locale, twitter:card y datos estructurados JSON-LD
(WebPage + Organization y, si hay productos de Creem, Service con sus ofertas).
No cambia textos: solo añade etiquetas que faltan. Idempotente. Uso: import seo; seo.completar(ROOT)"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ORG = {"@type": "ProfessionalService", "name": "Jeiperd Solutions", "url": "https://jeiperd-servicios.vercel.app/", "founder": {"@type": "Person", "name": "Jeremy López"},
       "email": "jeremy@jeiperdservices.com", "areaServed": ["US", "ES", "DO"], "availableLanguage": ["en", "es"],
       "sameAs": ["https://jeiperdsolutions.com/", "https://www.upwork.com/freelancers/~01bc45488b89bdf9de",
                  "https://contra.com/jeremy_lopez_fjmg9qks", "https://github.com/lopezyjeremy321-gif"]}
AUTOR = {"@type": "Person", "name": "Jeremy López", "url": "https://jeiperd-servicios.vercel.app/"}
BOTS_IA = ["OAI-SearchBot", "ChatGPT-User", "GPTBot", "PerplexityBot", "ClaudeBot", "Claude-SearchBot", "Bingbot", "Googlebot"]
MARCA = "seo-jsonld"
HOY = __import__("datetime").date.today().isoformat()
GOOGLE_VERIF = "google894f9d2bb0749bda.html"
INDEXNOW_KEY = "82a7a7e989141bcb33c8e323d47e9f6c"  # gitleaks:allow (clave pública de IndexNow: se sirve en el sitio a propósito)
ANALYTICS = "/_vercel/insights/script.js"
WHATSAPP = "https://wa.me/18094058523"  # WhatsApp RD de Jeremy (público en jeiperdsolutions.com); OK de Jeremy el 2026-12-03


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


def _pagina_404(site: Path):
    """404 propia y bilingüe (Vercel la sirve sola) si el sitio no trae una. Usa las hojas de estilo de la portada."""
    if (site / "404.html").exists() or not (site / "index.html").exists():
        return
    idx = (site / "index.html").read_text(encoding="utf-8")
    hojas = "".join(re.findall(r'<link rel="stylesheet"[^>]*>', idx))
    fuentes = "".join(re.findall(r'<link rel="preload"[^>]*as="font"[^>]*>', idx))
    icono = (re.search(r'<link rel="icon"[^>]*>', idx) or [""])[0] if re.search(r'<link rel="icon"[^>]*>', idx) else ""
    tema = "".join(t for t in re.findall(r'<script src="[^"]*theme[^"]*"[^>]*></script>', idx))
    es_home = "/es/" if (site / "es" / "index.html").exists() else "/"
    (site / "404.html").write_text(f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Página no encontrada · Page not found</title><meta name="robots" content="noindex">
{icono}{fuentes}{hojas}{tema}</head>
<body><main id="main" class="wrap">
<h1>Página no encontrada</h1>
<p>La dirección que buscas no existe o cambió. <a href="{es_home}">Ir al inicio</a> · <a href="{ORG['url']}es/todos-los-servicios/">Ver todos los servicios de Jeiperd Solutions</a></p>
<h2 lang="en">Page not found</h2>
<p lang="en">This address does not exist or has moved. <a href="/">Go to the home page</a> · <a href="{ORG['url']}all-services/">See all Jeiperd Solutions services</a></p>
</main></body></html>
""", encoding="utf-8")


def _privacidad(proyecto: Path, site: Path) -> str | None:
    """Política de privacidad breve y exacta (ES/EN) para sitios que no traen una. Devuelve la ruta o None.
    Solo es válida si el sitio no envía datos: se comprueba que ningún <form> tenga action y que el JS no haga fetch fuera."""
    portadas = [p for p in (site / "index.html", site / "es" / "index.html") if p.exists()]
    if not portadas or any(re.search(r"privac", p.read_text(encoding="utf-8"), re.I) for p in portadas):
        return None
    for p in site.rglob("*.html"):
        if re.search(r'<form[^>]*\saction="', p.read_text(encoding="utf-8")):
            return None
    for p in site.rglob("*.js"):
        if re.search(r"fetch\(\s*['\"]https?://", p.read_text(encoding="utf-8", errors="ignore")):
            return None
    analitica = not (proyecto / "seo" / "sin-analytics").exists()
    creem = (proyecto / "negocio" / "creem-links.json").exists()
    idx = portadas[0].read_text(encoding="utf-8")
    hojas = "".join(re.findall(r'<link rel="stylesheet"[^>]*>', idx))
    icono = (re.search(r'<link rel="icon"[^>]*>', idx) or [""])[0] if re.search(r'<link rel="icon"[^>]*>', idx) else ""
    tema = "".join(re.findall(r'<script src="[^"]*theme[^"]*"[^>]*></script>', idx))
    an_es = ("Medimos visitas con Vercel Web Analytics: no usa cookies ni guarda datos personales; solo cuenta páginas vistas, país y tipo de dispositivo de forma agregada."
             if analitica else "Este sitio no usa analítica.")
    an_en = ("We count visits with Vercel Web Analytics: it uses no cookies and stores no personal data, only aggregated page views, country and device type."
             if analitica else "This site uses no analytics.")
    pago_es = (" Si compras, el pago lo procesa Creem (comerciante registrado) con su propia política de privacidad." if creem else "")
    pago_en = (" If you buy, Creem (merchant of record) processes the payment under its own privacy policy." if creem else "")
    (site / "privacidad").mkdir(exist_ok=True)
    (site / "privacidad" / "index.html").write_text(f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Privacidad · Privacy</title><meta name="robots" content="noindex, follow">
{icono}{hojas}{tema}</head>
<body><main id="main" class="wrap">
<h1>Privacidad</h1>
<p>Este sitio no usa cookies. Las calculadoras y formularios funcionan en tu navegador y no envían lo que escribes. {an_es}{pago_es}</p>
<p>El sitio está alojado en Vercel, que guarda registros técnicos del servidor (como la dirección IP) por seguridad. Si nos escribes a <a href="mailto:jeremy@jeiperdservices.com">jeremy@jeiperdservices.com</a> o reservas una llamada, usamos tus datos solo para responderte y puedes pedir que los borremos en cualquier momento.</p>
<p>Responsable: Jeiperd Solutions (Jeremy López), República Dominicana. <a href="/">Volver al inicio</a></p>
<h2 lang="en">Privacy</h2>
<p lang="en">This site uses no cookies. Calculators and forms run in your browser and do not send what you type. {an_en}{pago_en}</p>
<p lang="en">The site is hosted on Vercel, which keeps technical server logs (such as IP address) for security. If you email <a href="mailto:jeremy@jeiperdservices.com">jeremy@jeiperdservices.com</a> or book a call, we use your details only to reply, and you can ask us to delete them at any time.</p>
<p lang="en">Controller: Jeiperd Solutions (Jeremy López), Dominican Republic. <a href="/">Back to home</a></p>
</main></body></html>
""", encoding="utf-8")
    return "/privacidad/"


def _terminos(proyecto: Path, site: Path) -> str | None:
    """Términos de uso breves (ES/EN) si el sitio no trae unos. Nota 123, punto 2. Revisar con Jeremy antes de cambiar el fondo."""
    portadas = [p for p in (site / "index.html", site / "es" / "index.html") if p.exists()]
    if not portadas:
        return None
    if (site / "terminos" / "index.html").exists():
        return "/terminos/"
    if any(re.search(r'href="[^"]*(terms|terminos|términos)', p.read_text(encoding="utf-8"), re.I) for p in portadas):
        return None
    creem = (proyecto / "negocio" / "creem-links.json").exists()
    idx = portadas[0].read_text(encoding="utf-8")
    hojas = "".join(re.findall(r'<link rel="stylesheet"[^>]*>', idx))
    icono = (re.search(r'<link rel="icon"[^>]*>', idx) or [""])[0] if re.search(r'<link rel="icon"[^>]*>', idx) else ""
    tema = "".join(re.findall(r'<script src="[^"]*theme[^"]*"[^>]*></script>', idx))
    pago_es = ("<li>Pagos: los procesa Creem como comerciante registrado. Al pagar se aplican también sus condiciones de compra y reembolso.</li>" if creem else "")
    pago_en = ("<li>Payments: Creem processes them as merchant of record. Its purchase and refund terms also apply when you pay.</li>" if creem else "")
    (site / "terminos").mkdir(exist_ok=True)
    (site / "terminos" / "index.html").write_text(f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Términos de uso · Terms of use</title><meta name="robots" content="noindex, follow">
{icono}{hojas}{tema}</head>
<body><main id="main" class="wrap">
<h1>Términos de uso</h1>
<ul>
<li>Este sitio lo opera Jeiperd Solutions (Jeremy López), República Dominicana.</li>
<li>Alcance y precio: los que dice cada página o la propuesta escrita que acordemos. Si no coinciden, manda la propuesta escrita.</li>
<li>Las demos y ejemplos usan datos ficticios y sirven para mostrar cómo funciona el servicio.</li>
<li>No prometemos posiciones en buscadores, ingresos ni cumplimiento de ninguna ley. Nada de este sitio es asesoría legal, fiscal ni financiera.</li>
{pago_es}
<li>El contenido es de Jeiperd Solutions salvo lo que se indica como de terceros. El código abierto lleva su propia licencia.</li>
<li>Dudas: <a href="mailto:jeremy@jeiperdservices.com">jeremy@jeiperdservices.com</a>. <a href="/">Volver al inicio</a></li>
</ul>
<h2 lang="en">Terms of use</h2>
<ul lang="en">
<li>This site is run by Jeiperd Solutions (Jeremy López), Dominican Republic.</li>
<li>Scope and price: as stated on each page or in the written proposal we agree on. If they differ, the written proposal wins.</li>
<li>Demos and examples use fictitious data and show how the service works.</li>
<li>We do not promise search rankings, revenue or compliance with any law. Nothing on this site is legal, tax or financial advice.</li>
{pago_en}
<li>Content belongs to Jeiperd Solutions unless marked as third-party. Open-source code carries its own license.</li>
<li>Questions: <a href="mailto:jeremy@jeiperdservices.com">jeremy@jeiperdservices.com</a>. <a href="/">Back to home</a></li>
</ul>
<p>Actualizado / Updated: {HOY}</p>
</main></body></html>
""", encoding="utf-8")
    return "/terminos/"


FAQ_CSS = """.seo-faq{margin-top:3rem}
.seo-faq details{margin:.6rem 0}
.seo-faq summary{cursor:pointer;font-weight:600}
.seo-faq details p{margin:.4rem 0 0}
.seo-act{font-size:.85em;opacity:.85}
"""


def _faq(doc: str, preguntas: list, es: bool) -> str:
    """Sección de preguntas frecuentes (pregunta en h3, respuesta en la primera línea) + FAQPage. Nota 121 y SEO-GEO-PLAN."""
    doc = re.sub(r"<!--seo-faq-->.*?<!--/seo-faq-->\n?", "", doc, flags=re.S)
    doc = re.sub(r'<details class="seo-q">.*?</details>\n?', "", doc, flags=re.S)
    doc = re.sub(r'<script type="application/ld\+json" id="seo-faq">.*?</script>\n?', "", doc, flags=re.S)
    if not preguntas:
        return doc
    cuerpo = "".join(f'<details class="seo-q"><summary>{html.escape(p["q"], quote=False)}</summary><p>{html.escape(p["a"], quote=False)}</p></details>\n'
                     for p in preguntas)
    m = re.search(r'<section[^>]*aria-labelledby="h-faq"[^>]*>.*?</section>', doc, re.S)
    if m:  # la página ya tiene su sección de preguntas: se añaden al final de sus <details>, con el mismo estilo
        sec = m.group(0)
        j = sec.rfind("</details>")
        j = j + len("</details>") if j >= 0 else sec.rfind("</section>")
        sec = sec[:j] + "\n" + cuerpo + sec[j:]
        doc = doc[:m.start()] + sec + doc[m.end():]
        bloque = sec
    else:
        seccion = (f'<!--seo-faq--><section class="seo-faq" aria-labelledby="seo-faq-t">\n'
                   f'<h2 id="seo-faq-t">{"Preguntas frecuentes" if es else "Frequently asked questions"}</h2>\n{cuerpo}</section><!--/seo-faq-->\n')
        if "</main>" in doc:
            i = doc.rfind("</main>")
        elif "<footer" in doc:
            i = doc.rfind("<footer")
        else:
            i = doc.rfind("</body>")
        doc = doc[:i] + seccion + doc[i:]
        bloque = seccion
    texto = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
    todas = [(texto(q), texto(a)) for q, a in re.findall(r"<summary>(.*?)</summary>\s*<p>(.*?)</p>", bloque, re.S)]
    ld = json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in todas]},
        ensure_ascii=False).replace("</", "<\\/")
    doc = doc.replace("</head>", f'<script type="application/ld+json" id="seo-faq">{ld}</script>\n</head>', 1)
    if 'href="/seo-faq.css"' not in doc:
        doc = doc.replace("</head>", '<link rel="stylesheet" href="/seo-faq.css">\n</head>', 1)
    return doc


def completar(proyecto: Path) -> int:
    proyecto = Path(proyecto)
    site = proyecto / "site"
    host = _host(site)
    # verificación de Google Search Console (archivo de la cuenta de Jeremy; no lo borres o se pierde la verificación)
    (site / GOOGLE_VERIF).write_text(f"google-site-verification: {GOOGLE_VERIF}", encoding="utf-8")
    _pagina_404(site)
    rb = site / "robots.txt"
    if rb.exists():
        t = rb.read_text(encoding="utf-8")
        faltan = [b for b in BOTS_IA if not re.search(r"^User-agent:\s*" + re.escape(b) + r"\s*$", t, re.M | re.I)]
        if faltan and not re.search(r"^Disallow:\s*/\s*$", t, re.M):
            extra = "".join(f"User-agent: {b}\nAllow: /\n\n" for b in faltan)
            m = re.search(r"^Sitemap:.*$", t, re.M)
            t = (t[:m.start()].rstrip() + "\n\n" + extra + t[m.start():]) if m else (t.rstrip() + "\n\n" + extra)
            rb.write_text(t, encoding="utf-8")
    ruta_priv = _privacidad(proyecto, site) or ("/privacidad/" if (site / "privacidad" / "index.html").exists()
                                               and "noindex, follow" in (site / "privacidad" / "index.html").read_text(encoding="utf-8")[:600] else None)
    ruta_term = _terminos(proyecto, site)
    seo_dir = proyecto / "seo"
    faqs = json.loads((seo_dir / "faq.json").read_text(encoding="utf-8")) if (seo_dir / "faq.json").exists() else {}
    # / y /es/ suelen ser copias de la página de servicio a la que apunta su canonical: esa página recibe las mismas preguntas
    _tx0 = json.loads((seo_dir / "textos.json").read_text(encoding="utf-8")) if (seo_dir / "textos.json").exists() else {}
    for _r in list(faqs):
        _f = site / _r.lstrip("/") / "index.html"
        if _f.exists():
            _c = (_tx0.get(_r) or {}).get("canonical") or _canonical(_f.read_text(encoding="utf-8")) or ""
            _p = re.sub(r"^https://[^/]+", "", _c) or "/"
            if _c and _p not in faqs:
                faqs[_p] = faqs[_r]
    (site / "seo-faq.css").write_text(FAQ_CSS, encoding="utf-8")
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
        if 'class="seo-red"' in doc and WHATSAPP not in doc:
            doc = re.sub(r'(<p class="seo-red">.*?)(</p>)', lambda m: m.group(1) + f' · <a href="{WHATSAPP}" rel="noopener">WhatsApp</a>' + m.group(2), doc, count=1, flags=re.S)
        if ruta_priv and 'class="seo-red"' in doc and f'href="{ruta_priv}"' not in doc:
            es_p = (re.search(r'<html[^>]*\slang="([^"]+)"', doc, re.I) or [None, "en"])[1].startswith("es")
            doc = re.sub(r'(<p class="seo-red">.*?)(</p>)', lambda m: m.group(1) + f' · <a href="{ruta_priv}">{"Privacidad" if es_p else "Privacy"}</a>' + m.group(2), doc, count=1, flags=re.S)
        es_d = (re.search(r'<html[^>]*\slang="([^"]+)"', doc, re.I) or [None, "en"])[1].startswith("es")
        if ruta_term and 'class="seo-red"' in doc and f'href="{ruta_term}"' not in doc:
            doc = re.sub(r'(<p class="seo-red">.*?)(</p>)', lambda m: m.group(1) + f' · <a href="{ruta_term}">{"Términos" if es_d else "Terms"}</a>' + m.group(2), doc, count=1, flags=re.S)
        # fecha de actualización y autor visibles (SEO-GEO-PLAN: señal de confianza para buscadores e IA)
        doc = re.sub(r'<p class="seo-act">.*?</p>', "", doc, flags=re.S)
        if "</footer>" in doc:
            act = (f'<p class="seo-act">Actualizado el {HOY} · Por Jeremy López, Jeiperd Solutions</p>' if es_d
                   else f'<p class="seo-act">Updated {HOY} · By Jeremy López, Jeiperd Solutions</p>')
            i = doc.rfind("</footer>")
            doc = doc[:i] + act + doc[i:]
            if 'href="/seo-faq.css"' not in doc:
                doc = doc.replace("</head>", '<link rel="stylesheet" href="/seo-faq.css">\n</head>', 1)
        doc = _faq(doc, faqs.get(ruta, []), es_d)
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
                      "description": desc, "inLanguage": lang, "publisher": {"@id": ORG["url"] + "#org"},
                      "author": AUTOR, "dateModified": HOY}]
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
