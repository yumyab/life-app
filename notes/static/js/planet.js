// Planet view — an animated orrery of your notes.
// Core = the household sun · folders = planets orbiting it · notes-in-a-folder = its moons
// · loose notes = an outer drifting belt. Hover a body for its title, click to open.
(function () {
  const el = document.getElementById("stage");
  if (!el || typeof Konva === "undefined") return;
  const W = () => el.clientWidth, H = () => el.clientHeight;
  const stage = new Konva.Stage({ container: "stage", width: W(), height: H(), draggable: true });
  const starL = new Konva.Layer({ listening: false });
  const orbitL = new Konva.Layer({ listening: false });
  const bodyL = new Konva.Layer();
  stage.add(starL); stage.add(orbitL); stage.add(bodyL);
  const TAU = Math.PI * 2;
  let cx = W() / 2, cy = H() / 2;
  let allNotes = [];   // {node, title} for search filtering

  function stars() {
    starL.destroyChildren();
    const n = Math.round((W() * H()) / 7000);
    for (let i = 0; i < n; i++) {
      starL.add(new Konva.Circle({
        x: Math.random() * W(), y: Math.random() * H(),
        radius: Math.random() * 1.3 + 0.2, fill: "#cfe0ff",
        opacity: Math.random() * 0.6 + 0.15,
      }));
    }
    starL.draw();
  }

  function noteNode(n) {
    const g = new Konva.Group({ id: "n" + n.id });
    const dot = new Konva.Circle({ radius: 4, fill: "#bfe0ff", shadowColor: "#7fd9ff", shadowBlur: 12 });
    const label = new Konva.Text({
      text: n.title, fontFamily: "EB Garamond, serif", fontStyle: "italic",
      fontSize: 13, fill: "#eaf2ff", x: 9, y: -8, opacity: 0,
      shadowColor: "#000", shadowBlur: 6,
    });
    g.add(dot); g.add(label);
    g.on("mouseenter", () => { label.opacity(1); dot.radius(6); dot.fill("#ffffff"); document.body.style.cursor = "pointer"; bodyL.batchDraw(); });
    g.on("mouseleave", () => { label.opacity(0); dot.radius(4); dot.fill("#bfe0ff"); document.body.style.cursor = "default"; bodyL.batchDraw(); });
    g.on("click tap", () => { window.location = "/notes/" + n.id + "/"; });
    allNotes.push({ node: g, title: (n.title || "").toLowerCase() });
    return g;
  }

  fetch("/notes/canvas/data/").then((r) => r.json()).then((d) => {
    cx = W() / 2; cy = H() / 2;
    const maxR = Math.min(W(), H()) / 2 - 50;

    // core (the household sun)
    const core = new Konva.Group({ x: cx, y: cy });
    core.add(new Konva.Circle({
      radius: 30,
      fillRadialGradientStartPoint: { x: 0, y: 0 }, fillRadialGradientEndPoint: { x: 0, y: 0 },
      fillRadialGradientStartRadius: 0, fillRadialGradientEndRadius: 32,
      fillRadialGradientColorStops: [0, "#ffffff", 0.35, "#ffe7a8", 0.75, "#ffb978", 1, "rgba(255,150,90,0)"],
      shadowColor: "#ffce8a", shadowBlur: 55,
    }));
    bodyL.add(core);

    const notes = d.notes, fold = d.folders;
    const byFolder = {};
    notes.forEach((n) => { if (n.folder) (byFolder[n.folder] = byFolder[n.folder] || []).push(n); });
    const free = notes.filter((n) => !n.folder);

    // folders orbit the core, each carrying its notes as moons
    const ringRadii = [];
    const folders = fold.map((f, i) => {
      const r = 110 + (i + 1) * Math.max(70, (maxR * 0.55) / Math.max(1, fold.length));
      ringRadii.push(r);
      const g = new Konva.Group();
      g.add(new Konva.Circle({ radius: 15, fill: "rgba(150,180,255,.55)", stroke: "#bcd0ff", strokeWidth: 1, shadowColor: "#9bbcff", shadowBlur: 20 }));
      g.add(new Konva.Text({ text: f.name, fontFamily: "EB Garamond, serif", fontStyle: "italic", fontSize: 14, fill: "#cfe0ff", width: 130, align: "center", x: -65, y: 20 }));
      bodyL.add(g);
      const kids = byFolder[f.id] || [];
      const moons = kids.map((n, j) => {
        const node = noteNode(n); bodyL.add(node);
        return { node, r: 32 + (j % 3) * 13, ang: (j / Math.max(1, kids.length)) * TAU, spd: 0.5 + (j % 3) * 0.18 };
      });
      return { f, g, r, ang: (i / Math.max(1, fold.length)) * TAU + 0.4, spd: 0.16 - i * 0.02, moons };
    });

    // loose notes — an outer drifting belt (golden-angle spread)
    const beltBase = (ringRadii.length ? Math.max(...ringRadii) : 120) + 64;
    const freeNotes = free.map((n, i) => {
      const node = noteNode(n); bodyL.add(node);
      const ring = i % 3;
      return { node, r: beltBase + ring * 44, ang: i * 2.3999, spd: 0.09 + ring * 0.018 };
    });

    // faint orbit rings
    const rings = [...new Set(ringRadii.map((r) => Math.round(r)))].concat([beltBase, beltBase + 44, beltBase + 88]);
    rings.forEach((r) => orbitL.add(new Konva.Circle({ x: cx, y: cy, radius: r, stroke: "#2a3a5e", strokeWidth: 1, opacity: 0.45 })));
    orbitL.draw();
    stars();

    // fit everything into view initially
    const maxUsed = Math.max(beltBase + 88, ...folders.map((fo) => fo.r + 60));
    const target = Math.min(W(), H()) / 2 - 16;
    if (maxUsed > target) {
      const k = target / maxUsed;
      stage.scale({ x: k, y: k });
      stage.position({ x: W() / 2 - cx * k, y: H() / 2 - cy * k });
    }

    const anim = new Konva.Animation((frame) => {
      const t = frame.time / 1000;
      folders.forEach((fo) => {
        const a = fo.ang + fo.spd * t;
        const fx = cx + fo.r * Math.cos(a), fy = cy + fo.r * Math.sin(a);
        fo.g.position({ x: fx, y: fy });
        fo.moons.forEach((m) => { const ma = m.ang + m.spd * t; m.node.position({ x: fx + m.r * Math.cos(ma), y: fy + m.r * Math.sin(ma) }); });
      });
      freeNotes.forEach((fn) => { const a = fn.ang + fn.spd * t; fn.node.position({ x: cx + fn.r * Math.cos(a), y: cy + fn.r * Math.sin(a) }); });
      const pulse = 1 + 0.05 * Math.sin(t * 1.4);
      core.scale({ x: pulse, y: pulse });
    }, bodyL);
    anim.start();
  });

  // zoom
  stage.on("wheel", (e) => {
    e.evt.preventDefault();
    const s = stage.scaleX(), ns = e.evt.deltaY > 0 ? s / 1.08 : s * 1.08;
    const pt = stage.getPointerPosition(), to = { x: (pt.x - stage.x()) / s, y: (pt.y - stage.y()) / s };
    stage.scale({ x: ns, y: ns }); stage.position({ x: pt.x - to.x * ns, y: pt.y - to.y * ns }); stage.batchDraw();
  });

  // search → highlight matches, dim the rest
  const search = document.getElementById("search");
  if (search) search.addEventListener("input", () => {
    const q = search.value.toLowerCase();
    allNotes.forEach(({ node, title }) => node.opacity(!q || title.includes(q) ? 1 : 0.12));
    bodyL.batchDraw();
  });
  window.addEventListener("resize", () => { stage.width(W()); stage.height(H()); stars(); });
})();
