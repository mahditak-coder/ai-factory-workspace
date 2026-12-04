import * as THREE from 'three';

const PRESETS = {
  spark:   { color: 0xffd166, count: 12, speed: 3.2, life: .45, size: .12 },
  ice:     { color: 0x8fd8ff, count: 14, speed: 2.4, life: .7, size: .14 },
  lightning:{ color: 0xa9c8ff, count: 18, speed: 5.0, life: .35, size: .1 },
  fire:    { color: 0xff7b3d, count: 20, speed: 2.0, life: .9, size: .18 },
  magic:   { color: 0xc17bff, count: 16, speed: 2.8, life: .8, size: .15 },
  smoke:   { color: 0x9aa5b5, count: 10, speed: 1.1, life: 1.2, size: .22 },
  dust:    { color: 0xcbb89a, count: 10, speed: 1.4, life: .6, size: .14 },
  explosion:{ color: 0xff9d5c, count: 26, speed: 4.2, life: .8, size: .2 },
  ultimate:{ color: 0xffd1fa, count: 40, speed: 5.5, life: 1.1, size: .24 },
};

export class VFX {
  constructor(scene, quality = 'high') {
    this.scene = scene; this.quality = quality; this.active = [];
    this.emitted = 0; this.maxParticles = quality === 'low' ? 30 : 120;
    this.pool = [];
    for (let i = 0; i < this.maxParticles; i++) {
      const m = new THREE.Mesh(new THREE.SphereGeometry(.08, 5, 4),
        new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true }));
      m.visible = false; scene.add(m);
      this.pool.push({ mesh: m, life: 0, vel: new THREE.Vector3() });
    }
  }
  emit(kind, position) {
    const p = PRESETS[kind] || PRESETS.spark;
    const count = Math.min(this.quality === 'low' ? Math.ceil(p.count / 3) :
      this.quality === 'medium' ? Math.ceil(p.count / 2) : p.count, 40);
    let spawned = 0;
    for (const slot of this.pool) {
      if (slot.life > 0) continue;
      slot.life = p.life; slot.mesh.visible = true;
      slot.mesh.position.copy(position);
      slot.mesh.material.color.setHex(p.color);
      slot.mesh.scale.setScalar(p.size / .08);
      slot.vel.set((Math.random() - .5) * p.speed,
        Math.random() * p.speed, (Math.random() - .5) * p.speed);
      this.emitted++; spawned++;
      if (spawned >= count) break;
    }
    return spawned;
  }
  update(dt) {
    let live = 0;
    for (const s of this.pool) {
      if (s.life <= 0) continue;
      s.life -= dt; live++;
      if (s.life <= 0) { s.mesh.visible = false; continue; }
      s.mesh.position.addScaledVector(s.vel, dt);
      s.vel.y -= dt * 3;
      s.mesh.material.opacity = Math.max(0, Math.min(1, s.life * 2));
    }
    this.live = live;
  }
  setQuality(q) {
    this.quality = q;
    this.maxParticles = q === 'low' ? 30 : q === 'medium' ? 70 : 120;
  }
  report() {
    return { quality: this.quality, emitted: this.emitted,
             live: this.live || 0, max: this.maxParticles,
             presets: Object.keys(PRESETS) };
  }
}
