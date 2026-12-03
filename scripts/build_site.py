"""Genera site/ (inglés en /, español en /es/) desde los archivos reales: verificacion/resultados.json,
salida/resultado.json (pausas de la versión extendida) y revision/review.json (descripciones y subtítulos aprobados).
Uso: python scripts/build_site.py [--expediente ...] [--salida ...]   (los medios los deja finalizar.py en site/media)"""
from __future__ import annotations

import argparse
import html
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from audiodesc import revision as R  # noqa: E402

SITE = ROOT / "site"
URL = "https://pp06-audiodescripcion-ia.vercel.app"
REPO = "https://github.com/lopezyjeremy321-gif/pp06-audiodescripcion-ia"
MAIL = "jeremy@jeiperdservices.com"
CAL = "https://cal.com/viralclip-studio/15min"
E = html.escape

T = {
    "en": {
        "path": "/", "other": "/es/", "other_label": "Español",
        "title": "Audio description in English and Spanish (WCAG 1.2.5) · PP06",
        "desc": "AI-assisted audio description for accessibility vendors and captioning companies: descriptions drafted by AI, reviewed and approved by a person, voiced in English and Spanish, with standard and extended versions and WebVTT files.",
        "skip": "Skip to content", "tag": "PP06 · Audio description",
        "chip": "WCAG 2.1 AA · SC 1.2.5",
        "h1": "Audio description in English and Spanish, approved by a person.",
        "hero": "For accessibility vendors and captioning companies with university and government clients: I deliver audio description tracks, mixed versions, extended versions and WebVTT description files for your video backlog, in English and in Spanish. White-label.",
        "cta": "Send a 3-minute video for a free sample",
        "player_h": "Try it: 4½ minutes of Sintel",
        "player_p": "Pick a version. The audio description speaks only in the gaps between dialogue; the extended version never speeds up the voice and pauses the picture when a description needs more time. Captions in English and Spanish. Screen reader users can also have the descriptions read as text.",
        "version": "Version", "subs": "Captions", "subs_off": "Off", "leer": "Read the descriptions as text (for screen readers)",
        "ahora": "Now playing:", "desc_label": "Description text",
        "v": {"original": "Original, no description", "ad_en": "Audio description · English", "ad_es": "Audio description · Spanish",
              "ext_en": "Extended · English (pauses)", "ext_es": "Extended · Spanish (pauses)"},
        "credit": "Sintel © Blender Foundation | durian.blender.org · CC BY 3.0. Changes: excerpt 0:00–4:31, audio description tracks, extended versions, Spanish caption punctuation.",
        "res_h": "Measured on this video",
        "res_p": "Every figure on this page comes from verificacion/resultados.json, written by the measuring script.",
        "tl_h": "Where the descriptions go",
        "tl_p": "Grey: dialogue (captions plus speech recognition). Green: a description that fits in the gap. Amber: a description that only plays in the extended version.",
        "tl_leg": ["dialogue", "description (standard)", "extended only"],
        "trans_h": "Descriptive transcript", "trans_s": "Show the transcript (dialogue and descriptions in order)",
        "et": "Description:", "seek": "Go to",
        "why_h": "Why it matters now",
        "why": ["WCAG 2.1 AA, success criterion 1.2.5, requires audio description for prerecorded video. A transcript alone does not meet AA.",
                "ADA Title II web rule: compliance dates of April 26, 2027 (public entities serving 50,000 people or more) and April 26, 2028 (smaller ones), after the April 2026 extension. HHS Section 504: May 11, 2027 for HHS-funded colleges.",
                "Those dates may come sooner: the National Federation of the Blind sued DOJ and HHS on May 21, 2026 to undo the extensions. No ruling is known yet.",
                "Spanish audio description is rarely offered, and many Texas, Florida, California and New York institutions publish in both languages."],
        "how_h": "How it works",
        "steps": ["Gaps: speech recognition (Whisper) plus your caption file mark where dialogue is; scene cuts mark where a description is needed.",
                  "Drafts: AI looks at key frames and drafts short, present-tense descriptions in English and Spanish, following the style guide.",
                  "Review: a person checks every description in the editor, next to the picture. The editor shows the real length of each voice and warns when it does not fit. Nothing is produced until everything is approved.",
                  "Voice and mix: the original audio dips while the description speaks; the voice sits just above the dialogue.",
                  "Delivery: the description-only track, the mixed version, the extended version, WebVTT description and caption files, and a descriptive transcript."],
        "price_h": "Price", "price": "Standard audio description in English or Spanish: US$6.50–10 per finished minute, depending on how busy the picture is. Extended description and rush jobs are quoted. The 3-minute sample is free.",
        "who_h": "Who it is for",
        "who": "An accessibility coordinator at a Texas community college with 400 course videos to fix before 2027, through the vendor that already does their captions: you add audio description in two languages without hiring describers.",
        "note_h": "What this is not",
        "limits_h": "What isn't solved yet",
        "docs": "<a href=\"{r}/blob/main/docs/GUIA-DE-ESTILO.md\">Description style guide (EN/ES)</a> · <a href=\"{r}\">code on GitHub</a>",
        "foot": "Jeremy López · Jeiperd Solutions · Dominican Republic (UTC-4)",
        "book": "Book 15 minutes",
        "demo": "Watch the 70-second sample: the dragon scene with English and then Spanish description (text on screen too)",
    },
    "es": {
        "path": "/es/", "other": "/", "other_label": "English",
        "title": "Audiodescripción en inglés y español (WCAG 1.2.5) · PP06",
        "desc": "Audiodescripción asistida por IA para proveedores de accesibilidad y de subtítulos: la IA redacta, una persona revisa y aprueba, y se entrega con voz en inglés y español, versión estándar y extendida y archivos WebVTT.",
        "skip": "Saltar al contenido", "tag": "PP06 · Audiodescripción",
        "chip": "WCAG 2.1 AA · criterio 1.2.5",
        "h1": "Audiodescripción en inglés y español, aprobada por una persona.",
        "hero": "Para proveedores de accesibilidad y empresas de subtítulos con clientes universitarios y de gobierno: entrego pistas de audiodescripción, versiones mezcladas, versiones extendidas y archivos WebVTT de descripciones para sus videos pendientes, en inglés y en español. En marca blanca.",
        "cta": "Envía un video de 3 minutos para una muestra gratis",
        "player_h": "Pruébalo: 4 minutos y medio de Sintel",
        "player_p": "Elige una versión. La audiodescripción habla solo en los huecos entre diálogos; la versión extendida nunca acelera la voz y pausa la imagen cuando una descripción necesita más tiempo. Subtítulos en inglés y español. Con lector de pantalla también puedes recibir las descripciones como texto.",
        "version": "Versión", "subs": "Subtítulos", "subs_off": "Sin subtítulos", "leer": "Leer las descripciones como texto (para lectores de pantalla)",
        "ahora": "Reproduciendo:", "desc_label": "Texto de las descripciones",
        "v": {"original": "Original, sin descripción", "ad_en": "Audiodescripción · inglés", "ad_es": "Audiodescripción · español",
              "ext_en": "Extendida · inglés (con pausas)", "ext_es": "Extendida · español (con pausas)"},
        "credit": "Sintel © Blender Foundation | durian.blender.org · CC BY 3.0. Cambios: fragmento 0:00–4:31, pistas de audiodescripción, versiones extendidas y signos ¿ ¡ en los subtítulos en español.",
        "res_h": "Medido en este video",
        "res_p": "Todas las cifras de esta página salen de verificacion/resultados.json, que escribe el script de medición.",
        "tl_h": "Dónde van las descripciones",
        "tl_p": "Gris: diálogo (subtítulos más reconocimiento de voz). Verde: una descripción que cabe en el hueco. Ámbar: una descripción que solo suena en la versión extendida.",
        "tl_leg": ["diálogo", "descripción (estándar)", "solo extendida"],
        "trans_h": "Transcripción descriptiva", "trans_s": "Mostrar la transcripción (diálogos y descripciones en orden)",
        "et": "Descripción:", "seek": "Ir a",
        "why_h": "Por qué importa ahora",
        "why": ["WCAG 2.1 AA, criterio 1.2.5, exige audiodescripción para el video pregrabado. Una transcripción sola no cumple el nivel AA.",
                "Norma web de ADA Título II: plazos del 26 de abril de 2027 (entidades públicas de 50.000 habitantes o más) y del 26 de abril de 2028 (las menores), tras la prórroga de abril de 2026. HHS Sección 504: 11 de mayo de 2027 para universidades con fondos de HHS.",
                "Esas fechas pueden adelantarse: la National Federation of the Blind demandó al DOJ y a HHS el 21 de mayo de 2026 para anular las prórrogas. No se conoce fallo todavía.",
                "La audiodescripción en español casi no se ofrece, y muchas instituciones de Texas, Florida, California y Nueva York publican en los dos idiomas."],
        "how_h": "Cómo funciona",
        "steps": ["Huecos: el reconocimiento de voz (Whisper) y tu archivo de subtítulos marcan dónde hay diálogo; los cortes de escena marcan dónde hace falta describir.",
                  "Borradores: la IA mira fotogramas clave y redacta descripciones cortas, en presente, en inglés y en español, según la guía de estilo.",
                  "Revisión: una persona revisa cada descripción en el editor, junto a la imagen. El editor muestra la duración real de cada voz y avisa cuando no cabe. No se produce nada hasta que todo está aprobado.",
                  "Voz y mezcla: el audio original baja mientras habla la descripción; la voz queda apenas por encima del diálogo.",
                  "Entrega: pista solo de descripciones, versión mezclada, versión extendida, archivos WebVTT de descripciones y subtítulos, y una transcripción descriptiva."],
        "price_h": "Precio", "price": "Audiodescripción estándar en inglés o español: US$6,50–10 por minuto terminado, según cuánto pase en la imagen. La extendida y las urgencias se cotizan aparte. La muestra de 3 minutos es gratis.",
        "who_h": "Para quién es",
        "who": "La coordinadora de accesibilidad de un community college de Texas con 400 videos de clase que arreglar antes de 2027, a través del proveedor que ya le hace los subtítulos: suma audiodescripción en dos idiomas sin contratar descriptores.",
        "note_h": "Lo que esto no es",
        "limits_h": "Lo que todavía no está resuelto",
        "docs": "<a href=\"{r}/blob/main/docs/GUIA-DE-ESTILO.md\">Guía de estilo de descripciones (EN/ES)</a> · <a href=\"{r}\">código en GitHub</a>",
        "foot": "Jeremy López · Jeiperd Solutions · República Dominicana (UTC-4)",
        "book": "Agenda 15 minutos",
        "demo": "Ver la muestra de 70 segundos: la escena del dragón con descripción en inglés y luego en español (también con texto en pantalla)",
    },
}


def fmt(t: float) -> str:
    return f"{int(t // 60)}:{int(t % 60):02d}"


def num(x, lang: str) -> str:
    s = f"{x}"
    return s.replace(".", ",") if lang == "es" else s


def notas(lang: str, res: dict) -> tuple[list[str], list[str]]:
    rv = res["revision"]["revisores"]
    if rv == ["Jeremy"]:
        quien = {"en": "Jeremy reviewed and approved every description and caption in the editor; the drafts were written by Claude looking at the frames.",
                 "es": "Jeremy revisó y aprobó cada descripción y subtítulo en el editor; los borradores los redactó Claude mirando los fotogramas."}[lang]
    else:
        quien = {"en": f"Review and approval in this demo: {', '.join(rv) or 'pending'}. Each item's log in revision/review.json records who approved it and when.",
                 "es": f"Revisión y aprobación en esta demo: {', '.join(rv) or 'pendiente'}. La bitácora de cada elemento en revision/review.json dice quién aprobó y cuándo."}[lang]
    if lang == "en":
        notes = ["Not a compliance certificate. Audio description is one requirement of WCAG 2.1 AA; the rest of the page, player and documents still need their own review.",
                 quien,
                 "The film is Sintel by the Blender Foundation (CC BY 3.0), used with credit. Client videos are handled under NDA and deleted 30 days after delivery."]
        limits = ["The English voice is a stock Windows voice (Microsoft Zira) and the Spanish one is Piper (es_MX). Both are clear but flat; a neural voice would sound better and adds a per-minute cost.",
                  f"Speech recognition alone heard only {res['huecos']['solo_whisper']['frases_oidas_por_asr']} of {res['huecos']['solo_whisper']['frases_subtituladas']} dialogue lines over the music. The caption file is what keeps descriptions off the dialogue, so a job needs captions first.",
                  "Spanish descriptions run longer than English ones: several had to be shortened to fit, and the extended Spanish version pauses more often.",
                  "The extended version is a separate video with freeze frames, not a player that pauses by itself."]
    else:
        notes = ["No es un certificado de cumplimiento. La audiodescripción es un requisito de WCAG 2.1 AA; el resto de la página, el reproductor y los documentos necesitan su propia revisión.",
                 quien,
                 "La película es Sintel, de la Blender Foundation (CC BY 3.0), usada con crédito. Los videos de clientes se tratan bajo NDA y se borran 30 días después de la entrega."]
        limits = ["La voz en inglés es una voz de Windows (Microsoft Zira) y la española es Piper (es_MX). Se entienden bien pero suenan planas; una voz neuronal sonaría mejor y suma un costo por minuto.",
                  f"El reconocimiento de voz solo oyó {res['huecos']['solo_whisper']['frases_oidas_por_asr']} de {res['huecos']['solo_whisper']['frases_subtituladas']} frases por encima de la música. Lo que mantiene las descripciones fuera del diálogo es el archivo de subtítulos, así que un trabajo necesita subtítulos primero.",
                  "Las descripciones en español son más largas que en inglés: varias hubo que acortarlas para que cupieran, y la versión extendida en español se pausa más veces.",
                  "La versión extendida es un video aparte con la imagen congelada, no un reproductor que se pausa solo."]
    return notes, limits


def stats(lang: str, res: dict) -> list[tuple[str, str]]:
    rv, sw, so = res["revision"], res["huecos"]["solo_whisper"], res["solapamiento_con_dialogo"]
    ext = so["es_extendida"]
    mrev = rv["minutos_de_revision_por_minuto_de_video"]
    seg_maq = res["tiempo_de_maquina"]["segundos_por_minuto_de_video"]
    en = lang == "en"
    return [
        (f"{rv['aprobadas']} / {rv['total']}", "descriptions and captions approved by a person" if en else "descripciones y subtítulos aprobados por una persona"),
        (f"{max(v['segundos_encima_del_dialogo'] for k, v in so.items() if k.endswith('estandar')):g} s",
         "of description over dialogue, standard mode, EN and ES (automatic test)" if en else "de descripción encima del diálogo, modo estándar, EN y ES (prueba automática)"),
        (f"{sw['frases_oidas_por_asr']} / {sw['frases_subtituladas']}",
         "dialogue lines speech recognition heard on its own; the captions file covers the rest" if en else "frases que el reconocimiento de voz oyó por sí solo; el archivo de subtítulos cubre el resto"),
        (num(mrev, lang) if mrev is not None else "—",
         ("minutes of human review per minute of video" if en else "minutos de revisión humana por minuto de video") if mrev is not None else
         ("minutes of human review per minute of video: not measured yet, this demo's review was delegated" if en
          else "minutos de revisión humana por minuto de video: aún sin medir, la revisión de esta demo fue delegada")),
        (f"{num(seg_maq, lang)} s", "of machine time per minute of video (gaps, voices, mixing)" if en else "de tiempo de máquina por minuto de video (huecos, voces, mezcla)"),
        (f"{ext['pausas']} · +{num(ext['segundos_extra'], lang)} s",
         "pauses and added seconds in the extended Spanish version" if en else "pausas y segundos añadidos en la versión extendida en español"),
    ]


def linea(review: dict, lang: str) -> str:
    D, W = review["duracion"], 1000
    x = lambda t: round(t / D * W, 2)  # noqa: E731
    parts = [f'<rect class="hue" x="0" y="6" width="{W}" height="16"/>']
    for a, b in review["dialogo"]:
        if a < D:
            parts.append(f'<rect class="dia" x="{x(a)}" y="6" width="{max(1.5, x(min(b, D)) - x(a))}" height="16"/>')
    for it in R.descripciones(review):
        d = max(it["dur"]["en"], it["dur"]["es"])
        parts.append(f'<rect class="{"ext" if it.get("solo_extendida") else "des"}" x="{x(it["t"])}" y="28" width="{max(2, x(it["t"] + min(d, R.disponible(review, it) * R.MAX_TEMPO)) - x(it["t"]))}" height="16"/>')
    for m in range(0, int(D // 60) + 1):
        parts.append(f'<text x="{x(m * 60) + 2}" y="62">{m}:00</text>')
    n = len(R.descripciones(review))
    ne = sum(1 for d in R.descripciones(review) if d.get("solo_extendida"))
    resumen = (f"Timeline of {fmt(D)}: {n} descriptions in the gaps between dialogue, {ne} of them only in the extended version." if lang == "en"
               else f"Línea de tiempo de {fmt(D)}: {n} descripciones en los huecos entre diálogos, {ne} de ellas solo en la versión extendida.")
    return f'<svg viewBox="0 0 {W} 70" role="img" aria-label="{E(resumen)}">{"".join(parts)}</svg>'


def transcripcion(review: dict, lang: str) -> str:
    t = T[lang]
    filas = []
    for it in sorted(review["items"], key=lambda i: i.get("t", i.get("start"))):
        ini = it.get("t", it.get("start"))
        btn = f'<button type="button" data-t="{ini}" aria-label="{t["seek"]} {fmt(ini)}">{fmt(ini)}</button>'
        if it["kind"] == "desc":
            txt = f'<span class="d" data-et="{E(t["et"])}" lang="{lang}">{E(it[lang])}</span>'
        else:
            txt = f'<span lang="{lang}">“{E(it[lang]).replace(chr(10), " ")}”</span>'
        filas.append(f'<li><span class="t">{btn}</span>{txt}</li>')
    return f'<details class="trans"><summary>{t["trans_s"]}</summary><ol>{"".join(filas)}</ol></details>'


def page(lang: str, res: dict, review: dict, salida: dict) -> str:
    t = T[lang]
    ini = "ad_en" if lang == "en" else "ad_es"
    versiones = [{"id": "original", "src": "/media/original.mp4", "lang": lang, "pausas": [],
                  "subs": {"en": "/media/subtitulos_en_estandar.vtt", "es": "/media/subtitulos_es_estandar.vtt"},
                  "desc": f"/media/descripciones_{lang}_estandar.vtt"}]
    for l in ("en", "es"):
        versiones.append({"id": f"ad_{l}", "src": f"/media/ad_{l}.mp4", "lang": l, "pausas": [],
                          "subs": {"en": "/media/subtitulos_en_estandar.vtt", "es": "/media/subtitulos_es_estandar.vtt"},
                          "desc": f"/media/descripciones_{l}_estandar.vtt"})
        versiones.append({"id": f"ext_{l}", "src": f"/media/ext_{l}.mp4", "lang": l,
                          "pausas": [{"en": p["en"], "dur": p["dur"]} for p in salida[f"{l}_extendida"]["pausas"]],
                          "subs": {"en": f"/media/subtitulos_en_ext_{l}.vtt", "es": f"/media/subtitulos_es_ext_{l}.vtt"},
                          "desc": f"/media/descripciones_{l}_extendida.vtt"})
    orden = ["original", "ad_en", "ad_es", "ext_en", "ext_es"]
    versiones.sort(key=lambda v: orden.index(v["id"]))
    for v in versiones:
        v["label"] = t["v"][v["id"]]
    datos = {"versiones": versiones, "inicial": ini, "subs_inicial": lang, "poster": "/media/poster.jpg",
             "ui": {"ahora": t["ahora"], "desc_label": t["desc_label"]}}
    v0 = next(v for v in versiones if v["id"] == ini)
    radios = "".join(f'<label><input type="radio" name="version" value="{v["id"]}"{" checked" if v["id"] == ini else ""}> {E(v["label"])}</label>' for v in versiones)
    radios_s = "".join(f'<label><input type="radio" name="subs" value="{v}"{" checked" if v == lang else ""}> {lab}</label>'
                       for v, lab in (("off", t["subs_off"]), ("en", "English"), ("es", "Español")))
    st = "".join(f'<div class="stat"><b>{E(a)}</b><span>{E(b)}</span></div>' for a, b in stats(lang, res))
    notes, limits = notas(lang, res)
    leg = "".join(f'<li><i class="sw-{c[5:]}"></i>{E(x)}</li>' for c, x in zip(("--tl-dialogo", "--tl-desc", "--tl-ext"), t["tl_leg"]))  # clases: la CSP bloquea style=
    ld = {"@context": "https://schema.org", "@type": "Service", "name": t["title"], "description": t["desc"], "areaServed": "US",
          "availableLanguage": ["en", "es"], "provider": {"@type": "Person", "name": "Jeremy López", "email": MAIL}, "url": URL + t["path"]}
    vid = {"@context": "https://schema.org", "@type": "VideoObject", "name": "Sintel (excerpt) with audio description",
           "description": t["player_p"], "thumbnailUrl": URL + "/media/poster.jpg", "contentUrl": URL + v0["src"], "uploadDate": "2026-12-02",
           "duration": f"PT{int(review['duracion'] // 60)}M{int(review['duracion'] % 60)}S", "license": "https://creativecommons.org/licenses/by/3.0/"}
    return f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(t["title"])}</title><meta name="description" content="{E(t["desc"])}">
<link rel="canonical" href="{URL}{t["path"]}"><link rel="alternate" hreflang="en" href="{URL}/"><link rel="alternate" hreflang="es" href="{URL}/es/">
<meta property="og:title" content="{E(t["title"])}"><meta property="og:description" content="{E(t["desc"])}"><meta property="og:type" content="website">
<meta property="og:url" content="{URL}{t["path"]}"><meta property="og:image" content="{URL}/media/poster.jpg"><meta name="theme-color" content="#0e0d12">
<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="preload" href="/fonts/Syne-700.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/site.css">
<script type="application/ld+json">{json.dumps([ld, vid], ensure_ascii=False)}</script></head>
<body><a class="skip" href="#main">{t["skip"]}</a>
<header class="hallmark"><div class="bar"><span class="tag"><span class="seal" aria-hidden="true"></span>{t["tag"]}</span><a href="{t["other"]}" hreflang="{"es" if lang == "en" else "en"}" lang="{"es" if lang == "en" else "en"}">{t["other_label"]}</a></div>
<div class="hero"><span class="chip">{t["chip"]}</span><h1>{t["h1"]}</h1><p>{E(t["hero"])}</p>
<p><a class="cta" href="mailto:{MAIL}?subject={"Audio%20description%20sample" if lang == "en" else "Muestra%20de%20audiodescripci%C3%B3n"}">{t["cta"]}</a></p></div></header>
<main id="main" class="wrap">
<section aria-labelledby="h-player"><h2 id="h-player">{t["player_h"]}</h2><p class="lead">{E(t["player_p"])}</p>
<figure class="player">
<video controls preload="metadata" playsinline poster="/media/poster.jpg" width="640" height="272">
<source src="{v0["src"]}" type="video/mp4">
<track kind="captions" srclang="en" label="English" src="{v0["subs"]["en"]}"{" default" if lang == "en" else ""}>
<track kind="captions" srclang="es" label="Español" src="{v0["subs"]["es"]}"{" default" if lang == "es" else ""}>
<track kind="descriptions" srclang="{v0["lang"]}" label="{E(t["desc_label"])}" src="{v0["desc"]}">
</video>
<div class="controles">
<fieldset><legend>{t["version"]}</legend><div class="opciones">{radios}</div></fieldset>
<fieldset><legend>{t["subs"]}</legend><div class="opciones">{radios_s}</div>
<label class="check"><input type="checkbox" id="leer"> {t["leer"]}</label></fieldset>
</div>
<p class="ahora" role="status">{t["ahora"]} {E(v0["label"])}.</p>
<p class="leida" aria-live="polite"></p>
<figcaption>{E(t["credit"])}</figcaption>
</figure>
<script type="application/json" id="datos-reproductor">{json.dumps(datos, ensure_ascii=False).replace("</", "<\\/")}</script>
<p><a href="/media/demo.mp4">{t["demo"]}</a></p>
<h3 class="h-sub">{t["trans_h"]}</h3>{transcripcion(review, lang)}
</section>
<section aria-labelledby="h-res"><h2 id="h-res">{t["res_h"]}</h2><p class="lead">{E(t["res_p"])}</p><div class="stats">{st}</div>
<h3 class="h-sub">{t["tl_h"]}</h3><p class="lead">{E(t["tl_p"])}</p><div class="linea">{linea(review, lang)}</div><ul class="leyenda">{leg}</ul></section>
<section aria-labelledby="h-why"><h2 id="h-why">{t["why_h"]}</h2><ul class="note">{"".join(f"<li>{E(x)}</li>" for x in t["why"])}</ul>
<h3 class="h-sub">{t["who_h"]}</h3><p>{E(t["who"])}</p></section>
<section aria-labelledby="h-how"><h2 id="h-how">{t["how_h"]}</h2><ol class="steps">{"".join(f"<li>{E(x)}</li>" for x in t["steps"])}</ol></section>
<section aria-labelledby="h-price"><h2 id="h-price">{t["price_h"]}</h2><p>{E(t["price"])}</p><p><a class="cta" href="{CAL}">{t["book"]}</a></p></section>
<section aria-labelledby="h-note"><h2 id="h-note">{t["note_h"]}</h2><ul class="note">{"".join(f"<li>{E(x)}</li>" for x in notes)}</ul>
<h3 class="h-sub">{t["limits_h"]}</h3><ul>{"".join(f"<li>{E(x)}</li>" for x in limits)}</ul>
<p>{t["docs"].format(r=REPO)}</p></section>
</main><footer class="wrap"><p>{t["foot"]} · <a href="mailto:{MAIL}">{MAIL}</a></p></footer>
<script src="/player.js" defer></script></body></html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--expediente", default=str(ROOT / "revision" / "review.json"))
    ap.add_argument("--salida", default=str(ROOT / "salida"))
    a = ap.parse_args()
    res = json.loads((ROOT / "verificacion" / "resultados.json").read_text(encoding="utf-8"))
    review = json.loads(Path(a.expediente).read_text(encoding="utf-8"))
    salida = json.loads((Path(a.salida) / "resultado.json").read_text(encoding="utf-8"))
    media = SITE / "media"
    if not media.exists():
        sys.exit("falta site/media: ejecuta antes scripts/finalizar.py")
    for p in list(SITE.iterdir()):
        if p.name != "media":
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    (SITE / "es").mkdir()
    shutil.copytree(ROOT / "web" / "fonts", SITE / "fonts")
    for f in ("site.css", "player.js", "favicon.svg", "vercel.json"):
        shutil.copy(ROOT / "web" / f, SITE / f)
    (SITE / "index.html").write_text(page("en", res, review, salida), encoding="utf-8")
    (SITE / "es" / "index.html").write_text(page("es", res, review, salida), encoding="utf-8")
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {URL}/sitemap.xml\n", encoding="utf-8")
    (SITE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                      + "".join(f"<url><loc>{URL}{p}</loc></url>" for p in ("/", "/es/")) + "</urlset>\n", encoding="utf-8")
    so = res["solapamiento_con_dialogo"]
    (SITE / "llms.txt").write_text(f"""# PP06 · AI-assisted audio description, English and Spanish (WCAG 2.1 SC 1.2.5)
> {T["en"]["desc"]}

- Demo: Sintel (Blender Foundation, CC BY 3.0), excerpt {fmt(review["duracion"])}. {res["revision"]["aprobadas"]}/{res["revision"]["total"]} descriptions and captions approved by a person.
- Seconds of description over dialogue in standard mode: EN {so["en_estandar"]["segundos_encima_del_dialogo"]}, ES {so["es_estandar"]["segundos_encima_del_dialogo"]}.
- Deliverables: description-only track, mixed version, extended version, WebVTT (kind="descriptions") and captions, descriptive transcript.
- Not a compliance certificate.
- Contact: {MAIL} · Code: {REPO}
""", encoding="utf-8")
    print("site/ listo:", sum(1 for _ in SITE.rglob("*") if _.is_file()), "archivos")


if __name__ == "__main__":
    main()
    import seo  # SEO: og/twitter/JSON-LD que falten (scripts/seo.py)
    print("SEO completado en", seo.completar(ROOT), "páginas")
