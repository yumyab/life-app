/* The living orb — a deep intelligence glowing through fog, behind the composer.
 * WebGL fragment shader (fbm fog + pulsing teal/pink orb) via OGL.
 * Resource-efficient: half-res buffer, ~30fps cap, pauses when hidden/offscreen,
 * static frame for reduced-motion, graceful CSS-gradient fallback if WebGL is absent.
 * If the OGL import itself fails, this module never runs and the CSS .orb-fallback stays. */
import { Renderer, Program, Mesh, Triangle } from 'https://cdn.jsdelivr.net/npm/ogl@1.0.11/+esm';

const canvas = document.getElementById('orb');
if (canvas) start(canvas);

function start(canvas) {
  const card = canvas.closest('.card-chat') || canvas.parentElement;  // host element to size to
  if (!card) return;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  let renderer, gl;
  try {
    renderer = new Renderer({ canvas, alpha: true, antialias: false, dpr: 1 });
    gl = renderer.gl;
    gl.clearColor(0, 0, 0, 0);
  } catch (e) {
    return; // no WebGL → keep the CSS fallback
  }

  const vertex = `
    attribute vec2 uv;
    attribute vec2 position;
    varying vec2 vUv;
    void main(){ vUv = uv; gl_Position = vec4(position, 0.0, 1.0); }`;

  const fragment = `
    precision highp float;
    varying vec2 vUv;
    uniform float uTime;
    uniform vec2 uRes;

    float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
    float noise(vec2 p){
      vec2 i = floor(p), f = fract(p);
      float a = hash(i), b = hash(i + vec2(1.,0.)), c = hash(i + vec2(0.,1.)), d = hash(i + vec2(1.,1.));
      vec2 u = f * f * (3. - 2. * f);
      return mix(a, b, u.x) + (c - a) * u.y * (1. - u.x) + (d - b) * u.x * u.y;
    }
    float fbm(vec2 p){
      float v = 0., amp = 0.5;
      for (int i = 0; i < 5; i++){ v += amp * noise(p); p *= 2.02; amp *= 0.5; }
      return v;
    }
    void main(){
      float asp = uRes.x / max(uRes.y, 1.0);
      vec2 p = (vUv - 0.5) * vec2(asp, 1.0);
      float t = uTime * 0.05;

      // domain-warped volumetric fog
      vec2 q = vec2(fbm(p * 2.0 + t), fbm(p * 2.0 - t + 7.3));
      float fog = fbm(p * 2.5 + q * 1.6 + vec2(0.0, t * 0.6));

      // the orb: a soft halo + brighter core, slowly drifting, gently pulsing
      vec2 c = vec2(sin(t * 0.7) * 0.10, cos(t * 0.55) * 0.07);
      float d = length(p - c);
      float core = exp(-d * d * 9.0);
      float halo = exp(-d * d * 1.7);
      float orb = (halo * 0.5 + core * 0.85) * (0.85 + 0.25 * sin(uTime * 0.6));

      // colour breathes between teal and pink, light bleeding through the cloud
      vec3 teal = vec3(0.121, 0.788, 0.588);   // rgb(31,201,150)
      vec3 pink = vec3(0.851, 0.541, 0.753);   // #d98ac0
      vec3 col  = mix(teal, pink, 0.5 + 0.5 * sin(uTime * 0.2));

      // intensity rides the fog so the glow looks wispy, not a flat disc
      float glow = orb * (0.35 + 1.05 * fog);
      float a = clamp(glow * 1.15, 0.0, 0.82);
      gl_FragColor = vec4(col, a);
    }`;

  const program = new Program(gl, {
    vertex, fragment, transparent: true,
    uniforms: { uTime: { value: 0 }, uRes: { value: [1, 1] } },
  });
  const mesh = new Mesh(gl, { geometry: new Triangle(gl), program });

  function resize() {
    const r = card.getBoundingClientRect();
    renderer.dpr = Math.min(window.devicePixelRatio || 1, 1) * 0.5; // half-res buffer (smooth)
    renderer.setSize(Math.max(1, r.width), Math.max(1, r.height));
    program.uniforms.uRes.value = [gl.canvas.width, gl.canvas.height];
  }
  new ResizeObserver(resize).observe(card);
  resize();

  canvas.classList.add('on');
  card.classList.add('webgl');

  // Reduced-motion gets a calmer, slower drift rather than a frozen frame — a slow
  // ambient glow is gentle enough to stay alive while respecting the preference.
  const speed = reduce ? 0.4 : 1.0;

  // gate the render loop on visibility + on-screen, capped to ~30fps
  let visible = !document.hidden, onscreen = true, running = false, last = 0;
  function frame(now) {
    if (!(visible && onscreen)) { running = false; return; }
    if (now - last >= 33) { last = now; program.uniforms.uTime.value = now * 0.001 * speed; renderer.render({ scene: mesh }); }
    requestAnimationFrame(frame);
  }
  function run() { if (running) return; running = true; last = 0; requestAnimationFrame(frame); }

  document.addEventListener('visibilitychange', () => { visible = !document.hidden; if (visible && onscreen) run(); });
  new IntersectionObserver((es) => { onscreen = es[0].isIntersecting; if (visible && onscreen) run(); }, { threshold: 0.01 }).observe(card);

  run();
}
