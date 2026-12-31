import { useLayoutEffect } from 'react';
import { useThree } from '@react-three/fiber';
import * as THREE from 'three';

/* 스튜디오 조명. three.js 내장 기능만 씁니다.
   조명은 화면에 고정되어 있고 의자만 돌기 때문에, 어느 섹션에서든 빛의 방향이 같습니다.
   position: 빛이 오는 곳 [오른쪽, 위, 앞], 가운데를 향해 비춥니다. */
const KEY = { position: [-3.5, 5, 4.5], intensity: 1.6, color: '#fff3e4' }; // 주조명: 왼쪽 위 앞, 그림자를 만듭니다.
const FILL = { position: [5, 1.5, 4], intensity: 0.55, color: '#e8f0ff' }; // 보조조명: 반대쪽의 어두운 면을 살짝 밝힙니다.
const RIM = { position: [3, 3, -5], intensity: 5, color: '#ffffff' }; // 윤곽조명: 뒤에서 가장자리를 살립니다.
const AMBIENT = 0.5; // 환경조명: 은은한 반사

/* 환경조명에 비칠 판. 사진 스튜디오의 소프트박스 역할입니다. */
const PANELS = [
  { position: [0, 8, 2], size: [8, 8], light: 3 },
  { position: [-8, 1, 3], size: [4, 9], light: 3 },
  { position: [8, 2, 0], size: [3, 9], light: 2 },
];

/** 소프트박스가 놓인 회색 방을 한 번만 그려 반사용 이미지로 만듭니다. */
function bakeRoom(gl) {
  const room = new THREE.Scene();
  room.background = new THREE.Color('#a8a39c');
  for (const { position, size, light } of PANELS) {
    const material = new THREE.MeshBasicMaterial({ color: new THREE.Color().setScalar(light), side: THREE.DoubleSide });
    const panel = new THREE.Mesh(new THREE.PlaneGeometry(...size), material);
    panel.position.set(...position);
    panel.lookAt(0, 0, 0);
    room.add(panel);
  }
  const pmrem = new THREE.PMREMGenerator(gl);
  const target = pmrem.fromScene(room, 0.03);
  pmrem.dispose();
  room.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); });
  return target;
}

export default function Studio() {
  const gl = useThree((t) => t.gl);
  const scene = useThree((t) => t.scene);

  useLayoutEffect(() => {
    const target = bakeRoom(gl);
    scene.environment = target.texture;
    scene.environmentIntensity = AMBIENT;
    return () => {
      scene.environment = null;
      target.dispose();
    };
  }, [gl, scene]);

  return (
    <>
      <directionalLight {...KEY} castShadow shadow-mapSize={[512, 512]} shadow-radius={7} shadow-bias={-0.001} shadow-normalBias={0.06}>
        <orthographicCamera attach="shadow-camera" args={[-3, 3, 3, -3, 1, 14]} />
      </directionalLight>
      <directionalLight {...FILL} />
      <directionalLight {...RIM} />
    </>
  );
}
