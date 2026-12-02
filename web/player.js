"use strict";
/* Reproductor accesible: elige versión (original, audiodescripción EN/ES, extendida EN/ES) y subtítulos,
   lee las descripciones como texto en una región aria-live (para lectores de pantalla) y conserva el momento
   al cambiar de versión, también entre la línea de tiempo normal y la extendida (que tiene pausas). */
(function () {
  const fig = document.querySelector(".player");
  if (!fig) return;
  const video = fig.querySelector("video");
  const datos = JSON.parse(document.getElementById("datos-reproductor").textContent);
  const ui = datos.ui;
  const ahora = fig.querySelector(".ahora"), leida = fig.querySelector(".leida");
  let version = datos.versiones.find((v) => v.id === datos.inicial);
  let subs = datos.subs_inicial;

  // tiempo original <-> tiempo extendido
  const aExt = (t, p) => t + p.filter((x) => x.en <= t).reduce((a, x) => a + x.dur, 0);
  const aOrig = (t, p) => {
    let corr = 0;
    for (const x of p) {           // p viene ordenado por x.en
      const ini = x.en + corr;     // inicio de la pausa en tiempo extendido
      if (t < ini) break;
      if (t < ini + x.dur) return x.en;
      corr += x.dur;
    }
    return Math.max(0, t - corr);
  };

  function pistas() {
    video.querySelectorAll("track").forEach((t) => t.remove());
    for (const [lang, label] of [["en", "English"], ["es", "Español"]]) {
      const t = document.createElement("track");
      t.kind = "captions"; t.srclang = lang; t.label = label; t.src = version.subs[lang];
      video.append(t);
    }
    if (version.desc) {
      const d = document.createElement("track");
      d.kind = "descriptions"; d.srclang = version.lang; d.label = ui.desc_label; d.src = version.desc;
      video.append(d);
    }
    // los modos se fijan cuando cada pista existe en textTracks
    requestAnimationFrame(() => {
      for (const tt of video.textTracks) {
        if (tt.kind === "captions" || tt.kind === "subtitles") tt.mode = tt.language === subs ? "showing" : "disabled";
        if (tt.kind === "descriptions") {
          tt.mode = "hidden";
          tt.oncuechange = () => {
            const c = tt.activeCues && tt.activeCues[0];
            if (c && fig.querySelector("#leer").checked) leida.textContent = c.text;
          };
        }
      }
    });
  }

  function cambiar(id) {
    const nueva = datos.versiones.find((v) => v.id === id);
    const t = video.currentTime, sonando = !video.paused;
    const orig = version.pausas.length ? aOrig(t, version.pausas) : t;
    version = nueva;
    video.src = nueva.src;
    video.poster = datos.poster;
    pistas();
    video.addEventListener("loadedmetadata", () => {
      video.currentTime = nueva.pausas.length ? aExt(orig, nueva.pausas) : orig;
      if (sonando) video.play().catch(() => {});
    }, { once: true });
    ahora.textContent = `${ui.ahora} ${nueva.label}.`;
    leida.textContent = "";
  }

  fig.querySelectorAll('input[name="version"]').forEach((r) => r.addEventListener("change", () => cambiar(r.value)));
  fig.querySelectorAll('input[name="subs"]').forEach((r) => r.addEventListener("change", () => {
    subs = r.value;
    for (const tt of video.textTracks) if (tt.kind === "captions" || tt.kind === "subtitles") tt.mode = tt.language === subs ? "showing" : "disabled";
  }));
  fig.querySelector("#leer").addEventListener("change", (e) => { if (!e.target.checked) leida.textContent = ""; });

  // la transcripción descriptiva lleva al momento (en tiempo original)
  document.querySelectorAll(".trans button[data-t]").forEach((b) => b.addEventListener("click", () => {
    const t = parseFloat(b.dataset.t);
    video.currentTime = version.pausas.length ? aExt(t, version.pausas) : t;
    video.focus();
    video.play().catch(() => {});
  }));

  pistas();
})();
