import { useRef } from 'react';
import { useFrame } from '@react-three/fiber';

const SECONDS_PER_TURN = 6;

export default function Cube(props) {
  const ref = useRef();
  useFrame((_, delta) => {
    ref.current.rotation.y = (ref.current.rotation.y + (delta / SECONDS_PER_TURN) * Math.PI * 2) % (Math.PI * 2);
  });
  return (
    <mesh ref={ref} {...props}>
      <boxGeometry args={[1.5, 1.5, 1.5]} />
      <meshStandardMaterial color="#1f5eff" roughness={0.5} />
    </mesh>
  );
}
