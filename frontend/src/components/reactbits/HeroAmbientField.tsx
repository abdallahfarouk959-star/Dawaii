import { useEffect, useRef } from "react";
import DotGrid from "./DotGrid";

const RING_COUNT = 11;
const INGREDIENT_COUNT = 24;
const PROXIMITY = 190;
const SHOCK_RADIUS = 380;
const SHOCK_STRENGTH = 6.5;
const SHOCK_SPEED = 650;
const SHOCK_BAND = 42;
const BOND_LENGTH = 118;
const TAU = Math.PI * 2;
const RING_LAYOUT: ReadonlyArray<readonly [number, number]> = [
  [0.14, 0.16], [0.36, 0.12], [0.64, 0.14], [0.86, 0.2],
  [0.91, 0.42], [0.88, 0.68], [0.7, 0.85], [0.46, 0.89],
  [0.22, 0.84], [0.1, 0.64], [0.08, 0.39],
];

type Particle = {
  x: number;
  y: number;
  offsetX: number;
  offsetY: number;
  vx: number;
  vy: number;
  driftX: number;
  driftY: number;
  radius: number;
  angle: number;
  spin: number;
  angularVelocity: number;
  ring: boolean;
};

type Shock = { x: number; y: number; start: number; front: number; power: number };

export function HeroAmbientField() {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const context = canvas.getContext("2d", { alpha: true });
    if (!context) return;

    const motionPreference = window.matchMedia("(prefers-reduced-motion: reduce)");
    const pointer = { x: 0, y: 0, inside: false, presence: 0 };
    const rings: Particle[] = [];
    const ingredients: Particle[] = [];
    const shocks: Shock[] = [];
    const nearby: number[] = [];
    const buckets = new Map<number, number[]>();
    const bondCounts = new Uint8Array(INGREDIENT_COUNT);
    let seed = 20261128;
    let width = 1;
    let height = 1;
    let frame = 0;
    let lastTime = 0;
    let visible = true;
    let reduced = motionPreference.matches;
    let scrolling = false;
    let scrollingTimer = 0;

    const random = () => {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      return seed / 4294967296;
    };

    const createParticle = (ring: boolean, index: number): Particle => {
      const anchor = RING_LAYOUT[index % RING_LAYOUT.length];
      const nodeColumn = index % 6;
      const nodeRow = Math.floor(index / 6);
      const x = ring
        ? width * anchor[0] + (random() - 0.5) * Math.min(width * 0.06, 44)
        : width * ((nodeColumn + 0.5 + (random() - 0.5) * 0.5) / 6);
      const y = ring
        ? height * anchor[1] + (random() - 0.5) * Math.min(height * 0.06, 36)
        : height * ((nodeRow + 0.5 + (random() - 0.5) * 0.5) / 4);
      return {
      x,
      y,
      offsetX: 0,
      offsetY: 0,
      vx: 0,
      vy: 0,
      driftX: (random() - 0.5) * (ring ? 1.6 : 3.2),
      driftY: (random() - 0.5) * (ring ? 1.6 : 3.2),
      radius: ring ? 24 + random() * 20 : 1.5 + random() * 0.9,
      angle: random() * TAU,
      spin: (random() - 0.5) * 0.06,
      angularVelocity: 0,
      ring,
      };
    };

    const updateParticle = (particle: Particle, dt: number) => {
      particle.x += particle.driftX * dt;
      particle.y += particle.driftY * dt;
      particle.angle += (particle.spin + particle.angularVelocity) * dt;
      particle.angularVelocity *= Math.exp(-3.8 * dt);
      if (particle.x < -32) particle.x = width + 32;
      if (particle.x > width + 32) particle.x = -32;
      if (particle.y < -32) particle.y = height + 32;
      if (particle.y > height + 32) particle.y = -32;

      const x = particle.x + particle.offsetX;
      const y = particle.y + particle.offsetY;
      const dx = x - pointer.x;
      const dy = y - pointer.y;
      const distance = Math.hypot(dx, dy);
      if (!scrolling && pointer.inside && distance < PROXIMITY) {
        const force = (1 - distance / PROXIMITY) ** 2 * (particle.ring ? 300 : 260);
        const nx = distance > 0.001 ? dx / distance : Math.cos(particle.angle);
        const ny = distance > 0.001 ? dy / distance : Math.sin(particle.angle);
        particle.vx += nx * force * dt;
        particle.vy += ny * force * dt;
        if (particle.ring) {
          const cursorAngle = Math.atan2(dy, dx);
          particle.angularVelocity += Math.sin(cursorAngle - particle.angle) * force * dt * 0.025;
        }
      }

      for (const shock of shocks) {
        if (shock.power <= 0) continue;
        const sx = particle.x - shock.x;
        const sy = particle.y - shock.y;
        const distanceToShock = Math.hypot(sx, sy);
        const band = (distanceToShock - shock.front) / SHOCK_BAND;
        if (Math.abs(band) < 3 && distanceToShock > 0.001) {
          const impulse = Math.exp(-band * band) * shock.power * SHOCK_STRENGTH * 720 * dt;
          particle.vx += sx / distanceToShock * impulse;
          particle.vy += sy / distanceToShock * impulse;
          if (particle.ring) {
            particle.angularVelocity += Math.sin(Math.atan2(sy, sx) - particle.angle) * impulse * 0.0025;
          }
        }
      }

      const damping = Math.exp(-5 * dt);
      particle.vx = (particle.vx - particle.offsetX * 14 * dt) * damping;
      particle.vy = (particle.vy - particle.offsetY * 14 * dt) * damping;
      particle.offsetX += particle.vx * dt;
      particle.offsetY += particle.vy * dt;
    };

    const drawBonds = () => {
      if (scrolling || pointer.presence < 0.01) return;
      // Only hash nodes near the pointer; cap each node at three bonds.
      nearby.length = 0;
      buckets.clear();
      bondCounts.fill(0);
      const columns = Math.ceil((width + 128) / BOND_LENGTH) + 2;
      for (let index = 0; index < ingredients.length; index += 1) {
        const node = ingredients[index];
        const x = node.x + node.offsetX;
        const y = node.y + node.offsetY;
        if (Math.hypot(x - pointer.x, y - pointer.y) > PROXIMITY) continue;
        nearby.push(index);
        const key = Math.floor((y + 64) / BOND_LENGTH) * columns + Math.floor((x + 64) / BOND_LENGTH);
        const bucket = buckets.get(key);
        if (bucket) bucket.push(index);
        else buckets.set(key, [index]);
      }

      context.globalAlpha = pointer.presence;
      context.strokeStyle = "rgba(91, 192, 190, 0.55)";
      context.shadowColor = "rgba(91, 192, 190, 0.55)";
      context.shadowBlur = 7;
      context.lineWidth = 1.4;
      context.beginPath();
      let bondCount = 0;
      for (const index of nearby) {
        const node = ingredients[index];
        const x = node.x + node.offsetX;
        const y = node.y + node.offsetY;
        context.moveTo(pointer.x, pointer.y);
        context.lineTo(x, y);
        const column = Math.floor((x + 64) / BOND_LENGTH);
        const row = Math.floor((y + 64) / BOND_LENGTH);
        for (let rowOffset = -1; rowOffset <= 1; rowOffset += 1) {
          for (let columnOffset = -1; columnOffset <= 1; columnOffset += 1) {
            const candidates = buckets.get((row + rowOffset) * columns + column + columnOffset);
            if (!candidates) continue;
            for (const otherIndex of candidates) {
              if (otherIndex <= index || bondCounts[index] >= 3 || bondCounts[otherIndex] >= 3) continue;
              const other = ingredients[otherIndex];
              const otherX = other.x + other.offsetX;
              const otherY = other.y + other.offsetY;
              const distance = Math.hypot(x - otherX, y - otherY);
              if (distance < 9 || distance > BOND_LENGTH) continue;
              context.moveTo(x, y);
              context.lineTo(otherX, otherY);
              bondCounts[index] += 1;
              bondCounts[otherIndex] += 1;
              bondCount += 1;
              if (bondCount >= 180) {
                context.stroke();
                context.globalAlpha = 1;
                context.shadowBlur = 0;
                return;
              }
            }
          }
        }
      }
      context.stroke();
      context.globalAlpha = 1;
      context.shadowBlur = 0;
    };

    const draw = () => {
      context.clearRect(0, 0, width, height);
      drawBonds();

      context.lineWidth = 1;
      for (const ring of rings) {
        const x = ring.x + ring.offsetX;
        const y = ring.y + ring.offsetY;
        const radius = ring.radius;
        context.globalAlpha = 1;
        context.strokeStyle = "rgba(58, 80, 107, 0.55)";
        context.lineWidth = 1.5;
        context.beginPath();
        for (let vertex = 0; vertex < 6; vertex += 1) {
          const angle = ring.angle + vertex * TAU / 6;
          const vx = x + Math.cos(angle) * radius;
          const vy = y + Math.sin(angle) * radius;
          if (vertex === 0) context.moveTo(vx, vy);
          else context.lineTo(vx, vy);
        }
        context.closePath();
        context.stroke();
        // Alternating inset bonds distinguish benzene from a plain hexagon.
        context.strokeStyle = "rgba(91, 192, 190, 0.28)";
        context.lineWidth = 1.25;
        context.beginPath();
        for (let bond = 0; bond < 6; bond += 2) {
          const angle = ring.angle + bond * TAU / 6;
          const nextAngle = angle + TAU / 6;
          context.moveTo(x + Math.cos(angle + 0.12) * radius * 0.73, y + Math.sin(angle + 0.12) * radius * 0.73);
          context.lineTo(x + Math.cos(nextAngle - 0.12) * radius * 0.73, y + Math.sin(nextAngle - 0.12) * radius * 0.73);
        }
        context.stroke();

        context.globalAlpha = 1;
        context.fillStyle = "rgba(91, 192, 190, 0.65)";
        context.shadowColor = "rgba(91, 192, 190, 0.65)";
        context.shadowBlur = 5;
        context.beginPath();
        for (let vertex = 0; vertex < 6; vertex += 1) {
          const angle = ring.angle + vertex * TAU / 6;
          const vx = x + Math.cos(angle) * radius;
          const vy = y + Math.sin(angle) * radius;
          context.moveTo(vx + 1.3, vy);
          context.arc(vx, vy, 1.3, 0, TAU);
        }
        context.fill();
        context.shadowBlur = 0;
      }

      context.fillStyle = "#1C2541";
      context.strokeStyle = "#5BC0BE";
      context.lineWidth = 1.1;
      for (const node of ingredients) {
        const x = node.x + node.offsetX;
        const y = node.y + node.offsetY;
        const proximity = pointer.inside ? Math.max(0, 1 - Math.hypot(x - pointer.x, y - pointer.y) / PROXIMITY) : 0;
        context.globalAlpha = 0.68 + proximity * 0.32;
        context.beginPath();
        context.arc(x, y, node.radius, 0, TAU);
        context.fill();
        context.stroke();
      }
      context.globalAlpha = 1;
    };

    const render = (now: number) => {
      frame = 0;
      if (!visible || document.hidden || reduced) return;
      const dt = Math.min(0.033, Math.max(0, (now - lastTime) / 1000));
      lastTime = now;
      pointer.presence += ((pointer.inside ? 1 : 0) - pointer.presence) * (1 - Math.exp(-dt * 8));
      for (let index = shocks.length - 1; index >= 0; index -= 1) {
        const shock = shocks[index];
        shock.front = (now - shock.start) / 1000 * SHOCK_SPEED;
        const t = Math.max(0, 1 - shock.front / SHOCK_RADIUS);
        shock.power = t * t * t * (t * (t * 6 - 15) + 10);
        if (shock.front > SHOCK_RADIUS + SHOCK_BAND * 3) shocks.splice(index, 1);
      }
      for (const ring of rings) updateParticle(ring, dt);
      for (const node of ingredients) updateParticle(node, dt);
      draw();
      frame = window.requestAnimationFrame(render);
    };

    const wake = () => {
      if (frame || !visible || document.hidden || reduced) return;
      lastTime = performance.now();
      frame = window.requestAnimationFrame(render);
    };

    const resize = () => {
      const bounds = canvas.getBoundingClientRect();
      const previousWidth = width;
      const previousHeight = height;
      width = Math.max(1, bounds.width);
      height = Math.max(1, bounds.height);
      const pixelRatio = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(width * pixelRatio);
      canvas.height = Math.round(height * pixelRatio);
      context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
      if (rings.length === 0) {
        for (let index = 0; index < RING_COUNT; index += 1) rings.push(createParticle(true, index));
        for (let index = 0; index < INGREDIENT_COUNT; index += 1) ingredients.push(createParticle(false, index));
      } else {
        for (const particle of [...rings, ...ingredients]) {
          particle.x *= width / previousWidth;
          particle.y *= height / previousHeight;
        }
      }
      pointer.inside = false;
      pointer.presence = 0;
      shocks.length = 0;
      draw();
      wake();
    };

    const locate = (event: PointerEvent) => {
      const bounds = canvas.getBoundingClientRect();
      pointer.x = event.clientX - bounds.left;
      pointer.y = event.clientY - bounds.top;
      pointer.inside = pointer.x >= 0 && pointer.x <= bounds.width && pointer.y >= 0 && pointer.y <= bounds.height;
    };

    const onMove = (event: PointerEvent) => {
      if (reduced || !visible || document.hidden) return;
      locate(event);
      wake();
    };

    const onDown = (event: PointerEvent) => {
      if (reduced || !visible || document.hidden) return;
      locate(event);
      if (!pointer.inside) return;
      shocks.push({ x: pointer.x, y: pointer.y, start: performance.now(), front: 0, power: 1 });
      if (shocks.length > 6) shocks.shift();
      wake();
    };

    const onLeave = () => { pointer.inside = false; };
    const onOut = (event: PointerEvent) => { if (!event.relatedTarget) onLeave(); };
    const onScroll = () => {
      scrolling = true;
      window.clearTimeout(scrollingTimer);
      scrollingTimer = window.setTimeout(() => {
        scrolling = false;
        scrollingTimer = 0;
      }, 75);
      onLeave();
    };
    const pause = () => {
      window.cancelAnimationFrame(frame);
      frame = 0;
      pointer.inside = false;
      pointer.presence = 0;
      shocks.length = 0;
    };
    const onVisibility = () => { if (document.hidden) pause(); else wake(); };
    const onMotionChange = () => {
      reduced = motionPreference.matches;
      pause();
      if (reduced) {
        for (const particle of [...rings, ...ingredients]) {
          particle.offsetX = 0;
          particle.offsetY = 0;
          particle.vx = 0;
          particle.vy = 0;
        }
        draw();
      } else wake();
    };

    const resizeObserver = new ResizeObserver(resize);
    const visibilityObserver = new IntersectionObserver(([entry]) => {
      if (!entry) return;
      visible = entry.isIntersecting;
      if (visible) wake();
      else pause();
    });
    resize();
    resizeObserver.observe(canvas);
    visibilityObserver.observe(canvas);
    window.addEventListener("pointermove", onMove, { passive: true });
    window.addEventListener("pointerdown", onDown, { passive: true });
    window.addEventListener("pointerout", onOut);
    window.addEventListener("blur", onLeave);
    window.addEventListener("scroll", onScroll, { passive: true });
    document.addEventListener("visibilitychange", onVisibility);
    motionPreference.addEventListener("change", onMotionChange);

    return () => {
      pause();
      resizeObserver.disconnect();
      visibilityObserver.disconnect();
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerdown", onDown);
      window.removeEventListener("pointerout", onOut);
      window.removeEventListener("blur", onLeave);
      window.removeEventListener("scroll", onScroll);
      window.clearTimeout(scrollingTimer);
      document.removeEventListener("visibilitychange", onVisibility);
      motionPreference.removeEventListener("change", onMotionChange);
    };
  }, []);

  return (
    <div aria-hidden="true" className="hero-ambient-field pointer-events-none absolute inset-0 z-0 overflow-hidden transform-gpu will-change-transform">
      <DotGrid
        baseColor="#3A506B"
        activeColor="#5BC0BE"
        dpr={1}
        dotSize={5}
        gap={22}
        proximity={185}
        strength={1.35}
        bounce={0.65}
        tension={0.32}
        shockRadius={SHOCK_RADIUS}
        shockStrength={SHOCK_STRENGTH}
        swell={1.1}
        stretch={0.65}
        glow={0.75}
        fade={0.2}
        opacity={0.75}
      />
      <canvas ref={canvasRef} className="hero-ambient-field__molecules pointer-events-none" />
      <div
        className="hero-ambient-field__vignette"
        style={{ backgroundImage: "radial-gradient(circle at 50% 48%, rgba(11, 19, 43, 0.52) 0%, rgba(11, 19, 43, 0.18) 55%, transparent 100%)" }}
      />
    </div>
  );
}
