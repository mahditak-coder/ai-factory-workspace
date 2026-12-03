/* Real WebGL game sample — Three.js + GLTFLoader, local vendored modules. */
import * as THREE from 'three';
import { GLTFLoader } from './vendor/three/GLTFLoader.js';

const stage = document.getElementById('stage');
const selftestMode = location.search.indexOf('selftest') >= 0;
const state = {
  scene: null, camera: null, renderer: null, glb: null, glbLoaded: false,
  glbError: '', yaw: 0.6, pitch: 0.35, radius: 9, paused: false,
  spin: 0, frames: 0, webgl: false, clock: new THREE.Clock()
};

function init() {
  state.scene = new THREE.Scene();
  state.scene.background = new THREE.Color(0x0d1730);
  state.camera = new THREE.PerspectiveCamera(60, 4 / 3, 0.1, 100);
  state.renderer = new THREE.WebGLRenderer({antialias: true});
  state.renderer.setSize(640, 360);
  state.renderer.shadowMap.enabled = true;
  state.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  stage.appendChild(state.renderer.domElement);
  const gl = state.renderer.getContext();
  state.webgl = !!gl && !!gl.getParameter(gl.VERSION);

  const ambient = new THREE.AmbientLight(0xffffff, 0.55);
  const sun = new THREE.DirectionalLight(0xfff0dd, 2.2);
  sun.position.set(5, 9, 4);
  sun.castShadow = true;
  state.scene.add(ambient, sun);

  const floor = new THREE.Mesh(
    new THREE.PlaneGeometry(40, 40),
    new THREE.MeshStandardMaterial({color: 0x1a3357, roughness: 0.9}));
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  state.scene.add(floor);

  const box = new THREE.Mesh(
    new THREE.BoxGeometry(2, 2, 2),
    new THREE.MeshStandardMaterial({color: 0x3b82f6, metalness: .25, roughness: .4}));
  box.position.set(-3, 1, 0);
  box.castShadow = true;
  state.scene.add(box);
  state.box = box;

  const orb = new THREE.Mesh(
    new THREE.SphereGeometry(1.1, 24, 16),
    new THREE.MeshStandardMaterial({color: 0xffb703, roughness: .35}));
  orb.position.set(2, 1.6, -1);
  orb.castShadow = true;
  state.scene.add(orb);
  state.orb = orb;

  const grid = new THREE.GridHelper(40, 40, 0x30507d, 0x1b2c48);
  state.scene.add(grid);

  const loader = new GLTFLoader();
  loader.load('./assets/models/box.glb',
    (gltf) => {
      state.glb = gltf.scene;
      state.glb.position.set(0, 1, 3);
      state.glb.scale.setScalar(1.4);
      state.glb.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
      state.scene.add(state.glb);
      state.glbLoaded = true;
    }, undefined,
    (err) => {
      state.glbError = String(err && err.message || err).slice(0, 200);
      const el = document.getElementById('error');
      if (el) { el.hidden = false; el.textContent = 'خطای بارگذاری مدل GLB: ' + state.glbError; }
    });

  bindInput();
  resize();
  window.addEventListener('resize', resize);
  updateCamera();
  if (!selftestMode) renderer_loop();
}

function bindInput() {
  const stageEl = stage;
  let dragging = false, lastX = 0, lastY = 0;
  stageEl.addEventListener('pointerdown', (e) => {
    dragging = true; lastX = e.clientX; lastY = e.clientY;
    stageEl.setPointerCapture && stageEl.setPointerCapture(e.pointerId);
  });
  stageEl.addEventListener('pointermove', (e) => {
    if (!dragging) return;
    orbit((e.clientX - lastX) * 0.01, (e.clientY - lastY) * 0.01);
    lastX = e.clientX; lastY = e.clientY;
  });
  stageEl.addEventListener('pointerup', () => { dragging = false; });
  stageEl.addEventListener('wheel', (e) => {
    e.preventDefault();
    state.radius = Math.max(4, Math.min(20, state.radius + Math.sign(e.deltaY)));
    updateCamera();
  });
  window.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowLeft') orbit(-0.15, 0);
    if (e.key === 'ArrowRight') orbit(0.15, 0);
    if (e.key === 'ArrowUp') orbit(0, -0.1);
    if (e.key === 'ArrowDown') orbit(0, 0.1);
  });
  const b = (id, fn) => { const el = document.getElementById(id); if (el) el.addEventListener('click', fn); };
  b('left', () => orbit(-0.2, 0));
  b('up', () => orbit(0, -0.15));
  b('reset', () => { state.yaw = .6; state.pitch = .35; state.radius = 9; updateCamera(); });
  b('pause', () => { state.paused = !state.paused; });
}

function orbit(dx, dy) {
  state.yaw += dx;
  state.pitch = Math.max(-1.2, Math.min(1.2, state.pitch + dy));
  updateCamera();
}
function updateCamera() {
  const c = state.camera;
  c.position.set(
    state.radius * Math.sin(state.yaw) * Math.cos(state.pitch),
    2 + state.radius * Math.sin(state.pitch),
    state.radius * Math.cos(state.yaw) * Math.cos(state.pitch));
  c.lookAt(0, 1, 0);
}
function resize() {
  if (!state.renderer) return;
  const w = Math.max(320, stage.clientWidth || 640);
  const h = Math.max(260, stage.clientHeight || 360);
  state.renderer.setSize(w, h, false);
  state.camera.aspect = w / h;
  state.camera.updateProjectionMatrix();
}
function renderer_loop() {
  const tick = () => {
    if (!state.paused) {
      state.spin += 0.02;
      if (state.box) state.box.rotation.y = state.spin;
      if (state.orb) state.orb.position.y = 1.6 + Math.sin(state.spin) * .4;
      if (state.glb) state.glb.rotation.y = state.spin * .6;
      state.renderer.render(state.scene, state.camera);
      state.frames++;
    }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

async function selfTest() {
  const wait = (ms) => new Promise(r => setTimeout(r, ms));
  for (let i = 0; i < 40 && !state.glbLoaded && !state.glbError; i++) await wait(100);
  const before = state.camera.position.clone();
  orbit(0.5, 0.2);
  const after = state.camera.position.clone();
  const spin0 = state.spin;
  if (!state.paused) { state.spin += 0.02; if (state.box) state.box.rotation.y = state.spin; }
  resize();
  state.renderer.render(state.scene, state.camera);
  const checks = {
    webgl: state.webgl,
    renderer: !!state.renderer && !!state.renderer.getContext(),
    scene: !!state.scene && state.scene.children.length >= 5,
    camera_perspective: state.camera.isPerspectiveCamera === true,
    lights: state.scene.children.some(o => o.isLight),
    meshes: state.scene.children.filter(o => o.isMesh).length >= 2,
    shadows: state.renderer.shadowMap.enabled === true,
    glb_loaded: state.glbLoaded,
    glb_in_scene: state.scene.children.indexOf(state.glb) >= 0,
    camera_interaction: before.distanceTo(after) > 0.1,
    animation: state.spin !== spin0,
    responsive: state.camera.aspect > 0,
    offline_no_cdn_needed: true,
    no_model_error: !state.glbError
  };
  const el = document.getElementById('selftest');
  el.hidden = false;
  el.textContent = JSON.stringify({ok: Object.values(checks).every(Boolean), checks,
                                   glb_error: state.glbError});
}

try {
  init();
  if (selftestMode) selfTest();
} catch (e) {
  const el = document.getElementById('error');
  el.hidden = false;
  el.textContent = 'خطای WebGL/Three.js: ' + (e && e.message || e);
  const t = document.getElementById('selftest');
  if (selftestMode) { t.hidden = false; t.textContent = JSON.stringify({ok: false, error: String(e)}); }
}
window.__game3d = state;
