"""Contraste WCAG de los pares de colores de la página y del editor (claro y oscuro). Valores de web/site.css."""


def lum(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


PAIRS = {  # (texto, fondo, mínimo) — 3:1 para gráficos (WCAG 1.4.11)
    "claro texto": ("#17161d", "#faf8f3", 4.5), "claro apagado": ("#4a4755", "#ffffff", 4.5),
    "claro apagado en papel": ("#4a4755", "#faf8f3", 4.5), "claro enlace": ("#2446c4", "#faf8f3", 4.5),
    "claro acento": ("#8f5600", "#faf8f3", 4.5),
    "héroe texto": ("#faf8f3", "#0e0d12", 4.5), "héroe apagado": ("#c9c4d6", "#0e0d12", 4.5), "héroe chip": ("#ffc86b", "#0e0d12", 4.5),
    "botón": ("#0e0d12", "#ffc86b", 4.5),
    "oscuro texto": ("#f1eef7", "#0e0d12", 4.5), "oscuro apagado": ("#c3bfd0", "#17161d", 4.5),
    "oscuro enlace": ("#a9bcff", "#17161d", 4.5), "oscuro acento": ("#ffc86b", "#17161d", 4.5),
    "línea claro diálogo": ("#8c889a", "#e4ddcc", 1.0), "línea claro descripción": ("#0f6b4a", "#faf8f3", 3.0),
    "línea claro extendida": ("#e39a1c", "#0e0d12", 3.0), "línea oscuro descripción": ("#7fe0b4", "#0e0d12", 3.0),
    "editor ok": ("#11704f", "#dcf1e7", 4.5), "editor aviso": ("#8a4d00", "#fcecd2", 4.5), "editor malo": ("#b0222c", "#ffffff", 4.5),
    "editor oscuro ok": ("#6fd9a8", "#16362a", 4.5), "editor oscuro aviso": ("#f3b866", "#3a2a10", 4.5), "editor oscuro malo": ("#ff9aa1", "#1c1b22", 4.5),
}


def test_contraste():
    bad = {k: round(ratio(a, b), 2) for k, (a, b, m) in PAIRS.items() if ratio(a, b) < m}
    assert not bad, bad
