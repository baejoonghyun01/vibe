import * as THREE from 'three';

const COUNT = 20; // 동시에 떠 있을 수 있는 물결 수
const SPACING = 26; // 마우스가 이만큼(px) 움직일 때마다 물결을 하나 남깁니다.
const REPEAT = 1300; // 가만히 올려 두면 이 간격(ms)으로 다시 퍼집니다.
const LIFE = 1500; // 물결 하나가 퍼지며 사라지는 시간(ms)

const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const ray = new THREE.Raycaster();
const ndc = new THREE.Vector2();
const point = new THREE.Vector3();
const normal = new THREE.Vector3();
const view = new THREE.Vector3();

export const createRipples = () => ({
  pointer: { x: 0, y: 0, over: false, dirty: false },
  last: { x: 0, y: 0, time: -Infinity, onModel: false },
  next: 0,
  live: new Map(), // 물결 요소 → 의자 위의 자리(의자 기준 좌표)
});

function spawn(state, layer, model, hit) {
  const el = layer.children[state.next];
  state.next = (state.next + 1) % COUNT;
  const spot = {
    at: model.worldToLocal(hit.point.clone()),
    facing: hit.face.normal.clone().transformDirection(hit.object.matrixWorld).transformDirection(model.matrixWorld.clone().invert()),
  };
  state.live.set(el, spot);
  [...el.children].forEach((ring, i) => {
    ring.getAnimations().forEach((a) => a.cancel());
    const wave = ring.animate(
      [{ scale: 0.08, opacity: 0 }, { opacity: 1, offset: 0.1 }, { opacity: 0.75, offset: 0.5 }, { scale: 1, opacity: 0 }],
      { duration: LIFE - 220, delay: i * 220, easing: 'cubic-bezier(.2, .5, .5, 1)', fill: 'backwards' },
    );
    // 같은 요소가 새 물결로 다시 쓰였으면 지우지 않습니다.
    if (i === el.children.length - 1) wave.onfinish = () => { if (state.live.get(el) === spot) state.live.delete(el); };
  });
}

/** 마우스가 가리키는 의자 표면을 레이캐스팅으로 찾아 물결을 만들고, 떠 있는 물결을 의자에 붙여 둡니다. */
export function updateRipples(state, layer, model, solids, camera, size, paused) {
  if (!layer) return;
  const { pointer, last } = state;
  const now = performance.now();
  if (paused || !pointer.over || reduced.matches) last.onModel = false;
  else if (pointer.dirty || now - last.time > REPEAT) {
    pointer.dirty = false;
    const moved = Math.hypot(pointer.x - last.x, pointer.y - last.y) >= SPACING;
    if (!last.onModel || moved || now - last.time > REPEAT) {
      ray.setFromCamera(ndc.set((pointer.x / size.width) * 2 - 1, 1 - (pointer.y / size.height) * 2), camera);
      const hit = ray.intersectObjects(solids, false)[0];
      last.onModel = !!hit;
      if (hit) {
        spawn(state, layer, model, hit);
        Object.assign(last, { x: pointer.x, y: pointer.y, time: now });
      }
    }
  }

  for (const [el, { at, facing }] of state.live) {
    point.copy(at).applyMatrix4(model.matrixWorld);
    normal.copy(facing).transformDirection(model.matrixWorld);
    view.copy(camera.position).sub(point).normalize();
    // 비스듬한 면에서는 물결도 그 방향으로 납작해집니다.
    const flat = Math.max(0.25, Math.abs(normal.dot(view)));
    const angle = Math.atan2(-normal.y, normal.x);
    point.project(camera);
    el.style.transform = `translate(${(point.x + 1) * 0.5 * size.width}px, ${(1 - point.y) * 0.5 * size.height}px) rotate(${angle}rad) scaleX(${flat})`;
  }
}

export default function Ripples({ layer }) {
  return (
    <div className="ripples" ref={layer} aria-hidden="true">
      {Array.from({ length: COUNT }, (_, i) => <span key={i}><i /><i /></span>)}
    </div>
  );
}
