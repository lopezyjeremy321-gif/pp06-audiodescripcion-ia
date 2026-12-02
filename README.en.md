# AI-assisted audio description, English and Spanish (PP06) · WCAG 2.1 SC 1.2.5

A pipeline that finds the gaps between dialogue, drafts descriptions with AI, has **a person review and approve every description** in an editor that measures whether each one fits, and delivers **voiced English and Spanish audio description**: description-only track, mixed version, **extended version** (the picture pauses when a description needs more time), **WebVTT `kind="descriptions"`** files and a descriptive transcript. Built for subcontracting to accessibility vendors and captioning companies with US university and government clients.

Case page with the live player: https://pp06-audiodescripcion-ia.vercel.app/ · Spanish: https://pp06-audiodescripcion-ia.vercel.app/es/ · [README en español](README.md)

> **Demo.** The video is an excerpt of *Sintel* © Blender Foundation | durian.blender.org, licensed **CC BY 3.0** ([CREDITOS.md](CREDITOS.md)). **This is not a compliance certificate.**

**Who it is for:** the accessibility coordinator at a Texas community college with 400 course videos to fix before 2027, through the vendor that already makes their captions.

## Measured results (`verificacion/resultados.json`)
| Measurement | Result |
|---|---|
| Excerpt | 4:31 of *Sintel*, 17 dialogue lines |
| Gaps without dialogue | 8 (208.5 s free) · 53 scene cuts |
| Lines Whisper heard on its own (music) | **11 / 17**: with Whisper alone, 7 of 7 gaps would have landed on dialogue; with the captions, none |
| Descriptions | 49 in English and 49 in Spanish; 7 drafts did not fit at first |
| Approved | **66 / 66** (49 descriptions + 17 captions) |
| Changed in review | 7 English, 9 Spanish · 5 Spanish captions |
| Seconds of description over dialogue, standard mode | **0 English · 0 Spanish** (automatic test) |
| Extended version | English: 4 pauses, +1.62 s · Spanish: 6 pauses, +2.15 s |
| Machine time | 256.4 s per minute of video |
| AI and voice cost | 0 |
| Player: axe (WCAG 2.2 AA), EN and ES, light and dark | **0 violations** · keyboard operable · keeps position when switching versions |
| Tests | 20 |

**About the review:** in this demo it was delegated by Jeremy in chat and done by Claude against the frames and the style guide; every item's log says so ([DECISIONES](DECISIONES.md), item 13). With clients, a person approves every description.


## How it works
1. `scripts/detectar_huecos.py`: dialogue = captions ∪ Whisper words; FFmpeg scene cuts; key frames for every gap.
2. Drafts in `revision/borradores_claude.json` (in this demo written by Claude in the Claude Code session, looking at the frames; with clients, a vision model through the official API with written permission).
3. `python -m audiodesc.editor Jeremy` → http://127.0.0.1:4380: timeline, real voice length vs. available gap, fit warning, edit, approve. Editing voids approval.
4. `scripts/finalizar.py`: refuses unless everything is approved. Voices (Windows Zira for English, Piper es_MX for Spanish), ducking, extended version, WebVTT.
5. `scripts/medir.py`: fails if any description overlaps dialogue in standard mode.
6. `scripts/build_site.py`, `scripts/verify_site.py`: case page, axe and keyboard check of the player.

Commands and rules: [AGENTS.md](AGENTS.md) · Decisions: [DECISIONES.md](DECISIONES.md) · Pending: [PENDIENTES.md](PENDIENTES.md) · [Style guide EN/ES](docs/GUIA-DE-ESTILO.md)

## Not solved yet
- The voices are clear but flat (Windows Zira and Piper). A neural voice would sound better and adds a per-minute cost.
- Speech recognition alone misses dialogue under music; a job needs a caption file first.
- The extended version is a separate video with freeze frames.
- Screen-reader test of the player (NVDA, VoiceOver) still pending.

MIT code. Audio descriptions CC BY 3.0 like the film. Fonts: Syne, Lexend, JetBrains Mono (SIL OFL).
