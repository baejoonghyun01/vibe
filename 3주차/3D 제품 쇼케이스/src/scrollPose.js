import * as THREE from 'three';

/* 섹션별 자세. 키는 intro.jsx의 섹션 id입니다.
   yaw·pitch: 의자 각도, focus: 카메라가 바라볼 의자 위의 점, dist: 거리, shift: 화면 중앙에서 옮길 비율(오른쪽, 위쪽)
   drift: 다가가는 동안 천천히 더 도는 각도
   pull: 이 섹션으로 넘어올 때 잠시 물러나는 거리, roll: 넘어오는 도중 기우는 각도
   세로 화면은 tall 값을 덮어씁니다. */
const TURN = Math.PI * 2;
const FRONT = { pitch: 0.16, focus: [0, 0, 0], dist: 6.9, shift: [0, 0.02], drift: 0, tall: { dist: 11, shift: [0, 0.14] } };

export const POSES = {
  // 정면, 가운데
  name: { ...FRONT, yaw: 0, pull: 0, roll: 0 },
  // 오른쪽으로 비키며 옆면이 보이게 회전
  'feature-1': { yaw: 1.15, pitch: 0.24, focus: [0, -0.05, 0], dist: 5.5, shift: [0.18, 0], drift: 0.3, pull: 0.5, roll: -0.14, tall: { dist: 9.6, shift: [0, 0.16] } },
  // 반대 방향으로 한 바퀴 돌아 다리까지 접근
  'feature-2': { yaw: 0.75 - TURN, pitch: 0.06, focus: [0, -0.5, 0.3], dist: 3.3, shift: [0.2, 0], drift: -0.25, pull: 2.4, roll: 0.18, tall: { dist: 6.4, shift: [0, 0.17] } },
  // 가운데로 물러나며 살짝 비스듬히
  color: { ...FRONT, yaw: -0.4 - TURN, pitch: 0.22, pull: 0, roll: -0.1 },
  // 한 바퀴 돌아 첫 구도로 복귀
  buy: { ...FRONT, yaw: -2 * TURN, pull: 0.8, roll: 0.12 },
};

/* 자세 배열의 순서: yaw, pitch, roll, focus xyz, dist, shift xy */
const DIST = 6;

const lerp = THREE.MathUtils.lerp;
/** from~to 구간을 0~1로 바꾸고 양 끝을 부드럽게 만듭니다. */
const ramp = THREE.MathUtils.smootherstep;

export function readPose(name, aspect) {
  const tall = aspect < 1;
  const o = tall ? { ...POSES[name], ...POSES[name].tall } : POSES[name];
  // 가로가 좁아질수록 물러나 왼쪽 글과 겹치지 않게 합니다.
  const dist = tall ? o.dist : o.dist * Math.max(1, 1.78 / aspect);
  return { ...o, dist };
}

/** 섹션 위치(0~섹션 수-1)에 맞는 자세. 거꾸로 가면 같은 길을 되돌아갑니다. */
export function poseAt(position, poses) {
  const i = Math.min(poses.length - 2, Math.floor(position));
  const t = position - i;
  const p = poses[i], q = poses[i + 1];
  const rest = (o) => [o.yaw + o.drift, o.pitch, 0, ...o.focus, o.dist, ...o.shift];
  const from = rest(p), to = rest(q);

  // 회전은 앞부분에서 빠르게 끝내고, 접근은 끝까지 천천히 이어집니다.
  const spin = ramp(t, 0, 0.6);
  const move = ramp(t, 0.02, 0.75);
  const out = from.map((v, k) => lerp(v, to[k], move));
  out[0] = lerp(from[0], q.yaw, spin) + q.drift * ramp(t, 0.35, 1);
  out[2] = q.roll * Math.sin(Math.PI * spin) ** 2;
  // 먼저 물러나 돌 자리를 만든 뒤 다가갑니다.
  const back = Math.max(p.dist, q.dist) + q.pull;
  out[DIST] = t < 0.35 ? lerp(p.dist, back, ramp(t, 0, 0.35)) : lerp(back, q.dist, ramp(t, 0.35, 1));
  return out;
}
