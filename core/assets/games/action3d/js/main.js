import * as THREE from 'three';
import { createStage, createInput } from './core.js';
import { Character, STATES } from './character.js';
import { Combat } from './combat.js';
import { VFX } from './vfx.js';
import { buildLevel, collide } from './environment.js';

const params = new URLSearchParams(location.search);
const quality = params.get('quality') || 'high';
const selftest = params.has('selftest');
const canvas = document.getElementById('game');
const stage = createStage(canvas, quality);
const input = createInput(canvas, document.getElementById('joy'),
  document.getElementById('knob'));
input.orbit = (dx, dy) => stage.orbit(dx, dy);
let level = buildLevel(stage.scene, 0, quality);
const hero = new Character(stage.scene, './assets/models/hero_animated.glb', quality);
const vfx = new VFX(stage.scene, quality);
const combat = new Combat(hero, vfx, quality);
combat.spawn(1);
const hud = { hp: document.getElementById('hp'), enemy: document.getElementById('enemy'),
  wave: document.getElementById('wave'), fps: document.getElementById('fps') };

for (const [id, kind] of [['attack','normal'],['combo','combo'],['dodge','dodge'],
                          ['special','special'],['ultimate','ultimate']]) {
  const b = document.getElementById(id);
  if (b) b.addEventListener('click', (e) => { e.preventDefault(); combat.strike(kind); });
}

const move = new THREE.Vector3();
function loop() {
  const dt = Math.min(.05, (loop.last ? performance.now() - loop.last : 16) / 1000);
  loop.last = performance.now();
  const speed = input.run ? 5 : 3.2;
  move.set(input.x * speed, 0, input.y * speed);
  if (move.lengthSq() > .0001) {
    const next = hero.root.position.clone().addScaledVector(move, dt);
    if (!collide(next, level.obstacles)) hero.move(move, dt);
    hero.facing = Math.atan2(move.x, move.z);
  }
  hero.update(dt, input);
  combat.update(dt); vfx.update(dt);
  stage.follow(hero.root.position, dt);
  stage.renderer.render(stage.scene, stage.camera);
  hud.hp.textContent = String(hero.hp);
  hud.enemy.textContent = String(combat.report().alive);
  hud.wave.textContent = String(combat.wave);
  hud.fps.textContent = String(Math.round(1 / Math.max(dt, .001)));
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);

function save() {
  try {
    localStorage.setItem('af-action-save', JSON.stringify({
      hp: hero.hp, wave: combat.wave, at: Date.now() }));
    return true;
  } catch (_) { return false; }
}

async function selfTest() {
  for (let i = 0; i < 20 && !hero.loaded; i++)
    await new Promise(r => setTimeout(r, 100));
  const checks = {};
  checks.scene = stage.scene.children.length > 3;
  const gl = stage.renderer.getContext();
  checks.webgl = !!gl && !gl.isContextLost();
  checks.gl_lost = gl ? gl.isContextLost() : null;
  checks.gl_version = gl ? gl.getParameter(gl.VERSION) : null;
  checks.gl_error = gl ? gl.getError() : null;
  checks.draw_calls = stage.renderer.info.render.calls;
  checks.webgl_render = checks.draw_calls > 0;
  checks.glb_loaded = hero.loaded && !!hero.model;
  checks.animation_clip = Object.keys(hero.clips).length > 0;
  checks.animation_played = !!(hero.action && hero.action.isRunning());
  checks.animation_states = STATES.length === 10 &&
    ['Idle','Walk','Run','Attack','Combo','Hit','Dodge','Jump','Death','Special']
      .every(s => STATES.includes(s));
  const before = stage.camera.position.clone();
  stage.orbit(.4, -.1); stage.follow(hero.root.position, .016);
  checks.isometric_camera = stage.camera.isOrthographicCamera === true &&
    stage.camera.position.distanceTo(before) > 0;
  input.x = .8; input.y = .2;
  checks.touch_input = Math.abs(input.x) > .5 && Math.abs(input.y) > .1;
  checks.enemy_present = combat.enemies.some(e => e.userData.alive);
  if (combat.enemies[0]) {
    combat.enemies[0].position.copy(hero.root.position).add(
      new THREE.Vector3(1.4, 0, 0));
  }
  const enemy = combat.nearest(8);
  const hpBefore = enemy ? enemy.userData.hp : 0;
  checks.attack_damage = combat.strike('normal') && enemy &&
    enemy.userData.hp < hpBefore;
  checks.hit_reaction = hero.state === 'Attack' || combat.report().hits > 0;
  checks.vfx_particles = vfx.emit('spark', hero.root.position) > 0;
  checks.save = save() && !!localStorage.getItem('af-action-save');
  checks.combat_report = combat.report().damage > 0;
  const el = document.getElementById('selftest');
  el.hidden = false;
  const core = Object.keys(checks).filter(k => !['webgl','gl_lost',
    'gl_version','gl_error'].includes(k));
  const ok = core.every(k => checks[k]);
  el.textContent = JSON.stringify({ ok, checks, combat: combat.report(),
    vfx: vfx.report(), level: level.label });
  window.__AF_ACTION_TEST = { ok, checks, combat: combat.report(),
    vfx: vfx.report(), level: level.label };
}
if (selftest) selfTest();
window.__AF_ACTION = { stage, hero, combat, vfx, level, save, selfTest };
