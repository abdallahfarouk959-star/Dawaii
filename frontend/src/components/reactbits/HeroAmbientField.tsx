import { useEffect, useRef } from "react";

type Point = { x: number; y: number };

export function HeroAmbientField() {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const context = canvas.getContext("2d");
    if (!context) return;

    const motionPreference = window.matchMedia("(prefers-reduced-motion: reduce)");
    const pointer: Point = { x: -1000, y: -1000 };
    let frame = 0;
    let width = 0;
    let height = 0;
    let pixelRatio = 1;

    const resize = () => {
      const bounds = canvas.getBoundingClientRect();
      width = Math.max(1, bounds.width);
      height = Math.max(1, bounds.height);
      pixelRatio = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * pixelRatio);
      canvas.height = Math.floor(height * pixelRatio);
      context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
    };

    const updatePointer = (event: PointerEvent) => {
      const bounds = canvas.getBoundingClientRect();
      const inside = event.clientX >= bounds.left && event.clientX <= bounds.right && event.clientY >= bounds.top && event.clientY <= bounds.bottom;
      pointer.x = inside ? event.clientX - bounds.left : -1000;
      pointer.y = inside ? event.clientY - bounds.top : -1000;
    };

    const draw = (time: number) => {
      context.clearRect(0, 0, width, height);
      const seconds = time * 0.00035;

      context.lineWidth = 1;
      context.strokeStyle = "rgba(58, 80, 107, 0.35)";
      for (let line = 0; line < 9; line += 1) {
        const baseline = height * (0.14 + line * 0.105);
        context.beginPath();
        for (let x = -20; x <= width + 20; x += 18) {
          const distance = Math.hypot(x - pointer.x, baseline - pointer.y);
          const ripple = pointer.x > -500 ? Math.max(0, 1 - distance / 310) * Math.sin(distance * 0.045 - seconds * 8) * 15 : 0;
          const y = baseline + Math.sin(x * 0.008 + seconds * 7 + line) * 12 + Math.sin(x * 0.018 - seconds * 4) * 5 + ripple;
          if (x === -20) context.moveTo(x, y);
          else context.lineTo(x, y);
        }
        context.stroke();
      }

      const nodes: Point[] = [];
      const columns = 5;
      const rows = 3;
      for (let row = 0; row < rows; row += 1) {
        for (let column = 0; column < columns; column += 1) {
          const baseX = width * (0.1 + column * 0.19);
          const baseY = height * (0.2 + row * 0.28);
          const distance = Math.hypot(baseX - pointer.x, baseY - pointer.y);
          const pull = pointer.x > -500 ? Math.max(0, 1 - distance / 280) : 0;
          nodes.push({
            x: baseX + (pointer.x - baseX) * pull * 0.035 + Math.sin(seconds * 4 + row) * 2,
            y: baseY + (pointer.y - baseY) * pull * 0.035 + Math.cos(seconds * 3 + column) * 2,
          });
        }
      }

      context.lineWidth = 0.8;
      context.strokeStyle = "rgba(91, 192, 190, 0.22)";
      for (let index = 0; index < nodes.length; index += 1) {
        const node = nodes[index];
        if (index % columns !== columns - 1) {
          const right = nodes[index + 1];
          context.beginPath();
          context.moveTo(node.x, node.y);
          context.lineTo(right.x, right.y);
          context.stroke();
        }
        if (index + columns < nodes.length) {
          const below = nodes[index + columns];
          context.beginPath();
          context.moveTo(node.x, node.y);
          context.lineTo(below.x, below.y);
          context.stroke();
        }
      }

      nodes.forEach((node, index) => {
        context.beginPath();
        context.fillStyle = index % 3 === 0 ? "#1C2541" : "rgba(91, 192, 190, 0.22)";
        context.arc(node.x, node.y, index % 3 === 0 ? 3 : 2, 0, Math.PI * 2);
        context.fill();
      });
    };

    const render = (time: number) => {
      draw(time);
      if (!motionPreference.matches) frame = window.requestAnimationFrame(render);
    };

    const connect = () => {
      window.cancelAnimationFrame(frame);
      resize();
      draw(0);
      if (!motionPreference.matches) frame = window.requestAnimationFrame(render);
    };

    resize();
    connect();
    window.addEventListener("resize", connect);
    window.addEventListener("pointermove", updatePointer, { passive: true });
    motionPreference.addEventListener("change", connect);

    return () => {
      window.cancelAnimationFrame(frame);
      window.removeEventListener("resize", connect);
      window.removeEventListener("pointermove", updatePointer);
      motionPreference.removeEventListener("change", connect);
    };
  }, []);

  return <canvas ref={canvasRef} aria-hidden="true" className="pointer-events-none absolute inset-0 h-full w-full opacity-90" />;
}

