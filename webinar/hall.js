import * as THREE from "three";
const canvas = document.getElementById("gl");
const hero = document.querySelector(".hero");
const copy = document.querySelector(".hero-copy");
const cue = document.querySelector(".cue");
const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
const small = () => innerWidth < 760;
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false });
} catch (e) {
  document.documentElement.classList.add("no-gl");
  throw e;
}
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
const L = new THREE.TextureLoader();
const sfx = small() ? "_m.webp" : ".webp";
const load = (src, srgb) => {
  const t = L.load(src);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  t.minFilter = THREE.LinearFilter;
  t.generateMipmaps = false;
  return t;
};
const uni = {
  closed: { value: load(new URL("assets/img/hall_closed", import.meta.url).href + sfx, true) },
  opened: { value: load(new URL("assets/img/hall_open", import.meta.url).href + sfx, true) },
  dClosed: { value: load(new URL("assets/img/depth_closed.png", import.meta.url).href) },
  dOpen: { value: load(new URL("assets/img/depth_open.png", import.meta.url).href) },
  open: { value: 0 },
  zoom: { value: 1 },
  glow: { value: 0 },
  mouse: { value: new THREE.Vector2() },
  focus: { value: new THREE.Vector2(0.275, 0.5) },
  cover: { value: new THREE.Vector2(1, 1) },
  shift: { value: new THREE.Vector2(0, 0) },
  time: { value: 0 }
};
const mat = new THREE.ShaderMaterial({
  uniforms: uni,
  vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }",
  fragmentShader: `
    varying vec2 vUv;
    uniform sampler2D closed, opened, dClosed, dOpen;
    uniform float open, zoom, glow, time;
    uniform vec2 mouse, focus, cover, shift;
    void main(){
      float k = clamp((zoom - 1.0) / 2.0, 0.0, 1.0);
      vec2 c = mix(shift + 0.5 * cover, focus, k * k * (3.0 - 2.0 * k));
      vec2 uv = c + (vUv - 0.5) * cover / zoom;
      vec2 p = uv;
      for (int i = 0; i < 3; i++) {
        float d = mix(texture2D(dClosed, p).r, texture2D(dOpen, p).r, open);
        p = uv + mouse * (d - 0.55) * 0.028 / (zoom * zoom);
      }
      vec3 a = texture2D(closed, p).rgb;
      vec3 b = texture2D(opened, p).rgb;
      vec3 col = mix(a, b, smoothstep(0.0, 1.0, open));
      vec2 q = (p - vec2(focus.x, 0.47)) * vec2(1.0, 0.55);
      float g = exp(-dot(q, q) * 22.0) * glow;
      col += vec3(0.55, 0.98, 0.92) * g * 0.9;
      col = mix(col, vec3(0.839, 0.922, 0.894), smoothstep(0.72, 0.97, glow));
      gl_FragColor = vec4(col, 1.0);
      #include <colorspace_fragment>
    }`
});
const scene = new THREE.Scene();
scene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat));
const cam = new THREE.Camera();
const IMG = 2e3 / 1125;
function layout() {
  const w = canvas.clientWidth || innerWidth, h = canvas.clientHeight || innerHeight;
  renderer.setSize(w, h, false);
  const s = w / h;
  if (s > IMG) {
    uni.cover.value.set(1, IMG / s);
  } else {
    uni.cover.value.set(s / IMG, 1);
  }
  const c = uni.cover.value;
  const fx = small() ? 0.3 : 0.5;
  uni.shift.value.set(Math.min(1 - c.x, Math.max(0, fx - c.x / 2)), (1 - c.y) * 0.62);
}
addEventListener("resize", layout);
layout();
const m = { x: 0, y: 0, tx: 0, ty: 0 };
addEventListener("pointermove", (e) => {
  m.tx = e.clientX / innerWidth * 2 - 1;
  m.ty = 1 - e.clientY / innerHeight * 2;
}, { passive: true });
addEventListener("deviceorientation", (e) => {
  if (e.gamma == null) return;
  m.tx = Math.max(-1, Math.min(1, e.gamma / 20));
  m.ty = Math.max(-1, Math.min(1, (45 - e.beta) / 25));
}, { passive: true });
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const ease = (p, a, b) => {
  const t = clamp((p - a) / (b - a));
  return t * t * (3 - 2 * t);
};
const prog = () => {
  const r = hero.getBoundingClientRect();
  return clamp(-r.top / r.height);
};
const t0 = performance.now();
let sp = 0, last = performance.now();
function frame(now) {
  const dt = Math.min((now - last) / 1e3, 0.05);
  last = now;
  sp += ((reduce ? 0 : prog()) - sp) * Math.min(1, dt * 7);
  const t = now / 1e3, idle = reduce ? 0 : 1;
  const still = 1;
  m.x += ((m.tx + Math.sin(t * 0.35) * 0.25 * idle) * still - m.x) * 0.05;
  m.y += ((m.ty + Math.cos(t * 0.28) * 0.15 * idle) * still - m.y) * 0.05;
  uni.mouse.value.set(m.x, m.y);
  uni.time.value = t;
  const ct = ((now - t0) / 1e3 - 0.9 + 100) % 10;
  const ot = reduce ? 1 : ease(ct, 0, 2.3) - ease(ct, 6.5, 8.6);
  uni.open.value = ot;
  uni.glow.value = ot * 0.42;
  uni.zoom.value = 1 + ease(sp, 0, 1) * 0.18;
  uni.focus.value.set(0.272, 0.46);
  renderer.render(scene, cam);
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
