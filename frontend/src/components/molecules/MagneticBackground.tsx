'use client';

import { useEffect, useRef } from 'react';

const COLUMNS = 32;
const ROWS = 16;
const FILING = { width: 6, height: 24 };
/** How fast the filings turn towards the pointer. */
const RESPONSE = 9;

/** Iron filings that point at the cursor. One canvas: an element per filing slowed every page down. */
export function MagneticBackground() {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const element = canvas.current;
    const context = element?.getContext('2d');
    if (!element || !context) return;
    const angles = new Float32Array(COLUMNS * ROWS);
    const still = window.matchMedia('(prefers-reduced-motion: reduce)');
    let pointer: { x: number; y: number } | null = null;
    let frame = 0;
    let previous = 0;

    function draw(time: number) {
      frame = 0;
      if (!element || !context) return;
      const box = element.getBoundingClientRect();
      if (!box.width || !box.height) return;
      const scale = Math.min(window.devicePixelRatio, 2);
      const width = Math.round(box.width * scale);
      const height = Math.round(box.height * scale);
      if (element.width !== width || element.height !== height) Object.assign(element, { width, height });
      const turn = 1 - Math.exp((-RESPONSE * Math.min(time - previous, 50)) / 1000);
      previous = time;
      let moving = false;
      context.setTransform(1, 0, 0, 1, 0, 0);
      context.clearRect(0, 0, width, height);
      context.fillStyle = getComputedStyle(element).color;
      context.beginPath();
      for (let index = 0; index < angles.length; index++) {
        const x = (((index % COLUMNS) + 0.5) * box.width) / COLUMNS;
        const y = ((Math.floor(index / COLUMNS) + 0.5) * box.height) / ROWS;
        if (pointer) {
          const wanted = Math.atan2(pointer.y - box.top - y, pointer.x - box.left - x) + Math.PI / 2;
          // A filing looks the same upside down: turn whichever way is shorter.
          const pending = wanted - angles[index];
          const rest = pending - Math.PI * Math.round(pending / Math.PI);
          angles[index] += rest * turn;
          if (Math.abs(rest) > 0.01) moving = true;
        }
        const [cos, sin] = [Math.cos(angles[index]) * scale, Math.sin(angles[index]) * scale];
        context.setTransform(cos, sin, -sin, cos, x * scale, y * scale);
        context.roundRect(-FILING.width / 2, -FILING.height / 2, FILING.width, FILING.height, FILING.width / 2);
      }
      context.fill();
      if (moving) schedule();
    }

    function schedule() {
      if (!frame) frame = requestAnimationFrame(draw);
    }

    function follow(event: MouseEvent) {
      if (still.matches) return;
      pointer = { x: event.clientX, y: event.clientY };
      if (!frame) previous = performance.now();
      schedule();
    }

    const size = new ResizeObserver(schedule);
    size.observe(element);
    const theme = new MutationObserver(schedule);
    theme.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    window.addEventListener('mousemove', follow, { passive: true });
    return () => {
      cancelAnimationFrame(frame);
      size.disconnect();
      theme.disconnect();
      window.removeEventListener('mousemove', follow);
    };
  }, []);

  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 -z-10 overflow-hidden opacity-40">
      <canvas ref={canvas} className="text-foreground/20 absolute inset-0 h-full w-full" />
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,transparent_0%,var(--background)_90%)]" />
    </div>
  );
}
