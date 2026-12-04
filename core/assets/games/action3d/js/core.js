import * as THREE from 'three';

export function createStage(canvas, quality = 'high') {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: quality !== 'low' });
  renderer.setPixelRatio(quality === 'low' ? 1 : Math.min(devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = quality !== 'low';
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0a1122);
  if (quality !== 'low') scene.fog = new THREE.Fog(0x0a1122, 18, 46);
  const aspect = (canvas.clientWidth || 800) / (canvas.clientHeight || 600);
  const size = quality === 'low' ? 12 : 15;
  const camera = new THREE.OrthographicCamera(
    -size * aspect, size * aspect, size, -size, .1, 200);
  const ambient = new THREE.AmbientLight(0x93a9c8, .65); scene.add(ambient);
  const sun = new THREE.DirectionalLight(0xffe3b0, 2.1);
  sun.position.set(8, 14, 6); sun.castShadow = quality !== 'low';
  sun.shadow.mapSize.set(quality === 'low' ? 512 : 1024,
                         quality === 'low' ? 512 : 1024);
  sun.shadow.camera.left = sun.shadow.camera.bottom = -18;
  sun.shadow.camera.right = sun.shadow.camera.top = 18;
  scene.add(sun);
  const state = { yaw: Math.PI / 4, pitch: .62, distance: 16,
                  target: new THREE.Vector3(), quality };
  function follow(target, dt = .016) {
    state.target.lerp(target, 1 - Math.pow(.0008, dt));
    const r = state.distance;
    const off = new THREE.Vector3(
      Math.cos(state.yaw) * Math.cos(state.pitch) * r,
      Math.sin(state.pitch) * r,
      Math.sin(state.yaw) * Math.cos(state.pitch) * r);
    camera.position.copy(state.target).add(off);
    camera.lookAt(state.target.x, state.target.y + 1, state.target.z);
    sun.target.position.copy(state.target); sun.target.updateMatrixWorld();
  }
  function orbit(dx, dy) {
    state.yaw += dx;
    state.pitch = Math.max(.25, Math.min(1.05, state.pitch + dy));
  }
  function zoom(delta) {
    state.distance = Math.max(8, Math.min(26, state.distance + delta));
  }
  function resize() {
    const w = canvas.clientWidth || innerWidth, h = canvas.clientHeight || innerHeight;
    renderer.setSize(w, h, false);
    const a = w / h;
    camera.left = -size * a; camera.right = size * a;
    camera.top = size; camera.bottom = -size; camera.updateProjectionMatrix();
  }
  window.addEventListener('resize', resize); resize();
  return { renderer, scene, camera, sun, follow, orbit, zoom, resize, state };
}

export function createInput(canvas, joy, knob) {
  const state = { x: 0, y: 0, active: false, cameraId: null, joyId: null,
                  down: null, actions: {} };
  const norm = (v) => Math.max(-1, Math.min(1, v));
  joy.addEventListener('pointerdown', (e) => {
    e.preventDefault(); state.joyId = e.pointerId; joy.setPointerCapture(e.pointerId);
  }, { passive: false });
  joy.addEventListener('pointermove', (e) => {
    if (e.pointerId !== state.joyId) return;
    const r = joy.getBoundingClientRect();
    const dx = e.clientX - r.left - r.width / 2, dy = e.clientY - r.top - r.height / 2;
    state.x = norm(dx / (r.width / 2)); state.y = norm(dy / (r.height / 2));
    state.active = true;
    knob.style.transform = `translate(${state.x * 30}px,${state.y * 30}px)`;
  }, { passive: false });
  const up = (e) => { if (e.pointerId === state.joyId) {
    state.joyId = null; state.x = state.y = 0; state.active = false;
    knob.style.transform = ''; } };
  joy.addEventListener('pointerup', up); joy.addEventListener('pointercancel', up);
  canvas.addEventListener('pointerdown', (e) => {
    if (state.cameraId === null) { state.cameraId = e.pointerId;
      state.down = { x: e.clientX, y: e.clientY }; }
  }, { passive: false });
  canvas.addEventListener('pointermove', (e) => {
    if (e.pointerId !== state.cameraId || !state.down) return;
    const dx = e.clientX - state.down.x, dy = e.clientY - state.down.y;
    state.down = { x: e.clientX, y: e.clientY };
    state.orbit && state.orbit(dx * .006, -dy * .003);
  }, { passive: false });
  const cup = (e) => { if (e.pointerId === state.cameraId) {
    state.cameraId = null; state.down = null; } };
  canvas.addEventListener('pointerup', cup); canvas.addEventListener('pointercancel', cup);
  window.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowLeft') state.x = -1;
    if (e.key === 'ArrowRight') state.x = 1;
    if (e.key === 'ArrowUp') state.y = -1;
    if (e.key === 'ArrowDown') state.y = 1;
  });
  window.addEventListener('keyup', () => { state.x = state.y = 0; });
  return state;
}
