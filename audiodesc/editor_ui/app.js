"use strict";
const $ = (s, el = document) => el.querySelector(s);
const video = $("#video"), voz = $("#voz"), linea = $("#linea");
let review = null, stopAt = null;
const lis = new Map();

video.addEventListener("timeupdate", () => {
  if (review) $("#cursor").style.left = `${(video.currentTime / review.duracion) * 100}%`;
  if (stopAt !== null && video.currentTime >= stopAt) { video.pause(); stopAt = null; }
});
linea.addEventListener("click", (e) => {
  const r = linea.getBoundingClientRect();
  video.currentTime = ((e.clientX - r.left) / r.width) * review.duracion;
});

const fmt = (t) => `${Math.floor(t / 60)}:${(t % 60).toFixed(1).padStart(4, "0")}`;
function setResumen(s) {
  const min = Object.values(s.tiempo_revision || {}).reduce((a, b) => a + b, 0) / 60;
  $("#estado").textContent = `${s.aprobadas} de ${s.total} aprobadas · ${s.no_caben} descripciones no caben · ${s.solo_extendida} solo extendida · ${min.toFixed(1)} min de revisión`;
}

// tiempo activo de revisión: cuenta bloques de 15 s con actividad reciente (para fijar el precio por minuto)
let ultimo = Date.now();
["keydown", "pointerdown", "input", "play"].forEach((ev) => document.addEventListener(ev, () => { ultimo = Date.now(); }, true));
setInterval(() => {
  if (Date.now() - ultimo < 60000 && document.visibilityState === "visible")
    fetch("/api/tiempo", { method: "POST", headers: { "Content-Type": "application/json", "X-Revision": "1" }, body: JSON.stringify({ s: 15 }) }).catch(() => {});
}, 15000);

function clase(it) {
  if (it.kind !== "desc") return "";
  if (it.solo_extendida) return "ext";
  return it.encaje && it.encaje.cabe ? "ok" : "mal";
}

function pintarLinea() {
  linea.querySelectorAll(".seg,.d").forEach((x) => x.remove());
  const D = review.duracion;
  for (const [a, b] of review.dialogo) {
    if (a >= D) continue;
    const s = document.createElement("div"); s.className = "seg dialogo";
    s.style.left = `${(a / D) * 100}%`; s.style.width = `${((Math.min(b, D) - a) / D) * 100}%`; linea.append(s);
  }
  for (const it of review.items) {
    if (it.kind !== "desc") continue;
    const d = document.createElement("div"); d.className = `d ${clase(it)}`;
    const dur = Math.max(it.dur.en || 0, it.dur.es || 0);
    d.style.left = `${(it.t / D) * 100}%`; d.style.width = `${(dur / D) * 100}%`;
    d.title = `${fmt(it.t)} ${it.es}`;
    d.addEventListener("click", (e) => { e.stopPropagation(); ir(it); });
    linea.append(d);
  }
}

function ir(it) {
  const li = lis.get(it.i);
  document.querySelectorAll(".item.activo").forEach((x) => x.classList.remove("activo"));
  li.classList.add("activo");
  li.scrollIntoView({ block: "nearest" });
  const ini = it.kind === "desc" ? it.t : it.start;
  video.currentTime = Math.max(0, ini - 1);
  stopAt = it.kind === "desc" ? it.t + Math.max(it.dur.en || 2, it.dur.es || 2) + 1 : it.end + 0.3;
  video.play();
}

function medida(it, lang) {
  const e = it.encaje && it.encaje[lang];
  if (!e || e.dur == null) return ["midiendo…", false];
  const disp = it.encaje.disponible;
  if (e.cabe) return [`${lang.toUpperCase()}: voz ${e.dur.toFixed(2)} s · hueco ${disp.toFixed(2)} s${e.tempo > 1 ? ` · acelerada ×${e.tempo.toFixed(2)}` : ""} · cabe`, false];
  return [`${lang.toUpperCase()}: voz ${e.dur.toFixed(2)} s · hueco ${disp.toFixed(2)} s · NO CABE (sobran ${e.extra_extendida.toFixed(2)} s)`, true];
}

function paint(li, it) {
  li.classList.toggle("ok", !!it.approved);
  $(".sello", li).textContent = it.approved ? "Aprobada" : "Pendiente";
  $(".aprobar", li).textContent = it.approved ? "Quitar aprobación" : "Aprobar";
  if (it.kind === "desc") {
    for (const lang of ["en", "es"]) {
      const [txt, mal] = medida(it, lang); const p = $(`.m-${lang}`, li);
      p.textContent = txt; p.classList.toggle("mal", mal && !it.solo_extendida);
    }
    $(".ext", li).checked = !!it.solo_extendida;
  }
  const ul = $(".bit ul", li); ul.textContent = "";
  for (const e of it.log || []) {
    const parts = [];
    for (const l of ["en", "es"]) if (e[l]) parts.push(`${l}: «${e[l].from}» → «${e[l].to}»`);
    if (e.t) parts.push(`inicio ${e.t.from} → ${e.t.to} s`);
    if ("solo_extendida" in e) parts.push(e.solo_extendida ? "marcada solo extendida" : "ya no es solo extendida");
    if (e.approval_reset) parts.push("aprobación anulada por cambio");
    if ("approved" in e) parts.push(e.approved ? "aprobada" : "desaprobada");
    if ("comment" in e) parts.push(`comentario: ${e.comment}`);
    const x = document.createElement("li"); x.textContent = `${e.at} · ${e.by} · ${parts.join("; ")}`; ul.append(x);
  }
}

async function send(i, change) {
  const r = await fetch(`/api/item/${i}`, { method: "POST", headers: { "Content-Type": "application/json", "X-Revision": "1" }, body: JSON.stringify(change) });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || String(r.status));
  review.items = j.items; setResumen(j.resumen);
  for (const it of review.items) { const li = lis.get(it.i); if (li) paint(li, it); }
  pintarLinea();
  return j.item;
}

function filtrar() {
  const solo = $("#solo-pend").checked;
  for (const it of review.items) lis.get(it.i).hidden = solo && !!it.approved;
}
$("#solo-pend").addEventListener("change", filtrar);

function crear(it) {
  const li = $(it.kind === "desc" ? "#tpl-desc" : "#tpl-sub").content.firstElementChild.cloneNode(true);
  li.id = `item-${it.i}`;
  const err = $(".err", li);
  const cur = () => review.items.find((x) => x.i === it.i);
  if (it.kind === "desc") {
    $(".num", li).textContent = `Descripción ${it.i + 1} · ${fmt(it.t)}`;
    $(".t", li).value = it.t; $(".en", li).value = it.en; $(".es", li).value = it.es;
    $(".prop", li).textContent = `EN: ${it.proposed.en} · ES: ${it.proposed.es} (${it.fuente})`;
    li.querySelectorAll(".oir").forEach((b) => b.addEventListener("click", () => {
      voz.src = `/voz/${b.dataset.lang}/${String(it.i).padStart(3, "0")}.wav?${Date.now()}`; voz.play();
    }));
  } else {
    $(".num", li).textContent = `Subtítulo · ${fmt(it.start)}–${fmt(it.end)}`;
    $(".en-sub", li).textContent = `Inglés: ${it.en}`;
    $(".oficial", li).textContent = `Oficial en español: ${it.es_oficial}`;
    $(".es", li).value = it.es;
  }
  $(".com", li).value = it.comment || "";
  const campos = () => {
    const c = { es: $(".es", li).value, comment: $(".com", li).value };
    if (it.kind === "desc") Object.assign(c, { en: $(".en", li).value, t: parseFloat($(".t", li).value), solo_extendida: $(".ext", li).checked });
    return c;
  };
  $(".ir", li).addEventListener("click", () => ir(cur()));
  const ocupado = (v) => li.querySelectorAll(".acc button").forEach((b) => { b.disabled = v; });
  $(".guardar", li).addEventListener("click", async () => {
    err.textContent = ""; ocupado(true);
    try { await send(it.i, campos()); } catch (e) { err.textContent = e.message; } finally { ocupado(false); }
  });
  $(".aprobar", li).addEventListener("click", async () => {
    err.textContent = ""; ocupado(true);
    try { const want = !cur().approved; await send(it.i, campos()); await send(it.i, { approved: want }); filtrar(); }
    catch (e) { err.textContent = e.message; } finally { ocupado(false); }
  });
  lis.set(it.i, li);
  paint(li, it);
  return li;
}

async function load() {
  const j = await (await fetch("/api/review")).json();
  review = j.review;
  $("#titulo").textContent = `Audiodescripción · ${review.proyecto}`;
  setResumen(j.resumen);
  const orden = [...review.items].sort((a, b) => (a.t ?? a.start) - (b.t ?? b.start));
  const list = $("#lista");
  for (const it of orden) list.append(crear(it));
  pintarLinea();
}
load();
