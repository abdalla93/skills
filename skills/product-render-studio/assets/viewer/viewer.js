import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

const canvas = document.getElementById('view');
const loadingEl = document.getElementById('loading');
const fallbackEl = document.getElementById('fallback');
const statsEl = document.getElementById('stats');
const btnReset = document.getElementById('btn-reset');
const btnAuto = document.getElementById('btn-auto');
const btnWire = document.getElementById('btn-wire');
const btnSave = document.getElementById('btn-save');

function showFallback(message) {
  if (loadingEl) loadingEl.hidden = true;
  if (fallbackEl) {
    fallbackEl.hidden = false;
    const p = fallbackEl.querySelector('p');
    if (p && message) p.textContent = message;
  }
}

let renderer;
try {
  renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: false,
    preserveDrawingBuffer: true,
    powerPreference: 'high-performance',
  });
} catch (err) {
  showFallback('This browser could not start WebGL. Open the file in a recent Chrome, Edge, Firefox or Safari with hardware acceleration enabled.');
  throw err;
}

renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();

// Soft vertical studio gradient as the scene background (light neutral).
function makeBackdropTexture() {
  const c = document.createElement('canvas');
  c.width = 8;
  c.height = 512;
  const ctx = c.getContext('2d');
  const g = ctx.createLinearGradient(0, 0, 0, 512);
  g.addColorStop(0, '#f8f7f5');
  g.addColorStop(0.48, '#efeeeb');
  g.addColorStop(1, '#d8d6d2');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 8, 512);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}
scene.background = makeBackdropTexture();

const camera = new THREE.PerspectiveCamera(30, 1, 0.02, 40);

// Soft image-based reflections for the chrome and the satin plastics (stock three.js room).
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
if ('environmentIntensity' in scene) scene.environmentIntensity = 0.62;

// Three-point studio lighting.
scene.add(new THREE.HemisphereLight(0xffffff, 0xcfc8bd, 0.42));

const key = new THREE.DirectionalLight(0xfff4e8, 2.25);
key.position.set(-0.9, 1.9, 1.4);
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
key.shadow.bias = -0.00025;
key.shadow.normalBias = 0.0025;
key.shadow.camera.near = 0.2;
key.shadow.camera.far = 9;
scene.add(key);
scene.add(key.target);

const fill = new THREE.DirectionalLight(0xe8f0ff, 0.55);
fill.position.set(1.6, 0.9, 1.2);
scene.add(fill);

const rim = new THREE.DirectionalLight(0xffffff, 1.05);
rim.position.set(0.7, 1.6, -1.7);
scene.add(rim);

// A low front bounce so the underside of the seat and the chrome base stay readable.
const bounce = new THREE.DirectionalLight(0xfff8ef, 0.28);
bounce.position.set(0.4, -0.6, 1.5);
scene.add(bounce);

const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.dampingFactor = 0.075;
controls.rotateSpeed = 0.9;
controls.zoomSpeed = 0.95;
controls.panSpeed = 0.8;
controls.enableZoom = true;
controls.zoomToCursor = true;
controls.autoRotate = true;
controls.autoRotateSpeed = 1.6;
controls.minPolarAngle = 0.06;
controls.maxPolarAngle = Math.PI * 0.585;

let modelRoot = null;
let modelRadius = 0.5;
let modelHeight = 1;
let homePos = new THREE.Vector3(1.2, 1.0, 2.6);
let homeTarget = new THREE.Vector3(0, 0.6, 0);
let userMoved = false;

function fitCamera() {
  const fov = THREE.MathUtils.degToRad(camera.fov);
  const vFit = Math.sin(fov / 2);
  const hFit = Math.sin(Math.atan(Math.tan(fov / 2) * camera.aspect));
  const fit = Math.min(vFit, hFit);
  const distance = (modelRadius / fit) * 1.06;
  // Neutral front three-quarter view; the user can orbit to inspect other sides.
  const dir = new THREE.Vector3(0.58, 0.27, 1.0).normalize();
  homeTarget.copy(controls.target);
  homePos.copy(homeTarget).addScaledVector(dir, distance);
  if (!userMoved) {
    camera.position.copy(homePos);
    controls.target.copy(homeTarget);
    controls.update();
  }
  controls.minDistance = modelRadius * 0.70;
  controls.maxDistance = modelRadius * 6.5;
}

function setAutoRotate(on) {
  controls.autoRotate = on;
  btnAuto.setAttribute('aria-pressed', String(on));
}

function resetView() {
  userMoved = false;
  if (modelRoot) {
    camera.position.copy(homePos);
    controls.target.copy(homeTarget);
  }
  controls.update();
  setAutoRotate(true);
}

controls.addEventListener('start', () => {
  userMoved = true;
  if (controls.autoRotate) setAutoRotate(false);
});

function resize() {
  const w = window.innerWidth;
  const h = window.innerHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  if (modelRoot) fitCamera();
}

window.addEventListener('resize', resize);

function softContactShadow(radius) {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(128, 128, 10, 128, 128, 126);
  g.addColorStop(0, 'rgba(28, 25, 22, 0.46)');
  g.addColorStop(0.38, 'rgba(28, 25, 22, 0.27)');
  g.addColorStop(0.68, 'rgba(28, 25, 22, 0.10)');
  g.addColorStop(1, 'rgba(28, 25, 22, 0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 256, 256);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  const mat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, toneMapped: false });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(radius * 2.3, radius * 2.3), mat);
  mesh.rotation.x = -Math.PI / 2;
  mesh.position.y = 0.0004;
  mesh.renderOrder = 1;
  return mesh;
}

function setupModel(root) {
  modelRoot = root;

  let triangles = 0;
  const materials = new Set();
  const maxAniso = renderer.capabilities.getMaxAnisotropy ? renderer.capabilities.getMaxAnisotropy() : 4;
  root.traverse((obj) => {
    if (!obj.isMesh) return;
    obj.castShadow = true;
    obj.receiveShadow = true;
    const geom = obj.geometry;
    if (geom) triangles += geom.index ? geom.index.count / 3 : geom.attributes.position.count / 3;
    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
    for (const m of mats) {
      if (!m) continue;
      materials.add(m);
      if (m.map) {
        m.map.anisotropy = Math.min(8, maxAniso);
        m.map.needsUpdate = true;
      }
      // Slightly punchier chrome reflections, slightly deeper weave.
      if (m.metalness !== undefined && m.metalness > 0.5) m.envMapIntensity = 1.15;
      else if (m.envMapIntensity !== undefined) m.envMapIntensity = 0.85;
      m.needsUpdate = true;
    }
  });

  // Centre on the origin and sit on the floor plane (y = 0).
  const box = new THREE.Box3().setFromObject(root);
  const center = box.getCenter(new THREE.Vector3());
  const size = box.getSize(new THREE.Vector3());
  root.position.x -= center.x;
  root.position.z -= center.z;
  root.position.y -= box.min.y;
  root.updateMatrixWorld(true);

  const box2 = new THREE.Box3().setFromObject(root);
  const sphere = box2.getBoundingSphere(new THREE.Sphere());
  modelRadius = sphere.radius;
  modelHeight = size.y;
  scene.add(root);

  // Shadow catcher + soft contact shadow under the base.
  const catcher = new THREE.Mesh(
    new THREE.CircleGeometry(modelRadius * 4.5, 64),
    new THREE.ShadowMaterial({ opacity: 0.15, color: 0x241f19 })
  );
  catcher.rotation.x = -Math.PI / 2;
  catcher.position.y = 0.0002;
  catcher.receiveShadow = true;
  scene.add(catcher);
  scene.add(softContactShadow(modelRadius * 0.80));

  // Frame the key light's shadow camera around the model (key sits high so the cast shadow
  // stays short and grounded underneath the base instead of stretching across the backdrop).
  const target = new THREE.Vector3(0, size.y * 0.5, 0);
  key.target.position.copy(target);
  key.position.copy(target).add(new THREE.Vector3(-0.62, 2.45, 1.15));
  const s = modelRadius * 1.22;
  key.shadow.camera.left = -s;
  key.shadow.camera.right = s;
  key.shadow.camera.top = s;
  key.shadow.camera.bottom = -s;
  key.shadow.camera.near = 0.2;
  key.shadow.camera.far = 9;
  key.shadow.camera.updateProjectionMatrix();
  fill.position.copy(target).add(new THREE.Vector3(1.6, 0.7, 1.25));
  rim.position.copy(target).add(new THREE.Vector3(0.8, 1.5, -1.7));
  bounce.position.copy(target).add(new THREE.Vector3(0.4, -0.65, 1.5));
  bounce.target.position.copy(target);
  scene.add(bounce.target);

  controls.target.copy(target);
  fitCamera();
  camera.position.copy(homePos);
  controls.target.copy(homeTarget);
  controls.update();

  const kb = document.getElementById('model-glb').getAttribute('data-kb');
  statsEl.textContent =
    `${Math.round(triangles).toLocaleString('en-US')} triangles · ` +
    `${(size.x * 100).toFixed(0)} × ${(size.y * 100).toFixed(0)} × ${(size.z * 100).toFixed(0)} cm (W×H×D)` +
    (kb ? ` · ${kb} KB GLB` : '');

  setAutoRotate(true);
  userMoved = false;
  if (loadingEl) loadingEl.hidden = true;
  window.__viewer = {
    root, materials: [...materials], camera, controls, scene, renderer,
    homePos, homeTarget, modelRadius, modelSize: size.clone(), triangles,
  };
}

function showError(err) {
  console.error(err);
  showFallback('The 3D model could not be loaded: ' + (err && err.message ? err.message : String(err)));
}

// Decode the embedded GLB (base64) and parse it.
try {
  const b64 = document.getElementById('model-glb').textContent.replace(/\s+/g, '');
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const loader = new GLTFLoader();
  loader.parse(bytes.buffer, '', (gltf) => setupModel(gltf.scene), showError);
} catch (err) {
  showError(err);
}

// ---- UI ----
let wireframe = false;
function setWireframe(on) {
  wireframe = on;
  btnWire.setAttribute('aria-pressed', String(on));
  if (!modelRoot) return;
  modelRoot.traverse((obj) => {
    if (!obj.isMesh) return;
    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
    for (const m of mats) {
      if (m && 'wireframe' in m) m.wireframe = on;
    }
  });
}

btnReset.addEventListener('click', resetView);
btnAuto.addEventListener('click', () => setAutoRotate(!controls.autoRotate));
btnWire.addEventListener('click', () => setWireframe(!wireframe));
btnSave.addEventListener('click', () => {
  renderer.render(scene, camera);
  canvas.toBlob((blob) => {
    if (!blob) return;
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = canvas.dataset.saveName || 'product-3d-view.png';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }, 'image/png');
});
canvas.addEventListener('dblclick', resetView);

window.addEventListener('keydown', (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const tag = (e.target && e.target.tagName) || '';
  if (tag === 'INPUT' || tag === 'TEXTAREA') return;
  const k = e.key.toLowerCase();
  if (k === 'r') resetView();
  else if (k === 'a') setAutoRotate(!controls.autoRotate);
  else if (k === 'w') setWireframe(!wireframe);
  else if (k === 's') btnSave.click();
});

resize();

const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
  const dt = Math.min(clock.getDelta(), 0.05);
  controls.update(dt);
  renderer.render(scene, camera);
});
