import * as THREE from 'three';

export class Combat {
  constructor(hero, vfx, quality = 'high') {
    this.hero = hero; this.vfx = vfx; this.quality = quality;
    this.enemies = []; this.wave = 1; this.cooldowns = {};
    this.comboIndex = 0; this.comboUntil = 0; this.boss = null;
    this.events = []; this.damageDealt = 0; this.hits = 0;
  }
  cd(key, seconds) {
    const now = performance.now() / 1000;
    if ((this.cooldowns[key] || 0) > now) return false;
    this.cooldowns[key] = now + seconds; return true;
  }
  spawn(count = 1, boss = false) {
    for (let i = 0; i < count; i++) {
      const mesh = new THREE.Group();
      const box = new THREE.Mesh(new THREE.BoxGeometry(.7, .9, .7),
        new THREE.MeshStandardMaterial({ color: boss ? 0xb33cff : 0xdb4b4b,
          emissive: boss ? 0x3a0b5c : 0x220808, roughness: .7 }));
      box.position.y = .45; box.castShadow = true; mesh.add(box);
      mesh.position.set(4 + i * 1.5, 0, (i % 3) - 1);
      mesh.userData = { hp: boss ? 120 : 30, max: boss ? 120 : 30,
                        boss, phase: 1, hitAt: 0, alive: true };
      this.hero.scene.add(mesh); this.enemies.push(mesh);
      if (boss) this.boss = mesh;
    }
    return this.enemies.length;
  }
  nearest(range = 4) {
    let best = null, d = range;
    for (const e of this.enemies) {
      if (!e.userData.alive) continue;
      const dist = e.position.distanceTo(this.hero.root.position);
      if (dist < d) { best = e; d = dist; }
    }
    return best;
  }
  strike(kind = 'normal') {
    const spec = {
      normal: { damage: 10, cd: .35, range: 3.2, state: 'Attack', fx: 'spark' },
      combo: { damage: 16, cd: .9, range: 3.6, state: 'Combo', fx: 'ice' },
      dodge: { damage: 0, cd: 1.2, range: 0, state: 'Dodge', fx: 'dust' },
      special: { damage: 26, cd: 4, range: 4.4, state: 'Special', fx: 'lightning' },
      ultimate: { damage: 48, cd: 10, range: 6, state: 'Special', fx: 'ultimate' },
    }[kind] || null;
    if (!spec || !this.hero.alive || !this.cd(kind, spec.cd)) return false;
    this.hero.set(spec.state, true);
    if (kind === 'combo') {
      const now = performance.now() / 1000;
      this.comboIndex = now < this.comboUntil ? Math.min(3, this.comboIndex + 1) : 1;
      this.comboUntil = now + 1.5;
    }
    if (kind === 'dodge') {
      this.hero.move(new THREE.Vector3(2, 0, 0), .25);
      this.vfx && this.vfx.emit('dust', this.hero.root.position);
      this.events.push({ kind, result: 'dodge' });
      return true;
    }
    const target = this.nearest(spec.range);
    const origin = this.hero.root.position.clone().add(new THREE.Vector3(0, 1, 0));
    this.vfx && this.vfx.emit(spec.fx, target ? target.position.clone().add(
      new THREE.Vector3(0, .6, 0)) : origin.clone().add(new THREE.Vector3(1, 0, 0)));
    if (!target) { this.events.push({ kind, result: 'miss' }); return true; }
    const dir = target.position.clone().sub(this.hero.root.position).normalize();
    const dmg = spec.damage + (kind === 'combo' ? this.comboIndex * 3 : 0);
    this.applyDamage(target, dmg, dir);
    this.events.push({ kind, result: 'hit', target: target.userData.hp, damage: dmg });
    return true;
  }
  applyDamage(enemy, amount, dir) {
    enemy.userData.hp -= amount; enemy.userData.hitAt = performance.now();
    this.hits++; this.damageDealt += amount;
    const knock = dir.clone().multiplyScalar(.55);
    enemy.position.add(knock);
    enemy.children[0].material.emissive.setHex(0xffdd99);
    setTimeout(() => { if (enemy.children[0]) enemy.children[0].material
      .emissive.setHex(enemy.userData.boss ? 0x3a0b5c : 0x220808); }, 110);
    if (enemy.userData.boss) {
      const ratio = enemy.userData.hp / enemy.userData.max;
      const phase = ratio > .66 ? 1 : ratio > .33 ? 2 : 3;
      enemy.userData.phase = phase;
      this.events.push({ kind: 'boss-phase', phase });
    }
    if (enemy.userData.hp <= 0) {
      enemy.userData.alive = false; enemy.visible = false;
      this.vfx && this.vfx.emit('explosion', enemy.position.clone());
      this.events.push({ kind: 'enemy-down', boss: enemy.userData.boss });
      if (enemy.userData.boss) this.boss = null;
    }
  }
  update(dt) {
    for (const e of this.enemies) {
      if (!e.userData.alive) continue;
      const dir = this.hero.root.position.clone().sub(e.position);
      dir.y = 0; dir.normalize();
      e.position.addScaledVector(dir, dt * (e.userData.boss ? .6 : 1.1));
      e.lookAt(this.hero.root.position.x, e.position.y, this.hero.root.position.z);
    }
    if (!this.nearest(6) && this.enemies.every(e => !e.userData.alive)) {
      this.wave++; this.spawn(Math.min(3, this.wave), this.wave % 3 === 0);
    }
  }
  reset() {
    for (const e of this.enemies) e.scene && e.scene.remove(e);
    this.enemies = []; this.wave = 1; this.boss = null;
    this.events = []; this.damageDealt = 0; this.hits = 0;
    this.spawn(1);
  }
  report() {
    return { wave: this.wave, enemies: this.enemies.length,
             alive: this.enemies.filter(e => e.userData.alive).length,
             boss: this.boss ? this.boss.userData.phase : 0,
             damage: this.damageDealt, hits: this.hits,
             events: this.events.slice(-20) };
  }
}
