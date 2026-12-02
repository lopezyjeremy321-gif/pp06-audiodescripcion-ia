# Audiodescripción asistida por IA en inglés y español (PP06) · WCAG 2.1, criterio 1.2.5

Sistema que encuentra los huecos entre diálogos, redacta borradores de descripción con IA, hace que **una persona revise y apruebe cada descripción** en un editor que mide si cabe, y entrega **audiodescripción con voz en inglés y en español**: pista solo de descripciones, versión mezclada, **versión extendida** (la imagen se pausa cuando una descripción necesita más tiempo), archivos **WebVTT `kind="descriptions"`** y transcripción descriptiva. Pensado para trabajar como subcontratista de proveedores de accesibilidad y de subtítulos con clientes universitarios y de gobierno en EE. UU.

Página del caso con el reproductor: https://pp06-audiodescripcion-ia.vercel.app/ (inglés) · Español: https://pp06-audiodescripcion-ia.vercel.app/es/ · [English README](README.en.md)

> **Es una demo.** El video es un fragmento de *Sintel* © Blender Foundation | durian.blender.org, con licencia **CC BY 3.0** ([CREDITOS.md](CREDITOS.md)). **No es un certificado de cumplimiento.**

**Para quién:** la coordinadora de accesibilidad de un community college de Texas con 400 videos de clase que arreglar antes de 2027, a través del proveedor que ya le hace los subtítulos.

![Página del caso](docs/capturas/pagina-claro.png)

## Resultados medidos (`verificacion/resultados.json`)
| Medición | Resultado |
|---|---|
| Fragmento | 4:31 de *Sintel*, 17 frases de diálogo |
| Huecos sin diálogo encontrados | 8 (208,5 s libres) · 53 cortes de escena |
| Frases que Whisper oyó por sí solo (por la música) | **11 / 17**: con Whisper solo, 7 de 7 huecos habrían caído encima del diálogo; con los subtítulos, ninguno |
| Descripciones | 49 en inglés y 49 en español; 7 borradores no cabían al principio |
| Aprobadas | **66 / 66** (49 descripciones + 17 subtítulos) |
| Corregidas en la revisión | 7 en inglés, 9 en español · 5 subtítulos en español (¿ ¡, «Oye») |
| Segundos de descripción encima del diálogo, modo estándar | **0 en inglés · 0 en español** (prueba automática; separación mínima 0,3 s) |
| Versión extendida | inglés: 4 pausas, +1,62 s · español: 6 pausas, +2,15 s |
| Nivel de la voz | 3,0 dB por encima del diálogo; original atenuado 12 dB mientras habla |
| Tiempo de máquina | 256,4 s por minuto de video (huecos, voces, mezcla, 4 versiones y copias web) |
| Costo de IA y voces | 0 (borradores en la sesión de Claude Code; voces locales) |
| Reproductor: axe (WCAG 2.2 AA) en EN y ES, claro y oscuro | **0 violaciones** · se maneja con teclado y conserva el momento al cambiar de versión · lee las descripciones como texto |
| Pruebas | 20 |

**Sobre la revisión:** en esta demo Jeremy la delegó en el chat («Revísalas tú») y la hizo Claude comparando con los fotogramas y la guía de estilo; la bitácora de cada elemento lo dice ([DECISIONES](DECISIONES.md), punto 13). Por eso todavía no hay medida de minutos de revisión humana por minuto de video. Con clientes, una persona aprueba cada descripción.


## Cómo funciona
1. `scripts/detectar_huecos.py`: diálogo = subtítulos ∪ palabras de Whisper; cortes de escena con FFmpeg; fotogramas clave de cada hueco.
2. Borradores en `revision/borradores_claude.json` (en esta demo los redactó Claude en la sesión de Claude Code mirando los fotogramas; con clientes, un modelo de visión por la API oficial y con permiso escrito).
3. `python -m audiodesc.editor Jeremy` → http://127.0.0.1:4380: línea de tiempo, duración real de la voz frente al hueco, aviso si no cabe, edición y aprobación. Editar anula la aprobación.
4. `scripts/finalizar.py`: se niega si falta una aprobación. Voces (Zira de Windows en inglés, Piper es_MX en español), atenuación del original, versión extendida y WebVTT.
5. `scripts/medir.py`: falla si una descripción pisa el diálogo en modo estándar.
6. `scripts/build_site.py` y `scripts/verify_site.py`: página del caso, axe y prueba de teclado del reproductor.

Comandos y reglas: [AGENTS.md](AGENTS.md) · Decisiones: [DECISIONES.md](DECISIONES.md) · Pendientes: [PENDIENTES.md](PENDIENTES.md) · [Guía de estilo EN/ES](docs/GUIA-DE-ESTILO.md)

## Lo que todavía no está resuelto
- Las voces se entienden pero suenan planas (Zira de Windows y Piper). Una voz neuronal sonaría mejor y suma un costo por minuto.
- El reconocimiento de voz solo no oye el diálogo bajo la música: un trabajo necesita primero un archivo de subtítulos.
- La versión extendida es un video aparte con la imagen congelada.
- Falta la prueba del reproductor con lector de pantalla (NVDA, VoiceOver).

## Licencia
Código MIT. Audiodescripciones CC BY 3.0, como la película. Fuentes Syne, Lexend y JetBrains Mono bajo SIL Open Font License.

Jeremy López · Jeiperd Solutions · jeremy@jeiperdservices.com
