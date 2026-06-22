// Reborn canvas — fixes the 2024 bugs: one scoped endpoint, nullish positions
// (0 persists, no corner-stack), real proximity math, numeric folder ids, working search.
(function () {
  const el = document.getElementById("stage");
  if (!el || typeof Konva === "undefined") return;
  const THEME = el.dataset.theme || "ocean";
  const planet = THEME === "planet";
  const csrf = (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || "";
  const stage = new Konva.Stage({ container: "stage", width: el.clientWidth, height: el.clientHeight, draggable: true });
  const linkLayer = new Konva.Layer(), folderLayer = new Konva.Layer(), noteLayer = new Konva.Layer();
  stage.add(linkLayer); stage.add(folderLayer); stage.add(noteLayer);
  let NOTES = [], FOLDERS = [];

  const post = (url, body) => fetch(url, { method: "POST",
    headers: { "Content-Type": "application/json", "X-CSRFToken": csrf }, body: JSON.stringify(body) });
  const placed = (o) => (o.x !== 0 || o.y !== 0);          // 0,0 == never placed -> scatter
  const scatter = (i) => ({ x: 90 + (i * 137 % Math.max(280, stage.width() - 180)),
                            y: 90 + (i * 89 % Math.max(280, stage.height() - 180)) });

  function nearestFolder(x, y) {
    let best = null, bd = 1e9;
    for (const f of FOLDERS) { const node = folderLayer.findOne("#f" + f.id); if (!node) continue;
      const d = Math.hypot(node.x() - x, node.y() - y); if (d < bd) { bd = d; best = { f, d }; } }
    return best;
  }
  function drawLinks() {
    linkLayer.destroyChildren();
    for (const n of NOTES) { if (!n.folder) continue;
      const fn = folderLayer.findOne("#f" + n.folder), nn = noteLayer.findOne("#n" + n.id);
      if (fn && nn) linkLayer.add(new Konva.Line({ points: [nn.x(), nn.y(), fn.x(), fn.y()],
        stroke: planet ? "#39506e" : "#bfe6dd", strokeWidth: 1, opacity: .6 })); }
    linkLayer.draw();
  }
  function renderFolders() {
    folderLayer.destroyChildren();
    FOLDERS.forEach((f, i) => {
      const p = placed(f) ? f : scatter(i + 50);
      const g = new Konva.Group({ x: p.x, y: p.y, draggable: true, id: "f" + f.id });
      g.add(new Konva.Circle({ radius: 36, fill: planet ? "rgba(120,150,220,.16)" : "rgba(180,240,200,.45)" }));
      g.add(new Konva.Text({ text: f.name, fontFamily: "EB Garamond, serif", fontStyle: "italic",
        fontSize: 15, fill: planet ? "#cfe0ff" : "#2c2a29", width: 90, align: "center", x: -45, y: -7 }));
      g.on("dragmove", drawLinks);
      g.on("dragend", () => { post("/notes/canvas/folder/" + f.id + "/", { x: Math.round(g.x()), y: Math.round(g.y()) }); drawLinks(); });
      folderLayer.add(g);
    });
    folderLayer.draw();
  }
  function renderNotes(filter) {
    noteLayer.destroyChildren();
    NOTES.forEach((n, i) => {
      if (filter && !n.title.toLowerCase().includes(filter)) return;
      const p = placed(n) ? n : scatter(i);
      const g = new Konva.Group({ x: p.x, y: p.y, draggable: true, id: "n" + n.id });
      if (n.image_url) {
        const im = new Image();
        im.onload = () => { const w = 120, h = Math.max(40, im.height * (120 / im.width));
          g.add(new Konva.Image({ image: im, width: w, height: h, cornerRadius: 6, opacity: .96, offsetX: w / 2, offsetY: h / 2 }));
          g.add(new Konva.Text({ text: n.title, fontFamily: "EB Garamond, serif", fontStyle: "italic", fontSize: 13,
            fill: planet ? "#eaf2ff" : "#2c2a29", y: h / 2 + 4, offsetX: -2, width: 120, align: "center" }));
          noteLayer.draw(); };
        im.src = n.image_url;
      } else {
        g.add(new Konva.Text({ text: n.title, fontFamily: "EB Garamond, serif", fontStyle: "italic", fontSize: 18,
          fill: planet ? "#eaf2ff" : "#2c2a29", shadowColor: planet ? "#7fd9ff" : "#7fc9a3", shadowBlur: planet ? 9 : 0 }));
      }
      g.on("dragstart", () => g.moveToTop());
      g.on("dragmove", drawLinks);
      g.on("dragend", () => {
        const x = Math.round(g.x()), y = Math.round(g.y());
        const near = nearestFolder(x, y);
        const folder = (near && near.d <= 75) ? near.f.id : null;   // numeric id, real distance
        n.x = x; n.y = y; n.folder = folder;
        post("/notes/canvas/note/" + n.id + "/", { x, y, folder }); drawLinks();
      });
      g.on("dblclick dbltap", () => { window.location = "/notes/" + n.id + "/"; });
      noteLayer.add(g);
    });
    noteLayer.draw(); drawLinks();
  }
  stage.on("wheel", (e) => { e.evt.preventDefault(); const s = stage.scaleX(), ns = e.evt.deltaY > 0 ? s / 1.08 : s * 1.08;
    const pt = stage.getPointerPosition(), to = { x: (pt.x - stage.x()) / s, y: (pt.y - stage.y()) / s };
    stage.scale({ x: ns, y: ns }); stage.position({ x: pt.x - to.x * ns, y: pt.y - to.y * ns }); stage.batchDraw(); });
  const search = document.getElementById("search");
  if (search) search.addEventListener("input", () => renderNotes(search.value.toLowerCase()));   // re-renders (fixed)
  window.addEventListener("resize", () => { stage.width(el.clientWidth); stage.height(el.clientHeight); renderNotes(search ? search.value.toLowerCase() : ""); });
  fetch("/notes/canvas/data/").then((r) => r.json()).then((d) => { NOTES = d.notes; FOLDERS = d.folders; renderFolders(); renderNotes(""); });
})();
