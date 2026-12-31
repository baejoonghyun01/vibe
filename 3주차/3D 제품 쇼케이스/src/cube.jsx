import { createRoot } from 'react-dom/client';
import { Canvas } from '@react-three/fiber';
import SpinningCube from './SpinningCube.jsx';

createRoot(document.getElementById('root')).render(
  <Canvas camera={{ position: [0, 2.2, 5], fov: 40 }} dpr={[1, 2]} role="img" aria-label="회전하는 파란색 정육면체">
    <color attach="background" args={['#ffffff']} />
    <ambientLight intensity={1.2} />
    <directionalLight position={[3, 5, 4]} intensity={2.5} />
    <SpinningCube />
  </Canvas>,
);
