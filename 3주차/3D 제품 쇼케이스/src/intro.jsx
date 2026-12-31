import '@fontsource/ibm-plex-sans-kr/400.css';
import '@fontsource/ibm-plex-sans-kr/700.css';
import './intro.css';
import { Component, Suspense, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Canvas } from '@react-three/fiber';
import IntroChair from './IntroChair.jsx';
import Hotspots from './Hotspots.jsx';
import Ripples from './Ripples.jsx';
import Studio from './Studio.jsx';
import { useSections } from './useSections.js';

/* 의자 색. dot은 버튼 색, 나머지는 모델 재질에 넣는 값(선형 RGB, 0~1)입니다. */
const BROWN = [0.14, 0.07, 0.01];
const BLACK = [0.036, 0.036, 0.036];
const COLORS = [
  { name: '망고', dot: '#e2611c', fabric: [0.883, 0.035, 0], sheen: [1, 0.329, 0.1], wood: BROWN },
  { name: '청록', dot: '#11696d', fabric: [0, 0.1, 0.11], sheen: [0.013, 0.284, 0.298], wood: BLACK },
  { name: '이끼', dot: '#66752f', fabric: [0.1, 0.13, 0.02], sheen: [0.2, 0.25, 0.08], wood: BROWN },
  { name: '자두', dot: '#7d2c58', fabric: [0.16, 0.01, 0.06], sheen: [0.35, 0.08, 0.18], wood: BLACK },
];

/* 글자 섹션. 문구는 여기서 바꿉니다. c는 지금 고른 색입니다. */
const sections = (c) => [
  { id: 'name', title: '벨벳 체어', text: '벨벳과 원목으로 만든 1인용 의자입니다.' },
  { id: 'feature-1', title: '빛 따라 달라지는 벨벳', text: '짧은 털이 빛을 머금어 보는 방향마다 색의 깊이가 달라집니다.' },
  { id: 'feature-2', title: '단단한 원목 다리', text: '나뭇결이 살아 있는 다리가 넓은 좌판을 받칩니다.' },
  { id: 'color', title: '색상', text: '네 가지 벨벳 중에서 골라 보세요. 의자를 드래그하면 뒷면까지 볼 수 있습니다.' },
  { id: 'buy', title: '구매하기', text: `고른 색은 ${c.name}입니다. 지금은 판매를 준비하고 있습니다.` },
];

/** 3D를 그릴 수 없는 브라우저에서도 글은 볼 수 있게 합니다. */
class SceneBoundary extends Component {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch() { window.introLoader.fail(); }
  render() { return this.state.failed ? null : this.props.children; }
}

function App() {
  const [color, setColor] = useState(COLORS[0]);
  const area = useRef();
  const spots = useRef([]);
  const rippleLayer = useRef();
  const list = sections(color);
  const { index, motion, go } = useSections(list.length);

  return (
    <>
      <div className="background" ref={area}>
        <SceneBoundary><Canvas aria-hidden="true" camera={{ position: [0, 0, 6.2], fov: 30 }} shadows="percentage" dpr={[1, 2]}>
          <Studio />
          <Suspense fallback={null}><IntroChair color={color} area={area} motion={motion} spots={spots} rippleLayer={rippleLayer} /></Suspense>
        </Canvas><Ripples layer={rippleLayer} /><Hotspots els={spots} /></SceneBoundary>
      </div>
      <main>
        {list.map(({ id, title, text }, i) => {
          const Heading = i === 0 ? 'h1' : 'h2';
          return (
            <section key={id} id={id} className={i < index ? 'before' : i > index ? 'after' : undefined} inert={i !== index}>
              <div>
                <Heading>{title}</Heading>
                <p>{text}</p>
                {id === 'color' && (
                  <fieldset>
                    <legend>색상 선택</legend>
                    {COLORS.map((c) => (
                      <label key={c.name}>
                        <input type="radio" name="color" checked={c === color} onChange={() => setColor(c)} />
                        <i style={{ background: c.dot }} />
                        {c.name}
                      </label>
                    ))}
                  </fieldset>
                )}
              </div>
            </section>
          );
        })}
      </main>
      <nav aria-label="섹션">
        {list.map(({ id, title }, i) => (
          <button key={id} type="button" aria-label={title} aria-current={i === index ? 'step' : undefined} onClick={() => go(i)} />
        ))}
      </nav>
    </>
  );
}

createRoot(document.getElementById('root')).render(<App />);
