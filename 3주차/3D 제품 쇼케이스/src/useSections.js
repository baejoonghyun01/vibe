import { useCallback, useEffect, useRef, useState } from 'react';

export const SECONDS_PER_SECTION = 1.6; // 섹션 하나를 넘어가는 시간
const WHEEL_REST = 180; // 휠이 이만큼(ms) 쉬어야 다음 스크롤로 칩니다. 관성으로 이어지는 신호는 한 번으로 묶입니다.
const SWIPE = 40; // 손가락을 이만큼(px) 밀면 섹션을 넘깁니다.

const reduced = matchMedia('(prefers-reduced-motion: reduce)');

/** 지금 재생 중인 위치. 0이면 첫 섹션, 1.5면 두 번째와 세 번째 섹션의 중간입니다. */
export function positionOf({ from, to, start, duration }) {
  const t = duration ? Math.min(1, (performance.now() - start) / duration) : 1;
  return t === 1 ? to : from + (to - from) * t;
}

/** 스크롤의 세기나 길이와 상관없이 한 번에 섹션 하나씩 이동합니다. */
export function useSections(count) {
  const [index, setIndex] = useState(0);
  const motion = useRef({ from: 0, to: 0, start: 0, duration: 0 });

  /** 전환이 끝나기 전에 들어온 입력은 무시합니다. */
  const go = useCallback((next) => {
    const m = motion.current;
    const to = Math.max(0, Math.min(count - 1, next));
    if (positionOf(m) !== m.to || to === m.to) return;
    // 목차로 여러 섹션을 건너뛸 때도 같은 경로를 지나되 조금 빠르게 지나갑니다.
    const duration = reduced.matches ? 0 : SECONDS_PER_SECTION * 1000 * Math.sqrt(Math.abs(to - m.to));
    motion.current = { from: m.to, to, start: performance.now(), duration };
    setIndex(to);
  }, [count]);

  useEffect(() => {
    const step = (dir) => go(motion.current.to + dir);
    const ac = new AbortController();
    const on = (type, fn) => window.addEventListener(type, fn, { signal: ac.signal, passive: type !== 'keydown' });

    const wheel = { last: -Infinity, sum: 0, used: false };
    on('wheel', (e) => {
      if (e.ctrlKey || Math.abs(e.deltaY) <= Math.abs(e.deltaX)) return;
      const now = performance.now();
      if (now - wheel.last > WHEEL_REST) Object.assign(wheel, { sum: 0, used: false });
      wheel.last = now;
      wheel.sum += e.deltaMode ? e.deltaY * 40 : e.deltaY;
      if (wheel.used || Math.abs(wheel.sum) < 10) return;
      wheel.used = true;
      step(Math.sign(wheel.sum));
    });

    let touch = null;
    on('pointerdown', (e) => {
      if (e.pointerType === 'touch') touch = e.isPrimary ? { id: e.pointerId, x: e.clientX, y: e.clientY } : null;
    });
    on('pointermove', (e) => {
      if (touch?.id !== e.pointerId) return;
      const dx = e.clientX - touch.x, dy = e.clientY - touch.y;
      if (Math.abs(dx) > SWIPE && Math.abs(dx) >= Math.abs(dy)) touch = null; // 가로로 밀면 의자를 돌리는 동작
      else if (Math.abs(dy) > SWIPE && Math.abs(dy) > Math.abs(dx)) {
        touch = null;
        step(-Math.sign(dy));
      }
    });
    const end = () => { touch = null; };
    on('pointerup', end);
    on('pointercancel', end);

    on('keydown', (e) => {
      if (e.ctrlKey || e.altKey || e.metaKey || e.target.closest('input') || (e.key === ' ' && e.target.closest('button'))) return;
      const dir = { ArrowDown: 1, PageDown: 1, ' ': e.shiftKey ? -1 : 1, ArrowUp: -1, PageUp: -1 }[e.key];
      if (!dir && e.key !== 'Home' && e.key !== 'End') return;
      e.preventDefault();
      if (e.repeat) return;
      if (dir) step(dir);
      else go(e.key === 'Home' ? 0 : count - 1);
    });
    return () => ac.abort();
  }, [count, go]);

  return { index, motion, go };
}
