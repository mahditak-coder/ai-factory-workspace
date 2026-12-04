import * as THREE from 'three';
import { GLTFLoader } from '../vendor/three/GLTFLoader.js';

export const STATES = ['Idle', 'Walk', 'Run', 'Attack', 'Combo', 'Hit',
                       'Dodge', 'Jump', 'Death', 'Special'];

export class Character {
  constructor(scene, modelPath, quality = 'high') {
    this.scene = scene; this.root = new THREE.Group(); scene.add(this.root);
    this.state = 'Idle'; this.stateTime = 0; this.clips = {}; this.mixer = null;
    this.action = null; this.loaded = false; this.procedural = true;
    this.velocity = new THREE.Vector3(); this.facing = 0; this.hp = 100;
    this.alive = true; this.knockback = new THREE.Vector3();
    const loader = new GLTFLoader();
    loader.load(modelPath, (gltf) => {
      this.model = gltf.scene; this.root.add(this.model);
      this.model.traverse(o => { if (o.isMesh) { o.castShadow = quality !== 'low';
        o.receiveShadow = true; } });
      for (const c of gltf.animations || []) this.clips[c.name] = c;
      if (Object.keys(this.clips).length) {
        this.mixer = new THREE.AnimationMixer(this.model);
        this.action = this.mixer.clipAction(Object.values(this.clips)[0]);
        this.action.play(); this.procedural = false;
      }
      this.loaded = true;
    }, undefined, () => { this.loaded = true; });
  }
  set(next, force = false) {
    if (!STATES.includes(next)) return false;
    if (next === this.state && !force) return false;
    this.state = next; this.stateTime = 0;
    const clip = this.clips[next] || this.clips[next.toLowerCase()] ||
      this.clips[Object.keys(this.clips).find(k => k.toLowerCase().startsWith(
        next.toLowerCase()))];
    if (this.mixer && clip) {
      const a = this.mixer.clipAction(clip);
      if (this.action !== a) {
        if (this.action) this.action.fadeOut(.12);
        a.reset().fadeIn(.12).play(); this.action = a;
      }
    }
    return true;
  }
  update(dt, input) {
    this.stateTime += dt;
    if (this.mixer) this.mixer.update(dt);
    const moving = input && (Math.abs(input.x) + Math.abs(input.y) > .15);
    if (this.alive && !['Attack', 'Combo', 'Hit', 'Dodge', 'Jump', 'Death',
                        'Special'].includes(this.state)) {
      this.set(moving ? (input.run ? 'Run' : 'Walk') : 'Idle');
    }
    if (this.procedural && this.model) {
      const t = this.stateTime;
      const bob = this.state === 'Idle' ? Math.sin(t * 2) * .04 :
        Math.sin(t * 9) * .09;
      this.model.position.y = bob;
      this.model.rotation.y = this.facing + (this.state === 'Attack' ?
        Math.sin(t * 12) * .35 : 0);
      if (this.state === 'Hit') this.model.rotation.z = Math.sin(t * 24) * .2;
      else this.model.rotation.z = 0;
      if (this.state === 'Dodge') this.model.scale.setScalar(.82);
      else this.model.scale.setScalar(1);
      if (this.state === 'Death') this.model.rotation.x = Math.min(Math.PI / 2, t * 2);
      else this.model.rotation.x = 0;
    } else if (this.model) {
      this.model.rotation.y = this.facing;
    }
    if (this.knockback.lengthSq() > .0001) {
      this.root.position.addScaledVector(this.knockback, dt);
      this.knockback.multiplyScalar(Math.max(0, 1 - dt * 8));
    }
    return this.root.position;
  }
  move(v, dt) {
    this.root.position.addScaledVector(v, dt);
    this.root.position.y = Math.max(0, this.root.position.y);
  }
  damage(amount, dir) {
    if (!this.alive) return false;
    this.hp = Math.max(0, this.hp - amount);
    this.knockback.copy(dir || new THREE.Vector3()).multiplyScalar(2.4);
    if (this.hp <= 0) { this.alive = false; this.set('Death', true); }
    else this.set('Hit', true);
    return true;
  }
  reset() {
    this.hp = 100; this.alive = true; this.root.position.set(0, 0, 0);
    this.set('Idle', true);
  }
}
