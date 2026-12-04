"""SEO después del build: completa en cada página HTML de site/ lo que falte de
og:url, og:type, og:title, og:description, og:image, og:locale, twitter:card y datos estructurados JSON-LD
(WebPage + Organization y, si hay productos de Creem, Service con sus ofertas).
No cambia textos: solo añade etiquetas que faltan. Idempotente. Uso: import seo; seo.completar(ROOT)"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

def _cargar_negocio() -> dict:
    """NAP del negocio (nota 128): una sola fuente, D:\\ClaudeBrain\\proyectos\\_negocio.json; <repo>/negocio/nap.json puede sobrescribirlo.
    Lo vacío no se publica: nada de teléfono ni dirección inventados."""
    datos = {}
    aqui = Path(__file__).resolve()
    for c in (aqui.parent / "_negocio.json", aqui.parents[2] / "_negocio.json" if len(aqui.parents) > 2 else None,
              aqui.parents[1] / "negocio" / "nap.json" if len(aqui.parents) > 1 else None):
        if c and c.exists():
            try:
                datos |= {k: v for k, v in json.loads(c.read_text(encoding="utf-8")).items() if v not in ("", [], {}, None)}
            except Exception:  # noqa: BLE001
                pass
    return datos


NEGOCIO = _cargar_negocio()


def _cargar_centro() -> dict:
    """_centro_servicios.json (PLAN-POSICIONAR-SERVICIOS-SIN-DOMINIO): servicio → página del centro, repos y texto con precio."""
    aqui = Path(__file__).resolve()
    for c in (aqui.parent / "_centro_servicios.json", aqui.parents[2] / "_centro_servicios.json" if len(aqui.parents) > 2 else None):
        if c and c.exists():
            try:
                return json.loads(c.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                return {}
    return {}


CENTRO = _cargar_centro()
CONTRATAR_CSS = """.seo-contratar{margin:2.5rem 0 1.5rem;padding:1rem 1.25rem;border:1px solid currentColor;border-radius:.5rem}
.seo-contratar p{margin:0}
.seo-contratar a{font-weight:600}
"""


def _contratar(doc: str, repo: str, host: str, es: bool) -> str:
    """Bloque visible «contratar este servicio» antes del pie, que lleva a la página del servicio en el centro.
    Las webs que no son de un servicio del centro solo cambian el enlace del pie al directorio de todos los servicios.
    Sin canonical cruzado: cada web conserva su URL."""
    doc = re.sub(r'<div class="seo-contratar">.*?</div>\n?', "", doc, flags=re.S)
    centro = (CENTRO.get("centro") or "").rstrip("/")
    if not centro or (host and centro.split("//")[-1] in host):
        return doc
    lang = "es" if es else "en"
    dire = (CENTRO.get("directorio") or {}).get(lang)
    if dire:
        txt = "Todos los servicios de Jeiperd Solutions" if es else "All services from Jeiperd Solutions"
        doc = re.sub(r'(<p class="seo-red"><a href=")[^"]*(">)[^<]*(</a>)', lambda m: m.group(1) + centro + dire + m.group(2) + txt + m.group(3),
                     doc, count=1)
    serv = next((s for s in (CENTRO.get("servicios") or {}).values() if repo in s.get("repos", [])), None)
    if serv and serv.get(lang) and (serv.get("texto") or {}).get(lang) and "<footer" in doc:
        enlace = "Contratar este servicio" if es else "Hire this service"
        bloque = (f'<div class="seo-contratar"><p>{html.escape(serv["texto"][lang], quote=False)}. '
                  f'<a href="{centro}{serv[lang]}">{enlace}</a></p></div>\n')
        # dentro del <footer> (al principio), para que quede en un landmark (axe: region) y se vea justo antes del pie
        i = doc.rfind("<footer")
        j = doc.find(">", i) + 1
        doc = doc[:j] + "\n" + bloque + doc[j:]
    return doc
HUB = NEGOCIO.get("url_servicios") or "https://jeiperd-servicios.vercel.app/"  # sitio central con todos los servicios (enlaces del pie, 404, llms.txt)


def _org() -> dict:
    n = NEGOCIO
    url = n.get("url_principal") or "https://jeiperdsolutions.com/"
    org = {"@type": "ProfessionalService", "@id": url + "#org", "name": n.get("nombre") or "Jeiperd Solutions", "url": url,
           "email": n.get("email") or "jeremy@jeiperdservices.com",
           "founder": {"@type": "Person", "name": n.get("fundador") or "Jeremy López"},
           "availableLanguage": n.get("idiomas") or ["en", "es"]}
    logo = n.get("logo")
    if logo and logo.startswith("https://jeiperdsolutions.com/"):
        # el logo de la web principal solo se publica si el archivo existe en jeiperd-web (hoy da 404)
        raiz = Path(__file__).resolve().parents[2] / "jeiperd-web" if len(Path(__file__).resolve().parents) > 2 else None
        if not any(r and (r / logo.split("jeiperdsolutions.com/", 1)[1]).exists()
                   for r in (raiz, Path(__file__).resolve().parent / "jeiperd-web")):
            logo = None
    if logo:
        org["logo"] = logo
    if n.get("telefono"):
        org["telephone"] = n["telefono"]
    d = n.get("direccion") or {}
    dire = {k2: d[k1] for k1, k2 in (("calle", "streetAddress"), ("ciudad", "addressLocality"), ("region", "addressRegion"),
                                     ("cp", "postalCode"), ("pais", "addressCountry")) if d.get(k1)}
    if dire:
        org["address"] = {"@type": "PostalAddress"} | dire
    if n.get("zona_servicio"):
        org["areaServed"] = n["zona_servicio"]
    if n.get("same_as"):
        org["sameAs"] = n["same_as"]
    return org


ORG = _org()
ORG_ID = {"@id": ORG["@id"]}
NEGOCIO_TIPOS = re.compile(r'"@type"\s*:\s*"(Organization|ProfessionalService|LocalBusiness|Corporation|[A-Za-z]*Business)"')


def _enlazar_org(doc: str) -> str:
    """En el JSON-LD propio de la página: provider/publisher → @id del negocio cuando falta."""
    def nodo(x):
        if isinstance(x, list):
            return [nodo(i) for i in x]
        if not isinstance(x, dict):
            return x
        x = {k: nodo(v) for k, v in x.items()}
        tipo = x.get("@type")
        tipos = tipo if isinstance(tipo, list) else [tipo]
        if any(t in ("Service", "Offer") for t in tipos) and "provider" not in x and "seller" not in x:
            x["provider" if "Service" in tipos else "seller"] = ORG_ID
        if any(t in ("SoftwareSourceCode", "TechArticle", "WebPage", "BlogPosting", "Article", "CreativeWork", "WebSite") for t in tipos) and "publisher" not in x:
            x["publisher"] = ORG_ID
        return x

    def cambia(m):
        if m.group(1) in ("seo-faq", "seo-breadcrumb", MARCA):
            return m.group(0)
        try:
            d = json.loads(m.group(2))
        except Exception:  # noqa: BLE001
            return m.group(0)
        n = json.dumps(nodo(d), ensure_ascii=False).replace("</", "<\\/")
        return m.group(0).replace(m.group(2), n)

    return re.sub(r'<script type="application/ld\+json"(?: id="([^"]*)")?>(.*?)</script>', cambia, doc, flags=re.S)


AUTOR = {"@type": "Person", "name": NEGOCIO.get("fundador") or "Jeremy López", "url": HUB}
BOTS_IA = ["OAI-SearchBot", "ChatGPT-User", "GPTBot", "PerplexityBot", "ClaudeBot", "Claude-SearchBot", "Bingbot", "Googlebot",
           "Google-Extended", "Applebot", "Applebot-Extended"]
# Content Signals (contentsignals.org): se permite buscar, citar y entrenar, coherente con dejar pasar a GPTBot y Google-Extended (notas 122 y 130)
CONTENT_SIGNAL = "Content-Signal: search=yes, ai-input=yes, ai-train=yes"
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
<p>La dirección que buscas no existe o cambió. <a href="{es_home}">Ir al inicio</a> · <a href="{HUB}es/todos-los-servicios/">Ver todos los servicios de Jeiperd Solutions</a></p>
<h2 lang="en">Page not found</h2>
<p lang="en">This address does not exist or has moved. <a href="/">Go to the home page</a> · <a href="{HUB}all-services/">See all Jeiperd Solutions services</a></p>
</main></body></html>
""", encoding="utf-8")


def _privacidad(proyecto: Path, site: Path) -> str | None:
    """Política de privacidad breve y exacta (ES/EN) para sitios que no traen una. Devuelve la ruta o None.
    Solo es válida si el sitio no envía datos: se comprueba que ningún <form> tenga action y que el JS no haga fetch fuera."""
    portadas = [p for p in (site / "index.html", site / "es" / "index.html") if p.exists()]
    if not portadas:
        return None
    # si la portada ya enlaza una privacidad propia que existe, no se toca; si enlaza /privacidad/ y no existe, se crea
    for p in portadas:
        for href in re.findall(r'href="([^"#?]*privac[^"#?]*)"', p.read_text(encoding="utf-8"), re.I):
            if href.startswith("http") or (site / href.lstrip("/")).exists() or (site / href.lstrip("/") / "index.html").exists():
                return None
    if (site / "privacidad" / "index.html").exists() and "Privacidad · Privacy" not in (site / "privacidad" / "index.html").read_text(encoding="utf-8"):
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


TERMINOS_ES = [
    ("Quién opera este sitio", "Jeiperd Solutions, de Jeremy López, en la República Dominicana. Al usar el sitio o contratar un servicio aceptas estos términos."),
    ("Servicios y alcance", "Cada servicio incluye lo que dice su página. Antes de empezar se acuerda una propuesta escrita con el alcance, el plazo y el precio. Si la página y la propuesta no coinciden, vale la propuesta."),
    ("Precios y pagos", "Los precios están en dólares estadounidenses y son de partida. Los pagos en línea los procesa Creem como comerciante registrado; también se aplican sus condiciones de compra. Cuando un servicio pide depósito, el resto se paga a la entrega."),
    ("Cancelación y reembolsos", "Si cancelas antes de que empiece el trabajo, se devuelve lo pagado menos las comisiones del procesador de pago. Una vez empezado, se cobra el trabajo hecho hasta ese día. Los planes mensuales se cancelan con 30 días de aviso y no se reembolsan los meses ya cursados."),
    ("Lo que necesitamos de ti", "Información correcta, los accesos acordados a tiempo y, para revisiones de seguridad, la autorización escrita del dueño de cada dominio o sistema. Los retrasos en esos puntos mueven los plazos."),
    ("Propiedad de lo entregado", "Al pagar por completo, los entregables hechos para ti pasan a ser tuyos. Las herramientas, plantillas y métodos propios de Jeiperd Solutions siguen siendo suyos, y el código abierto mantiene su licencia."),
    ("Confidencialidad", "Tus documentos y datos se usan solo para el trabajo acordado, no se publican ni se guardan en repositorios públicos, y se borran a los 30 días de terminar salvo que pidas otra cosa por escrito."),
    ("Sin promesa de resultados", "No prometemos posiciones en buscadores, ingresos, ausencia total de fallos ni cumplimiento de ninguna ley. Nada de este sitio es asesoría legal, fiscal ni financiera. Las demos usan datos ficticios."),
    ("Límite de responsabilidad", "En la medida que lo permita la ley, la responsabilidad total por un servicio se limita a lo que pagaste por él en los 3 meses anteriores al reclamo, y no cubre daños indirectos como pérdida de ventas o de datos."),
    ("Enlaces de terceros", "Los enlaces a otros sitios se dan como referencia. Esos sitios tienen sus propias condiciones y no los controlamos."),
    ("Ley aplicable y cambios", "Estos términos se rigen por las leyes de la República Dominicana. Pueden actualizarse; la fecha de abajo indica la última versión, y los trabajos ya acordados siguen con los términos vigentes al firmar."),
]
TERMINOS_EN = [
    ("Who runs this site", "Jeiperd Solutions, run by Jeremy López in the Dominican Republic. By using the site or hiring a service you accept these terms."),
    ("Services and scope", "Each service includes what its page says. Before work starts we agree on a written proposal with scope, timeline and price. If the page and the proposal differ, the proposal wins."),
    ("Prices and payment", "Prices are in US dollars and are starting prices. Online payments are processed by Creem as merchant of record, and its purchase terms also apply. When a service asks for a deposit, the balance is due on delivery."),
    ("Cancellation and refunds", "If you cancel before work starts, you get back what you paid minus payment processor fees. Once work has started, the work done up to that day is charged. Monthly plans cancel with 30 days' notice; months already started are not refunded."),
    ("What we need from you", "Accurate information, the agreed access on time and, for security reviews, written authorization from the owner of each domain or system. Delays on these move the timeline."),
    ("Ownership of deliverables", "Once paid in full, the deliverables made for you are yours. Jeiperd Solutions keeps its own tools, templates and methods, and open-source code keeps its license."),
    ("Confidentiality", "Your documents and data are used only for the agreed work, are never published or kept in public repositories, and are deleted 30 days after the work ends unless you ask otherwise in writing."),
    ("No promised results", "We do not promise search rankings, revenue, error-free systems or compliance with any law. Nothing on this site is legal, tax or financial advice. Demos use fictitious data."),
    ("Limitation of liability", "To the extent the law allows, total liability for a service is limited to what you paid for it in the 3 months before the claim, and excludes indirect damages such as lost sales or data."),
    ("Third-party links", "Links to other sites are for reference. Those sites have their own terms and we do not control them."),
    ("Governing law and changes", "These terms are governed by the laws of the Dominican Republic. They may be updated; the date below shows the latest version, and work already agreed keeps the terms in force when it was signed."),
]


def _terminos(proyecto: Path, site: Path) -> str | None:
    """Términos de uso (ES/EN) con las cláusulas habituales de una empresa de servicios. Nota 123, punto 2.
    Se regeneran si el archivo lo creó este script; si el sitio trae unos propios, no se tocan."""
    portadas = [p for p in (site / "index.html", site / "es" / "index.html") if p.exists()]
    if not portadas:
        return None
    destino = site / "terminos" / "index.html"
    if destino.exists() and "Términos de uso · Terms of use" not in destino.read_text(encoding="utf-8"):
        return "/terminos/"
    if not destino.exists() and any(re.search(r'href="(?!/terminos/")[^"]*(terms|terminos|términos)', p.read_text(encoding="utf-8"), re.I) for p in portadas):
        return None
    idx = portadas[0].read_text(encoding="utf-8")
    hojas = "".join(re.findall(r'<link rel="stylesheet"[^>]*>', idx))
    m_ic = re.search(r'<link rel="icon"[^>]*>', idx)
    icono = m_ic.group(0) if m_ic else ""
    tema = "".join(re.findall(r'<script src="[^"]*theme[^"]*"[^>]*></script>', idx))
    bloque = lambda filas, h: "".join(f"<{h}>{html.escape(t)}</{h}>\n<p>{html.escape(x)}</p>\n" for t, x in filas)
    contacto_es = '<p>Dudas: <a href="mailto:jeremy@jeiperdservices.com">jeremy@jeiperdservices.com</a>. <a href="/">Volver al inicio</a></p>'
    contacto_en = '<p>Questions: <a href="mailto:jeremy@jeiperdservices.com">jeremy@jeiperdservices.com</a>. <a href="/">Back to home</a></p>'
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Términos de uso · Terms of use</title><meta name="robots" content="noindex, follow">
{icono}{hojas}{tema}</head>
<body><main id="main" class="wrap">
<h1>Términos de uso</h1>
{bloque(TERMINOS_ES, "h2")}{contacto_es}
<section lang="en" aria-labelledby="t-en">
<h2 id="t-en">Terms of use</h2>
{bloque(TERMINOS_EN, "h3")}{contacto_en}
</section>
<p>Actualizado / Updated: {HOY}</p>
</main></body></html>
""", encoding="utf-8")
    return "/terminos/"


def _sitemap_lastmod(site: Path):
    """Añade <lastmod> (fecha del build) a cada <url> del sitemap que no lo tenga. Nota 122 / prompt F."""
    sm = site / "sitemap.xml"
    if not sm.exists():
        return
    t = sm.read_text(encoding="utf-8")
    n = re.sub(r"(<url>\s*<loc>[^<]+</loc>)(?!\s*<lastmod>)", lambda m: m.group(1) + f"<lastmod>{HOY}</lastmod>", t)
    if n != t:
        sm.write_text(n, encoding="utf-8")


def _breadcrumb(doc: str, ruta: str, url: str | None, host: str | None, titulo: str, es: bool) -> str:
    """BreadcrumbList (inicio del idioma → página). Se regenera en cada build; no se pone en las portadas."""
    doc = re.sub(r'<script type="application/ld\+json" id="seo-breadcrumb">.*?</script>\n?', "", doc, flags=re.S)
    inicio = "/es/" if ruta.startswith("/es/") else "/"
    if not host or not url or ruta in ("/", "/es/") or re.sub(r"^https://[^/]+", "", url) in ("/", "/es/"):
        return doc
    nombre = re.split(r"\s+[|·–—]\s+", titulo)[0].strip() or titulo
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Inicio" if es else "Home", "item": host + inicio},
        {"@type": "ListItem", "position": 2, "name": nombre, "item": url}]}
    s = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
    return doc.replace("</head>", f'<script type="application/ld+json" id="seo-breadcrumb">{s}</script>\n</head>', 1)


class _AMarkdown(__import__("html.parser").parser.HTMLParser):
    """HTML → Markdown sencillo para «Markdown for Agents» (isitagentready, nota 122). Solo el contenido de <main> (o <body>)."""
    SALTA = {"script", "style", "noscript", "svg", "template", "head", "button", "form", "select", "textarea", "nav"}

    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base, self.out, self.salta, self.href, self.lista = base, [], 0, [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in self.SALTA or a.get("hidden") is not None or a.get("aria-hidden") == "true":
            self.salta += 1 if tag not in ("img", "br", "input") else 0
            return
        if self.salta:
            return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.out.append("\n\n" + "#" * int(tag[1]) + " ")
        elif tag in ("p", "div", "section", "article", "header", "footer", "table", "figure", "blockquote", "dl"):
            self.out.append("\n\n")
        elif tag in ("ul", "ol"):
            self.lista += 1
            self.out.append("\n")
        elif tag == "li":
            self.out.append("\n" + "  " * max(self.lista - 1, 0) + "- ")
        elif tag == "tr":
            self.out.append("\n| ")
        elif tag in ("td", "th"):
            pass
        elif tag == "br":
            self.out.append("  \n")
        elif tag == "summary":
            self.out.append("\n\n### ")
        elif tag == "details":
            self.out.append("\n")
        elif tag in ("strong", "b"):
            self.out.append("**")
        elif tag in ("em", "i"):
            self.out.append("*")
        elif tag == "code":
            self.out.append("`")
        elif tag == "a":
            href = a.get("href") or ""
            if href.startswith("/"):
                href = self.base + href
            self.href.append(href)
            self.out.append("[")
        elif tag == "img" and a.get("alt"):
            self.out.append(f"![{a['alt']}]")

    def handle_endtag(self, tag):
        if tag in self.SALTA:
            self.salta = max(self.salta - 1, 0)
            return
        if self.salta:
            return
        if tag in ("strong", "b"):
            self.out.append("**")
        elif tag in ("em", "i"):
            self.out.append("*")
        elif tag == "code":
            self.out.append("`")
        elif tag in ("td", "th"):
            self.out.append(" | ")
        elif tag in ("ul", "ol"):
            self.lista = max(self.lista - 1, 0)
            self.out.append("\n")
        elif tag == "summary":
            self.out.append("\n\n")
        elif tag == "a" and self.href:
            h = self.href.pop()
            self.out.append(f"]({h})" if h and not h.startswith(("javascript:", "#")) else "]")
        elif tag in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "table", "blockquote"):
            self.out.append("\n")

    def handle_data(self, data):
        if not self.salta:
            self.out.append(re.sub(r"\s+", " ", data))


def _markdown(doc: str, url: str, host: str, titulo: str, desc: str, lang: str) -> str:
    cuerpo = re.search(r"<main\b.*?</main>", doc, re.S | re.I) or re.search(r"<body\b.*?</body>", doc, re.S | re.I)
    p = _AMarkdown(host or "")
    p.feed(cuerpo.group(0) if cuerpo else doc)
    md = "".join(p.out)
    md = re.sub(r"\[\s*\]\([^)]*\)", "", md)
    md = re.sub(r"\[([^\]\[]*)\](?!\()", r"\1", md)
    md = re.sub(r"[ \t]+\n", "\n", md)
    md = re.sub(r"\n{3,}", "\n\n", md).strip()
    esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')
    return (f'---\ntitle: "{esc(titulo)}"\ndescription: "{esc(desc)}"\nurl: "{url}"\nlang: "{lang}"\nupdated: "{HOY}"\n---\n\n' + md + "\n")


MD_HAS = [[{"type": "header", "key": "accept", "value": "text/markdown"}],
          [{"type": "header", "key": "accept", "value": ".*text/markdown.*"}]]


def _vercel_agentes(site: Path) -> bool:
    """Markdown for Agents (Accept: text/markdown → index.md) y cabecera Link en la portada (isitagentready, modo Content Site).
    Vercel aplica los rewrites después de buscar el archivo, así que para «/» hace falta `routes` (antes de handle:filesystem).
    Convierte headers/redirects simples a routes; si hay algo que no sabe convertir, no toca el archivo y devuelve False."""
    vj = site / "vercel.json"
    if not vj.exists() or not (site / "index.md").exists():
        return False
    cfg = json.loads(vj.read_text(encoding="utf-8"))
    if "routes" in cfg:
        return any(r.get("dest", "").endswith("index.md") for r in cfg["routes"])
    if set(cfg) - {"headers", "redirects", "cleanUrls", "$schema"} or cfg.get("cleanUrls"):
        return False
    simple = re.compile(r"^/[A-Za-z0-9_\-./]*(\(\.\*\))?$")
    rutas = []
    for h in cfg.get("headers", []):
        if not simple.match(h["source"]):
            return False
        rutas.append({"src": h["source"], "headers": {x["key"]: x["value"] for x in h["headers"]}, "continue": True})
    link = ('</llms.txt>; rel="describedby"; type="text/plain", </sitemap.xml>; rel="sitemap"; type="application/xml", '
            '</index.md>; rel="alternate"; type="text/markdown"')
    rutas.append({"src": "/", "headers": {"Link": link}, "continue": True})
    for r in cfg.get("redirects", []):
        if not simple.match(r["source"]) or "(" in r["source"]:
            return False
        rutas.append({"src": r["source"] + "/?", "status": 308 if r.get("permanent", True) else 307, "headers": {"Location": r["destination"]}})
    for has in MD_HAS:
        rutas.append({"src": "/(.*/)?", "has": has, "dest": "/$1index.md",
                      "headers": {"Content-Type": "text/markdown; charset=utf-8", "Vary": "Accept", "X-Robots-Tag": "noindex"}})
    rutas.append({"src": "/(.*)\\.md", "headers": {"Content-Type": "text/markdown; charset=utf-8", "X-Robots-Tag": "noindex"}, "continue": True})
    rutas.append({"handle": "filesystem"})
    vj.write_text(json.dumps({"routes": rutas}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return True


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


def _entidad(seo_dir: Path):
    """seo/entidad.json: un nodo JSON-LD, una lista de nodos, o {"nodos": [...], "rutas": ["/", "/es/", ...]}.
    Tipos admitidos: Service, SoftwareSourceCode, TechArticle. Se añaden al @graph de esas rutas (por defecto / y /es/)
    con provider (Service) o publisher (los demás) apuntando al negocio. Un nodo de otro tipo se ignora."""
    f = seo_dir / "entidad.json"
    if not f.exists():
        return [], set()
    d = json.loads(f.read_text(encoding="utf-8"))
    rutas = ["/", "/es/"]
    if isinstance(d, dict) and ("nodos" in d or "rutas" in d):
        rutas = d.get("rutas") or rutas
        d = d.get("nodos") or []
    nodos = []
    for n in d if isinstance(d, list) else [d]:
        if not isinstance(n, dict) or n.get("@type") not in ("Service", "SoftwareSourceCode", "TechArticle"):
            continue
        n = {k: v for k, v in n.items() if k != "@context"}
        n.setdefault("provider" if n["@type"] == "Service" else "publisher", ORG_ID)
        nodos.append(n)
    return nodos, set(rutas)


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
        if "Content-Signal:" not in t:
            t = re.sub(r"^(User-agent:\s*\*\s*)$", lambda m: m.group(1) + "\n" + CONTENT_SIGNAL, t, count=1, flags=re.M)
        if not re.search(r"^Sitemap:", t, re.M) and host:
            t = t.rstrip() + f"\n\nSitemap: {host}/sitemap.xml\n"
        rb.write_text(t, encoding="utf-8")
    _sitemap_lastmod(site)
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
    (site / "seo-faq.css").write_text(FAQ_CSS + CONTRATAR_CSS, encoding="utf-8")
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
    entidad, rutas_ent = _entidad(seo_dir)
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
            enlace = (f'<p class="seo-red"><a href="{HUB}es/">Más servicios de Jeiperd Solutions</a></p>' if es
                      else f'<p class="seo-red"><a href="{HUB}">More services from Jeiperd Solutions</a></p>')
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
        doc = _contratar(doc, proyecto.resolve().name, host or "", es_d)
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
        doc = _enlazar_org(doc)
        propio = re.sub(r'<script type="application/ld\+json" id="(seo-faq|seo-breadcrumb)">.*?</script>', "", doc, flags=re.S)
        extra = entidad if ruta in rutas_ent else []
        if 'type="application/ld+json"' not in propio:
            grafo = [ORG,
                     {"@type": "BlogPosting" if es_articulo else "WebPage", "@id": (url or "") + "#pagina", "url": url, "name": titulo,
                      "description": desc, "inLanguage": lang, "publisher": ORG_ID,
                      "author": AUTOR, "dateModified": HOY}]
            if links and not es_articulo:
                grafo.append({"@type": "Service", "name": titulo.split("·")[0].split("|")[0].strip(), "description": desc,
                              "provider": ORG_ID, "url": url,
                              "offers": [{"@type": "Offer", "name": l["nombre"], "price": str(l["precio"]), "priceCurrency": "USD", "url": l["url"],
                                          **({"priceSpecification": {"@type": "UnitPriceSpecification", "price": str(l["precio"]), "priceCurrency": "USD",
                                                                     "unitCode": "MON"}} if l["tipo"] == "mensual" else {})} for l in links]})
            ld = json.dumps({"@context": "https://schema.org", "@graph": grafo + extra}, ensure_ascii=False).replace("</", "<\\/")
            bloque += f'<script type="application/ld+json" id="{MARCA}">{ld}</script>\n'
        elif not NEGOCIO_TIPOS.search(propio) or extra:
            # la página trae su propio JSON-LD: se añade el Organization si falta y las entidades de seo/entidad.json
            grafo = ([] if NEGOCIO_TIPOS.search(propio) else [ORG]) + extra
            ld = json.dumps({"@context": "https://schema.org", "@graph": grafo} if len(grafo) > 1 else {"@context": "https://schema.org"} | grafo[0],
                            ensure_ascii=False).replace("</", "<\\/")
            bloque += f'<script type="application/ld+json" id="{MARCA}">{ld}</script>\n'
        # Vercel Web Analytics: sin cookies ni datos personales (no en sitios que prometen «sin analítica hasta decidir»)
        if ANALYTICS not in doc and not (seo_dir / "sin-analytics").exists():
            bloque += f'<script defer src="{ANALYTICS}"></script>\n'
        if bloque:
            doc = doc.replace("</head>", bloque + "</head>", 1)
        doc = _breadcrumb(doc, ruta, url, host, titulo, lang.startswith("es"))
        if f.name == "index.html" and host:
            alt = '<link rel="alternate" type="text/markdown" href="index.md">'
            if alt not in doc:
                doc = doc.replace("</head>", alt + "\n</head>", 1)
            (f.parent / "index.md").write_text(_markdown(doc, url or host + ruta, host, titulo, desc, lang), encoding="utf-8")
        if doc != original:
            f.write_text(doc, encoding="utf-8")
            cambiadas += 1
        if ruta in sitemap or ruta == "/":
            paginas.append((ruta, url, titulo, desc, lang))
    _vercel_agentes(site)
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
               f"All services and case studies: {HUB}all-services/\n- Contact: jeremy@jeiperdservices.com\n"
               f"\n<!-- generado por scripts/seo.py -->\n")
        (site / "llms.txt").write_text(txt, encoding="utf-8")
    return cambiadas


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        print(p, completar(Path(p)))
