import { useEffect, useRef } from "react";
import festiveMittens from "../assets/festive-mittens.png";
import festiveWreath from "../assets/festive-wreath.png";

interface Flake {
  x: number;
  y: number;
  r: number;
  speedY: number;
  drift: number;
  phase: number;
  alpha: number;
}

export function SnowfallCanvas({ active }: { active: boolean }) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    if (!active) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) return;

    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let animId = 0;
    let width = window.innerWidth;
    let height = window.innerHeight;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);

    const resize = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    window.addEventListener("resize", resize);

    const flakeCount = width < 640 ? 38 : 64;
    const flakes: Flake[] = Array.from({ length: flakeCount }, () => ({
      x: Math.random() * width,
      y: Math.random() * height,
      r: 1.8 + Math.random() * 2.9,
      speedY: 0.42 + Math.random() * 0.88,
      drift: (Math.random() - 0.5) * 0.32,
      phase: Math.random() * Math.PI * 2,
      alpha: 0.55 + Math.random() * 0.4,
    }));

    const clamp01 = (v: number) => (v < 0 ? 0 : v > 1 ? 1 : v);

    const render = () => {
      ctx.clearRect(0, 0, width, height);
      for (const f of flakes) {
        f.y += f.speedY;
        f.phase += 0.015;
        f.x += f.drift + Math.sin(f.phase) * 0.28;
        if (f.y > height + 16) {
          f.y = -16;
          f.x = Math.random() * width;
        }
        if (f.x > width + 14) f.x = -14;
        if (f.x < -14) f.x = width + 14;

        // Smooth edge fade so flakes dissolve softly instead of popping or vanishing sharply
        const topFade = clamp01((f.y + 14) / 72);
        const bottomFade = clamp01((height + 10 - f.y) / 115);
        const sideFade = clamp01(Math.min(f.x + 12, width + 12 - f.x) / 36);
        const effectiveAlpha = f.alpha * topFade * bottomFade * sideFade;
        if (effectiveAlpha <= 0.01) continue;

        const outerRadius = f.r * 2.15;
        const grad = ctx.createRadialGradient(f.x, f.y, 0, f.x, f.y, outerRadius);
        grad.addColorStop(0, `rgba(255, 255, 255, ${effectiveAlpha.toFixed(3)})`);
        grad.addColorStop(0.45, `rgba(232, 245, 255, ${(effectiveAlpha * 0.72).toFixed(3)})`);
        grad.addColorStop(0.75, `rgba(148, 197, 233, ${(effectiveAlpha * 0.25).toFixed(3)})`);
        grad.addColorStop(1, "rgba(148, 197, 233, 0)");

        ctx.beginPath();
        ctx.arc(f.x, f.y, outerRadius, 0, Math.PI * 2);
        ctx.fillStyle = grad;
        ctx.fill();
      }
      animId = window.requestAnimationFrame(render);
    };
    animId = window.requestAnimationFrame(render);

    return () => {
      window.cancelAnimationFrame(animId);
      window.removeEventListener("resize", resize);
    };
  }, [active]);

  if (!active) return null;
  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      data-testid="festive-snowfall"
      className="pointer-events-none fixed inset-0 z-40"
    />
  );
}

const BULB_PALETTE = [
  { color: "#F59E0B", glow: "rgba(245, 158, 11, 0.75)" },
  { color: "#EF4444", glow: "rgba(239, 68, 68, 0.75)" },
  { color: "#10B981", glow: "rgba(16, 185, 129, 0.75)" },
  { color: "#A3E635", glow: "rgba(163, 230, 53, 0.88)" },
  { color: "#38BDF8", glow: "rgba(56, 189, 248, 0.78)" },
];

export function FestiveGarland({
  active,
  placement = "top",
}: {
  active: boolean;
  placement?: "top" | "header-edge";
}) {
  if (!active) return null;
  const bulbs = Array.from({ length: 24 }, (_, idx) => BULB_PALETTE[idx % BULB_PALETTE.length]);
  const positionClass =
    placement === "header-edge"
      ? "pointer-events-none absolute inset-x-0 top-full -mt-[2px] w-full overflow-visible h-5 select-none z-20"
      : "pointer-events-none relative w-full overflow-visible h-6 select-none z-20";
  return (
    <div aria-hidden="true" data-testid="festive-garland" className={positionClass}>
      <div className="absolute inset-x-0 top-0 border-t-[2px] border-[#115E35]/55" />
      <div className="mx-auto flex max-w-6xl items-start justify-between px-3 sm:px-6 overflow-visible">
        {bulbs.map((bulb, idx) => (
          <div
            key={idx}
            className={`flex flex-col items-center overflow-visible ${idx >= 12 ? "hidden sm:flex" : "flex"}`}
          >
            <span className="h-1.5 w-1.5 rounded-t-sm bg-[#0E1713]" />
            <span
              className={`h-3 w-2.5 rounded-full ${
                idx % 2 === 0 ? "garland-bulb-a" : "garland-bulb-b"
              }`}
              style={{
                backgroundColor: bulb?.color ?? "#A3E635",
                boxShadow: `0 2px 10px 2px ${bulb?.glow ?? "rgba(163,230,53,0.78)"}`,
              }}
            />
          </div>
        ))}
      </div>
    </div>
  );
}

export function FestiveOrnament({
  variant,
  className = "",
  alt,
}: {
  variant: "wreath" | "mittens";
  className?: string;
  alt: string;
}) {
  return (
    <img
      src={variant === "wreath" ? festiveWreath : festiveMittens}
      alt={alt}
      aria-hidden="true"
      className={`festive-only pointer-events-none select-none object-contain drop-shadow-md ${className}`}
    />
  );
}
