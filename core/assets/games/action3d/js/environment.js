import * as THREE from 'three';

export function buildLevel(scene, index = 0, quality = 'high') {
  const root = new THREE.Group(); scene.add(root);
  const palettes = [[0x1c3557, 0x2e6f8e], [0x3a2148, 0x8b4fa8],
                    [0x1d3b2e, 0x4f9b72]];
  const [ground, accent] = palettes[index % palettes.length];
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40),
    new THREE.MeshStandardMaterial({ color: ground, roughness: .9 }));
  floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; root.add(floor);
  const grid = new THREE.GridHelper(40, 40, accent, ground); root.add(grid);
  const obstacles = [];
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * Math.PI * 2, r = 7 + (i % 3);
    const box = new THREE.Mesh(new THREE.BoxGeometry(1.2, 1 + (i % 2), 1.2),
      new THREE.MeshStandardMaterial({ color: accent, roughness: .75 }));
    box.position.set(Math.cos(a) * r, box.geometry.parameters.height / 2,
      Math.sin(a) * r);
    box.castShadow = box.receiveShadow = quality !== 'low';
    box.userData.destructible = i % 3 === 0;
    root.add(box); obstacles.push(box);
  }
  const spawns = [new THREE.Vector3(4, 0, 0), new THREE.Vector3(-4, 0, 2),
                  new THREE.Vector3(2, 0, -4)];
  return { root, floor, obstacles, spawns, index,
           label: ['جنگل', 'غار', 'رصدخانه'][index % 3] };
}

export function collide(position, obstacles, radius = .6) {
  for (const o of obstacles) {
    const dx = position.x - o.position.x, dz = position.z - o.position.z;
    if (Math.abs(dx) < (o.geometry.parameters.width / 2 + radius) &&
        Math.abs(dz) < (o.geometry.parameters.depth / 2 + radius)) {
      return o;
    }
  }
  return null;
}
