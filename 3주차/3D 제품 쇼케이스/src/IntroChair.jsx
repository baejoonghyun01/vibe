import { use, useEffect, useMemo, useRef } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { POSES, poseAt, readPose } from './scrollPose.js';
import { placeSpots } from './Hotspots.jsx';
import { createRipples, updateRipples } from './Ripples.jsx';
import { positionOf } from './useSections.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

// 파일은 index.html에서 진행률을 표시하며 먼저 받아 둡니다.
const model = window.introLoader.model.then((data) => new GLTFLoader().parseAsync(data, ''));
model.catch(window.introLoader.fail);

const SIZE = 2.7; // 원본은 실제 크기(폭 약 0.83m)라 화면에 맞게 키웁니다.
const CENTER_Y = 0.343; // 의자 높이의 절반
const TAU = Math.PI * 2;
const RETURN = 9; // 놓은 의자가 돌아오는 빠르기. 클수록 빠릅니다.
const focus = new THREE.Vector3();

const linear = ([r, g, b]) => new THREE.Color().setRGB(r, g, b);

function shadowTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const x = c.getContext('2d');
  const g = x.createRadialGradient(64, 64, 0, 64, 64, 64);
  g.addColorStop(0, 'rgba(40,28,20,.42)');
  g.addColorStop(0.55, 'rgba(40,28,20,.16)');
  g.addColorStop(1, 'rgba(40,28,20,0)');
  x.fillStyle = g;
  x.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

export default function IntroChair({ color, area, motion, spots, rippleLayer }) {
  const group = useRef();
  const model3d = useRef();
  const ripples = useRef(null);
  ripples.current ??= createRipples();
  const frames = useRef(0);
  const { scene } = use(model);
  const nodes = useMemo(() => Object.fromEntries(['fabric', 'wood', 'metal'].map((k) => [k, scene.getObjectByName(`SheenChair_${k}`)])), [scene]);
  const solids = useMemo(() => [nodes.fabric, nodes.wood], [nodes]);
  const fabric = nodes.fabric.material;
  const wood = nodes.wood.material;
  const shadow = useMemo(shadowTexture, []);
  useMemo(() => Object.values(nodes).forEach((n) => { n.castShadow = n.receiveShadow = true; }), [nodes]);
  // [지금 색, 바뀔 색] 짝. 매 프레임 조금씩 가까워집니다.
  const fades = useMemo(() => [
    [fabric.color, linear(color.fabric)],
    [fabric.sheenColor, linear(color.sheen)],
    [wood.color, linear(color.wood)],
  ], [color, fabric, wood]);
  const s = useRef({ yaw: 0, pitch: 0, drag: null });
  const size = useThree((t) => t.size);
  const poses = useMemo(() => Object.keys(POSES).map((id) => readPose(id, size.width / size.height)), [size]);

  useEffect(() => {
    const el = area.current;
    const st = s.current;
    const ac = new AbortController();
    const on = (type, fn) => el.addEventListener(type, fn, { signal: ac.signal });
    on('pointerdown', (e) => {
      if (e.button || st.drag) return;
      st.drag = { id: e.pointerId, x: e.clientX, y: e.clientY, touch: e.pointerType === 'touch', moved: false };
    });
    on('pointermove', (e) => {
      const box = el.getBoundingClientRect();
      // 핫스팟 위에서는 설명을 가리지 않도록 물결을 쉽니다.
      const over = e.pointerType !== 'touch' && !e.target.closest('.spot');
      Object.assign(ripples.current.pointer, { x: e.clientX - box.left, y: e.clientY - box.top, over, dirty: true });
      const d = st.drag;
      if (d?.id !== e.pointerId) return;
      const dx = e.clientX - d.x, dy = e.clientY - d.y;
      if (!d.moved) {
        if (Math.hypot(dx, dy) < 4) return;
        d.moved = true;
        el.setPointerCapture(e.pointerId);
        el.classList.add('dragging');
      }
      st.yaw += dx * 0.009;
      // 손가락을 위아래로 미는 동작은 섹션 이동에 씁니다.
      if (!d.touch) st.pitch = THREE.MathUtils.clamp(st.pitch + dy * 0.007, -1.3, 1.3);
      d.x = e.clientX;
      d.y = e.clientY;
    });
    const end = (e) => {
      if (st.drag?.id !== e.pointerId) return;
      st.drag = null;
      st.yaw -= Math.round(st.yaw / TAU) * TAU; // 여러 바퀴 돌렸어도 가까운 쪽으로 돌아갑니다.
      el.classList.remove('dragging');
    };
    on('pointerleave', () => { ripples.current.pointer.over = false; });
    // 의자 밖에서 놓아도 끝나도록 창 전체에서 듣습니다.
    window.addEventListener('pointerup', end, { signal: ac.signal });
    window.addEventListener('pointercancel', end, { signal: ac.signal });
    return () => ac.abort();
  }, [area]);

  useFrame(({ camera }, delta) => {
    const dt = Math.min(delta, 0.05);
    const st = s.current;
    const position = positionOf(motion.current);

    // 손을 떼면 원래 각도로 빠르게 돌아옵니다.
    if (!st.drag) {
      st.yaw = THREE.MathUtils.damp(st.yaw, 0, RETURN, dt);
      st.pitch = THREE.MathUtils.damp(st.pitch, 0, RETURN, dt);
    }

    const [yaw, pitch, roll, fx, fy, fz, dist, sx, sy] = poseAt(position, poses);
    const m = group.current;
    // 기울기는 화면을 기준으로 줘야 어느 각도에서든 같은 방향으로 기웁니다.
    m.rotation.set(pitch + st.pitch, yaw + st.yaw, roll, 'ZXY');
    m.position.copy(focus.set(fx, fy, fz).applyEuler(m.rotation)).negate();
    camera.position.set(0, 0, dist);
    camera.setViewOffset(size.width, size.height, -sx * size.width, sy * size.height, size.width, size.height);
    placeSpots(spots.current, model3d.current, solids, camera, size, position !== motion.current.to);
    updateRipples(ripples.current, rippleLayer.current, model3d.current, solids, camera, size, st.drag?.moved || position !== motion.current.to);
    if (++frames.current === 3) window.introLoader.done(); // 첫 화면이 실제로 그려진 뒤 로딩 화면을 닫습니다.
    for (const [now, to] of fades) now.lerp(to, 1 - Math.exp(-dt * 8));
  });

  return (
    <group ref={group}>
      <group ref={model3d} scale={SIZE} position-y={-CENTER_Y * SIZE}>
        <primitive object={nodes.fabric} />
        <primitive object={nodes.wood} />
        <primitive object={nodes.metal} />
        {/* 바닥 그림자: 의자 밑의 은은한 그늘과 주조명이 만드는 그림자를 겹칩니다. */}
        <mesh rotation-x={-Math.PI / 2} position-y={-0.004} receiveShadow>
          <circleGeometry args={[1.4, 48]} />
          <shadowMaterial color="#281c14" transparent opacity={0.13} depthWrite={false} />
        </mesh>
        <mesh rotation-x={-Math.PI / 2} position-y={-0.002}>
          <planeGeometry args={[1.15, 0.95]} />
          <meshBasicMaterial map={shadow} transparent depthWrite={false} toneMapped={false} />
        </mesh>
      </group>
    </group>
  );
}
