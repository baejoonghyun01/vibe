import * as THREE from 'three';

/* 핫스팟. at: 모델 표면의 좌표(미터), facing: 그 표면이 향하는 방향 */
export const SPOTS = [
  { id: 'back', at: [0.18, 0.56, -0.131], facing: [0, 0.2, 0.98], title: '등받이', text: '단추로 눌러 모양을 잡은 벨벳 쿠션입니다. 살짝 뒤로 기울어 등을 편안하게 받쳐 줍니다.' },
  { id: 'seat', at: [0.1, 0.362, 0.25], facing: [0, 0.8, 0.6], title: '좌판', text: '도톰하게 누빈 넓은 좌판입니다. 앞쪽 모서리를 둥글게 굴려 다리에 닿는 느낌이 부드럽습니다.' },
  { id: 'leg', at: [-0.32, 0.13, 0.21], facing: [-0.5, 0, 0.86], title: '원목 다리', text: '바깥으로 비스듬히 벌어진 원목 다리입니다. 가늘어 보여도 의자를 안정감 있게 지탱합니다.' },
];

const TIP = 256; // 설명 상자의 폭(px). intro.css의 .tip과 같아야 합니다.
const GAP = 28; // 핫스팟 중심과 상자 사이

const point = new THREE.Vector3();
const normal = new THREE.Vector3();
const toSpot = new THREE.Vector3();
const ray = new THREE.Raycaster();
const seen = new THREE.Matrix4(); // 가려짐을 마지막으로 확인했을 때의 의자 자세
const covered = SPOTS.map(() => false);
let tick = 0;

/** 핫스팟을 모델 위의 제자리로 옮깁니다. 뒤로 돌아갔거나 다른 부분에 가려졌거나 섹션이 넘어가는 중이면 숨깁니다. */
export function placeSpots(els, model, solids, camera, size, moving) {
  model.updateWorldMatrix(true, false);
  camera.updateMatrixWorld();
  // 가려짐 계산은 무거운 편이라 자세가 바뀌었을 때만, 몇 프레임에 한 번 합니다.
  const check = !moving && ++tick % 5 === 0 && !seen.equals(model.matrixWorld);
  if (check) seen.copy(model.matrixWorld);
  SPOTS.forEach(({ at, facing }, i) => {
    const el = els[i];
    if (!el) return;
    point.set(...at).applyMatrix4(model.matrixWorld);
    normal.set(...facing).transformDirection(model.matrixWorld);
    const distance = toSpot.copy(point).sub(camera.position).length();
    toSpot.divideScalar(distance);
    const front = -normal.dot(toSpot);
    if (check) {
      ray.set(camera.position, toSpot);
      ray.far = distance - 0.1;
      covered[i] = front >= 0.08 && ray.intersectObjects(solids, false).length > 0;
    }
    point.project(camera);
    const x = (point.x + 1) * 0.5 * size.width;
    const y = (1 - point.y) * 0.5 * size.height;
    const inside = x > 16 && x < size.width - 16 && y > 16 && y < size.height - 16;
    el.classList.toggle('off', moving || front < 0.08 || covered[i] || !inside);
    el.style.transform = `translate(${x}px, ${y}px)`;
    // 상자는 오른쪽에 두되, 자리가 없으면 왼쪽, 그것도 없으면 아래에 둡니다.
    const side = x + GAP + TIP + 12 < size.width ? 'right' : x - GAP - TIP - 12 > 0 ? 'left' : 'below';
    if (el.dataset.side !== side) el.dataset.side = side;
    if (side === 'below') el.style.setProperty('--shift', `${THREE.MathUtils.clamp(x, TIP / 2 + 12, size.width - TIP / 2 - 12) - x}px`);
  });
}

export default function Hotspots({ els }) {
  return SPOTS.map(({ id, title, text }, i) => (
    <button key={id} type="button" className="spot off" aria-label={title} aria-describedby={`tip-${id}`} ref={(el) => { els.current[i] = el; }}>
      <span className="tip" id={`tip-${id}`} role="tooltip"><strong>{title}</strong>{text}</span>
    </button>
  ));
}
