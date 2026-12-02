import { useEffect, useRef, useState } from "react";

type SplashState = "playing" | "fading" | "hidden";

interface IntroSplashProps {
  onExitStart: () => void;
}

interface MeasuredPath {
  path: Path2D;
  length: number;
}

interface LogoLayout {
  font: string;
  inkLeft: number;
  inkRight: number;
  textX: number;
  textY: number;
  symbolStart: number;
  symbolEnd: number;
  lockupWidth: number;
  lockupHeight: number;
  centerX: number;
  centerY: number;
}

const WIDTH = 1920;
const HEIGHT = 1080;
const OFFSCREEN_SCALE = 1.5;
const DURATION = 2800;
const REFERENCE_DURATION = 4.5;
const FADE_DURATION = 350;
const REDUCED_MOTION_DURATION = 400;
const FONT_TIMEOUT = 1200;
const WORD = "دوائي";
const GAP = 76;
const SYMBOL_WIDTH = 264;
const SVG_NS = "http://www.w3.org/2000/svg";

const clamp = (value: number) => Math.max(0, Math.min(1, value));
const segment = (value: number, start: number, end: number) => clamp((value - start) / (end - start));
const lerp = (start: number, end: number, amount: number) => start + (end - start) * amount;

function bezier(a: number, b: number, c: number, d: number) {
  const sample = (time: number, p: number, q: number) =>
    3 * (1 - time) ** 2 * time * p + 3 * (1 - time) * time ** 2 * q + time ** 3;
  return (value: number) => {
    if (value <= 0) return 0;
    if (value >= 1) return 1;
    let low = 0;
    let high = 1;
    let time = value;
    for (let index = 0; index < 24; index += 1) {
      time = (low + high) / 2;
      if (sample(time, a, c) < value) low = time;
      else high = time;
    }
    return sample(time, b, d);
  };
}

const easeOut = bezier(0.16, 1, 0.3, 1);
const easeBack = bezier(0.34, 1.56, 0.64, 1);
const easeInOut = bezier(0.45, 0.05, 0.2, 1);

function measurePath(data: string): MeasuredPath {
  const svg = document.createElementNS(SVG_NS, "svg");
  const element = document.createElementNS(SVG_NS, "path");
  element.setAttribute("d", data);
  svg.appendChild(element);
  return { path: new Path2D(data), length: element.getTotalLength() };
}

function measureLayout(context: CanvasRenderingContext2D): LogoLayout {
  context.direction = "rtl";
  context.textAlign = "left";
  context.textBaseline = "alphabetic";
  context.font = '900 200px Cairo, "Segoe UI", Tahoma, sans-serif';
  let metrics = context.measureText(WORD);
  const inkHeight = metrics.actualBoundingBoxAscent + metrics.actualBoundingBoxDescent;
  const clampedInkHeight = Math.max(150, Math.min(260, inkHeight || 200));
  const fontSize = Math.min(320, (200 * 280) / clampedInkHeight);
  const font = `900 ${fontSize}px Cairo, "Segoe UI", Tahoma, sans-serif`;
  context.font = font;
  metrics = context.measureText(WORD);
  const wordWidth = metrics.actualBoundingBoxLeft + metrics.actualBoundingBoxRight || metrics.width;
  const left = (WIDTH - (wordWidth + GAP + SYMBOL_WIDTH)) / 2;
  const symbolEnd = left + wordWidth + GAP;
  const minX = left;
  const maxX = symbolEnd + SYMBOL_WIDTH;
  const minY = 225;
  const maxY = 650;
  const centerX = (minX + maxX) / 2;
  const centerY = (minY + maxY) / 2;

  return {
    font,
    inkLeft: left,
    inkRight: left + wordWidth,
    textX: left + metrics.actualBoundingBoxLeft,
    textY: centerY + (metrics.actualBoundingBoxAscent - metrics.actualBoundingBoxDescent) / 2,
    symbolStart: centerX - SYMBOL_WIDTH / 2,
    symbolEnd,
    lockupWidth: maxX - minX,
    lockupHeight: maxY - minY,
    centerX,
    centerY,
  };
}

function palette(dark: boolean) {
  return dark
    ? { deep: "#f6f7f6", sage: "#8CA893", eye: "#1a2e23" }
    : { deep: "#2F4D3C", sage: "#8CA893", eye: "#f6f7f6" };
}

function drawPart(
  context: CanvasRenderingContext2D,
  part: MeasuredPath,
  drawProgress: number,
  fillProgress: number,
  alpha: number,
  deep: string,
) {
  context.globalAlpha = alpha * fillProgress;
  context.fillStyle = deep;
  context.fill(part.path);
  context.globalAlpha = alpha;
  context.strokeStyle = deep;
  context.lineWidth = 3;
  context.lineJoin = "round";
  context.setLineDash(drawProgress < 1 ? [part.length, part.length] : []);
  context.lineDashOffset = part.length * (1 - drawProgress);
  context.stroke(part.path);
  context.setLineDash([]);
}

function drawLogo(
  context: CanvasRenderingContext2D,
  time: number,
  colors: ReturnType<typeof palette>,
  layout: LogoLayout,
  shapes: { stem: MeasuredPath; cup: MeasuredPath; base: MeasuredPath; serpent: MeasuredPath; tail: Path2D; head: Path2D },
  serpentLayer: { canvas: HTMLCanvasElement; context: CanvasRenderingContext2D },
) {
  const wordProgress = easeOut(segment(time, 2.2, 3.1));
  const symbolX = lerp(layout.symbolStart, layout.symbolEnd, wordProgress);
  const bounce = easeBack(segment(time, 0, 1));
  const alpha = segment(time, 0, 0.25);
  const drawProgress = easeOut(segment(time, 0, 0.75));
  const fillProgress = segment(time, 0.55, 0.95);

  context.save();
  context.translate(symbolX - 962, (1 - bounce) * 40);
  drawPart(context, shapes.stem, drawProgress, fillProgress, alpha, colors.deep);

  const serpentProgress = easeInOut(segment(time, 0.9, 2));
  if (serpentProgress > 0.002) {
    context.globalAlpha = serpentProgress;
    context.fillStyle = colors.sage;
    context.fill(shapes.tail);

    const serpentContext = serpentLayer.context;
    serpentContext.setTransform(1, 0, 0, 1, 0, 0);
    serpentContext.clearRect(0, 0, serpentLayer.canvas.width, serpentLayer.canvas.height);
    serpentContext.setTransform(OFFSCREEN_SCALE, 0, 0, OFFSCREEN_SCALE, -900 * OFFSCREEN_SCALE, -190 * OFFSCREEN_SCALE);
    serpentContext.strokeStyle = colors.sage;
    serpentContext.lineWidth = 30;
    serpentContext.lineCap = "round";
    serpentContext.lineJoin = "round";
    serpentContext.setLineDash([shapes.serpent.length, shapes.serpent.length]);
    serpentContext.lineDashOffset = shapes.serpent.length * (1 - serpentProgress);
    serpentContext.stroke(shapes.serpent.path);
    serpentContext.setLineDash([]);
    serpentContext.globalCompositeOperation = "destination-out";
    const tailMask = serpentContext.createLinearGradient(1064, 0, 1124, 0);
    tailMask.addColorStop(0, "rgba(0,0,0,1)");
    tailMask.addColorStop(1, "rgba(0,0,0,0)");
    serpentContext.fillStyle = tailMask;
    serpentContext.fillRect(900, 575, 224, 65);
    serpentContext.globalCompositeOperation = "source-over";

    context.globalAlpha = 1;
    context.drawImage(serpentLayer.canvas, 900, 190, 380, 500);
    context.globalAlpha = serpentProgress;
    context.fillStyle = colors.sage;
    context.fill(shapes.head);
  }

  drawPart(context, shapes.cup, drawProgress, fillProgress, alpha, colors.deep);
  drawPart(context, shapes.base, drawProgress, fillProgress, alpha, colors.deep);

  const detail = easeBack(segment(time, 1.75, 2.05));
  if (detail > 0) {
    context.globalAlpha = 1;
    context.save();
    context.translate(1048, 248);
    context.scale(detail, detail);
    context.beginPath();
    context.arc(0, 0, 5.5, 0, Math.PI * 2);
    context.fillStyle = colors.eye;
    context.fill();
    context.restore();

    context.save();
    context.translate(1012, 278);
    context.scale(detail, detail);
    context.translate(-1012, -278);
    context.beginPath();
    context.moveTo(1022, 272);
    context.lineTo(1005, 275);
    context.moveTo(1005, 275);
    context.lineTo(999, 270);
    context.moveTo(1005, 275);
    context.lineTo(1009, 282);
    context.strokeStyle = colors.deep;
    context.lineWidth = 2.5;
    context.lineCap = "round";
    context.stroke();
    context.restore();
  }
  context.restore();

  if (wordProgress > 0) {
    const clipLeft = lerp(layout.inkRight + 90, layout.inkLeft - 90, wordProgress);
    const clipRight = symbolX - 22;
    if (clipRight > clipLeft) {
      context.save();
      context.beginPath();
      context.rect(clipLeft, 0, clipRight - clipLeft, HEIGHT);
      context.clip();
      context.globalAlpha = Math.min(1, wordProgress * 4);
      context.fillStyle = colors.deep;
      context.font = layout.font;
      context.direction = "rtl";
      context.textAlign = "left";
      context.fillText(WORD, layout.textX + (1 - wordProgress) * 50, layout.textY);
      context.restore();
    }
  }
}

function responsiveScale(viewportWidth: number, viewportHeight: number, layout: LogoLayout) {
  const padX = 24;
  const padY = 32;
  const targetWidth = viewportWidth < 640
    ? viewportWidth * 0.76
    : viewportWidth < 1024
      ? viewportWidth * 0.60
      : 660;
  return Math.min(
    targetWidth / layout.lockupWidth,
    Math.max(1, viewportWidth - padX * 2) / layout.lockupWidth,
    Math.max(1, viewportHeight - padY * 2) / layout.lockupHeight,
  );
}

export function IntroSplash({ onExitStart }: IntroSplashProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const frameRef = useRef<number | null>(null);
  const completionTimerRef = useRef<number | null>(null);
  const finishedRef = useRef(false);
  const onExitStartRef = useRef(onExitStart);
  const originalOverflowRef = useRef<string | null>(null);
  const [state, setState] = useState<SplashState>("playing");

  useEffect(() => {
    onExitStartRef.current = onExitStart;
  }, [onExitStart]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    originalOverflowRef.current = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    let disposed = false;
    let started = false;
    let layout: LogoLayout | null = null;
    let elapsed = 0;
    let startTime: number | null = null;
    let pixelRatio = 1;
    let viewportWidth = 1;
    let viewportHeight = 1;
    let fontTimer: number | null = null;
    let resizeObserver: ResizeObserver | null = null;
    const context = canvas.getContext("2d");
    const offscreen = document.createElement("canvas");
    offscreen.width = WIDTH * OFFSCREEN_SCALE;
    offscreen.height = HEIGHT * OFFSCREEN_SCALE;
    const offscreenContext = offscreen.getContext("2d");
    const serpentCanvas = document.createElement("canvas");
    serpentCanvas.width = 380 * OFFSCREEN_SCALE;
    serpentCanvas.height = 500 * OFFSCREEN_SCALE;
    const serpentContext = serpentCanvas.getContext("2d");
    const shapes = {
      stem: measurePath("M1078 402H1106V612H1078Z"),
      cup: measurePath("M962 298H1220C1214 358 1165 400 1106 402H1078C1018 400 968 358 962 298Z"),
      base: measurePath("M1015 645C1040 622 1068 614 1092 614C1122 614 1150 624 1167 645Z"),
      serpent: measurePath("M1064 612C1082 611 1106 607 1124 597C1148 583 1138 562 1110 554C1074 544 1036 536 1029 506C1022 474 1052 448 1102 432C1152 416 1195 393 1207 360C1214 342 1214 330 1209 302C1203 265 1168 232 1118 229C1082 227 1048 239 1024 261"),
      tail: new Path2D("M1064 612C1082 611 1106 607 1124 597C1128 592 1132 588 1136 585C1126 593 1119 600 1112 607C1094 611 1077 612 1064 612Z"),
      head: new Path2D("M1024 261C1032 251 1043 243 1056 240C1065 238 1074 241 1080 247C1077 253 1070 260 1062 265C1050 274 1037 276 1022 272C1021 268 1021 264 1024 261Z"),
    };

    const restoreBodyOverflow = () => {
      if (originalOverflowRef.current === null) return;
      document.body.style.overflow = originalOverflowRef.current;
      originalOverflowRef.current = null;
    };

    const finish = () => {
      if (disposed || finishedRef.current) return;
      finishedRef.current = true;
      disposed = true;
      if (frameRef.current !== null) cancelAnimationFrame(frameRef.current);
      frameRef.current = null;
      resizeObserver?.disconnect();
      window.removeEventListener("resize", resize);
      window.removeEventListener("orientationchange", resize);
      setState("fading");
      onExitStartRef.current();
      completionTimerRef.current = window.setTimeout(() => {
        restoreBodyOverflow();
        setState("hidden");
      }, FADE_DURATION);
    };

    const renderFrame = (frameElapsed: number) => {
      if (!context || !offscreenContext || !serpentContext || !layout) return;
      const dark = document.documentElement.classList.contains("dark");
      const background = dark ? "#1a2e23" : "#f6f7f6";
      const time = (frameElapsed / DURATION) * REFERENCE_DURATION;
      const colors = palette(dark);

      context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
      if (dark) {
        context.fillStyle = background;
      } else {
        const backgroundGradient = context.createRadialGradient(
          viewportWidth / 2,
          viewportHeight / 2,
          Math.min(viewportWidth, viewportHeight) * 0.3,
          viewportWidth / 2,
          viewportHeight / 2,
          Math.max(viewportWidth, viewportHeight) * 1.06,
        );
        backgroundGradient.addColorStop(0, "#f6f7f6");
        backgroundGradient.addColorStop(1, "#e8ebe8");
        context.fillStyle = backgroundGradient;
      }
      context.fillRect(0, 0, viewportWidth, viewportHeight);

      const pulse = segment(time, 0, 1.5);
      if (pulse > 0 && pulse < 1) {
        const alpha = (1 - pulse) * Math.min(1, pulse * 8) * 0.75;
        const radius = 60 + 520 * easeOut(pulse);
        const glow = context.createRadialGradient(viewportWidth / 2, viewportHeight / 2, 0, viewportWidth / 2, viewportHeight / 2, radius);
        glow.addColorStop(0, `rgba(140,168,147,${alpha})`);
        glow.addColorStop(1, "rgba(140,168,147,0)");
        context.fillStyle = glow;
        context.fillRect(0, 0, viewportWidth, viewportHeight);
      }

      offscreenContext.setTransform(1, 0, 0, 1, 0, 0);
      offscreenContext.clearRect(0, 0, offscreen.width, offscreen.height);
      offscreenContext.setTransform(OFFSCREEN_SCALE, 0, 0, OFFSCREEN_SCALE, 0, 0);
      drawLogo(offscreenContext, time, colors, layout, shapes, { canvas: serpentCanvas, context: serpentContext });

      const shimmer = segment(time, 3.1, 3.9);
      if (shimmer > 0 && shimmer < 1) {
        const x = lerp(-200, WIDTH + 200, easeInOut(shimmer));
        offscreenContext.save();
        offscreenContext.globalCompositeOperation = "source-atop";
        offscreenContext.setTransform(OFFSCREEN_SCALE, 0, -0.35 * OFFSCREEN_SCALE, OFFSCREEN_SCALE, 0.35 * 540 * OFFSCREEN_SCALE, 0);
        const shine = offscreenContext.createLinearGradient(x - 130, 0, x + 130, 0);
        shine.addColorStop(0, "rgba(255,255,255,0)");
        shine.addColorStop(0.5, "rgba(255,255,255,.6)");
        shine.addColorStop(1, "rgba(255,255,255,0)");
        offscreenContext.fillStyle = shine;
        offscreenContext.fillRect(x - 130, -200, 260, HEIGHT + 400);
        offscreenContext.restore();
      }

      const scale = responsiveScale(viewportWidth, viewportHeight, layout);
      context.setTransform(
        pixelRatio * scale,
        0,
        0,
        pixelRatio * scale,
        pixelRatio * (viewportWidth / 2 - layout.centerX * scale),
        pixelRatio * (viewportHeight / 2 - layout.centerY * scale),
      );
      context.drawImage(offscreen, 0, 0, offscreen.width, offscreen.height, 0, 0, WIDTH, HEIGHT);
      context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
    };

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      viewportWidth = rect.width;
      viewportHeight = rect.height;
      pixelRatio = Math.min(window.devicePixelRatio || 1, 2.5);
      const width = Math.max(1, Math.round(rect.width * pixelRatio));
      const height = Math.max(1, Math.round(rect.height * pixelRatio));
      if (canvas.width !== width) canvas.width = width;
      if (canvas.height !== height) canvas.height = height;
      if (started) renderFrame(elapsed);
    };

    const draw = (time: number) => {
      if (disposed || finishedRef.current) return;
      if (startTime === null) startTime = time;
      elapsed = Math.min(DURATION, time - startTime);
      renderFrame(elapsed);
      if (elapsed >= DURATION) {
        finish();
        return;
      }
      frameRef.current = window.requestAnimationFrame(draw);
    };

    const mediaQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    const begin = () => {
      if (disposed || finishedRef.current || started || !context) return;
      started = true;
      layout = measureLayout(context);
      if (mediaQuery.matches) {
        elapsed = DURATION;
        renderFrame(elapsed);
        completionTimerRef.current = window.setTimeout(finish, REDUCED_MOTION_DURATION);
        return;
      }
      frameRef.current = window.requestAnimationFrame(draw);
    };

    if (!context || !offscreenContext || !serpentContext) {
      finish();
    } else {
      resize();
      if (typeof ResizeObserver !== "undefined") {
        resizeObserver = new ResizeObserver(resize);
        resizeObserver.observe(canvas);
      }
      window.addEventListener("resize", resize);
      window.addEventListener("orientationchange", resize);
      const fontLoad = document.fonts
        ? Promise.all([document.fonts.ready, document.fonts.load("900 120px Cairo", WORD)]).catch(() => undefined)
        : Promise.resolve();
      const fontTimeout = new Promise<void>((resolve) => {
        fontTimer = window.setTimeout(resolve, FONT_TIMEOUT);
      });
      Promise.race([fontLoad, fontTimeout]).then(() => {
        if (fontTimer !== null) window.clearTimeout(fontTimer);
        fontTimer = null;
        begin();
      });
    }

    return () => {
      disposed = true;
      restoreBodyOverflow();
      resizeObserver?.disconnect();
      window.removeEventListener("resize", resize);
      window.removeEventListener("orientationchange", resize);
      if (frameRef.current !== null) cancelAnimationFrame(frameRef.current);
      if (completionTimerRef.current !== null) window.clearTimeout(completionTimerRef.current);
      if (fontTimer !== null) window.clearTimeout(fontTimer);
    };
  }, []);

  if (state === "hidden") return null;

  return (
    <div
      dir="ltr"
      className={`fixed inset-0 z-[9999] h-[100dvh] w-full overflow-hidden select-none pointer-events-none transition-opacity duration-[350ms] ${state === "fading" ? "opacity-0" : "opacity-100"}`}
      style={{ background: document.documentElement.classList.contains("dark") ? "#1a2e23" : "radial-gradient(circle at 50% 50%, #f6f7f6, #e8ebe8)" }}
    >
      <canvas ref={canvasRef} className="block h-full w-full" aria-label={WORD} role="img" />
    </div>
  );
}
