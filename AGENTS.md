# AGENTS.md · PP06 Audiodescripción asistida por IA (WCAG 1.2.5), inglés y español

## Comandos (siempre con `.venv/Scripts/python.exe`)
| Qué | Comando |
|---|---|
| 0. Fragmento y subtítulos oficiales | `python scripts/preparar_fuente.py` (necesita `descarga/ext/Sintel.2010.720p.mkv`, md5 comprobado) |
| 1. Huecos sin diálogo y fotogramas | `python scripts/detectar_huecos.py` → `revision/huecos.json`, `revision/fotogramas/`, `revision/hojas/` |
| 2. Borradores → expediente | `revision/borradores_claude.json` + `python scripts/crear_revision.py` → `revision/review.json` (no lo pisa sin `--reiniciar`) |
| 3. Revisión humana | `python -m audiodesc.editor Jeremy` → http://127.0.0.1:4380 |
| 4. Voz, mezcla, extendida, VTT y copias web | `python scripts/finalizar.py` (se niega si falta una aprobación) → `salida/`, `site/media/` |
| Medición | `python scripts/medir.py` → `verificacion/resultados.json` (falla si una descripción pisa el diálogo en modo estándar) |
| Página del caso | `python scripts/build_site.py` y `python scripts/verify_site.py` |
| Video de 60–90 s | `python scripts/video_demo.py` → `site/media/demo.mp4` |
| Pruebas | `python -m pytest -q tests` |
| Desplegar | `git push` a `main` (Vercel `pp06-audiodescripcion-ia`, Root Directory `site`) |

Puertos: 4380–4389. Modelos en `modelos/` (no van a git): Whisper "small" y Piper `es_MX-ald-medium`. Voz inglesa: "Microsoft Zira Desktop" de Windows.

## Reglas
- **Nada se publica sin el 100 % aprobado por una persona** (`render.exigir_aprobacion`). No agregar "aprobar todo".
- Una descripción que no cabe solo se aprueba marcada «solo extendida». Editar texto, inicio o modo anula la aprobación. Todo va a la bitácora con revisor y hora.
- Los borradores de esta demo los redactó Claude en la sesión mirando los fotogramas (sin API). Con clientes: modelo de visión por la API oficial y solo con permiso escrito del cliente.
- Derechos: solo videos con licencia verificada o del cliente con contrato. Sintel: CC BY 3.0, crédito en la página y en `CREDITOS.md`. Videos de clientes bajo NDA, fuera de git, borrados a los 30 días.
- No prometer "cumplimiento ADA" ni usar "certificado" o "garantizado".
- El editor escucha solo en 127.0.0.1 y exige la cabecera `X-Revision: 1` en cada cambio.
- Cifras del README y de la página solo desde `verificacion/resultados.json`.
