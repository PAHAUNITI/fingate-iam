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

    const resize = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = width;
      canvas.height = height;
    };
    resize();
    window.addEventListener("resize", resize);

    const flakeCount = width < 640 ? 34 : 58;
    const flakes: Flake[] = Array.from({ length: flakeCount }, () => ({
      x: Math.random() * width,
      y: Math.random() * height,
      r: 1.8 + Math.random() * 2.8,
      speedY: 0.45 + Math.random() * 0.95,
      drift: (Math.random() - 0.5) * 0.35,
      phase: Math.random() * Math.PI * 2,
      alpha: 0.55 + Math.random() * 0.4,
    }));

    const render = () => {
      ctx.clearRect(0, 0, width, height);
      for (const f of flakes) {
        f.y += f.speedY;
        f.phase += 0.015;
        f.x += f.drift + Math.sin(f.phase) * 0.28;
        if (f.y > height + 6) {
          f.y = -6;
          f.x = Math.random() * width;
        }
        if (f.x > width + 6) f.x = -6;
        if (f.x < -6) f.x = width + 6;

        // Glacial soft halo so snow is crisp on both Alabaster light & Obsidian dark surfaces
        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r + 1.2, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(120, 175, 220, ${(f.alpha * 0.32).toFixed(2)})`;
        ctx.fill();

        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(255, 255, 255, ${f.alpha.toFixed(2)})`;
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
  { color: "#F59E0B", glow: "rgba(245, 158, 11, 0.72)" },
  { color: "#EF4444", glow: "rgba(239, 68, 68, 0.72)" },
  { color: "#10B981", glow: "rgba(16, 185, 129, 0.72)" },
  { color: "#A3E635", glow: "rgba(163, 230, 53, 0.85)" },
  { color: "#38BDF8", glow: "rgba(56, 189, 248, 0.72)" },
];

export function FestiveGarland({ active }: { active: boolean }) {
  if (!active) return null;
  const bulbs = Array.from({ length: 24 }, (_, idx) => BULB_PALETTE[idx % BULB_PALETTE.length]);
  return (
    <div
      aria-hidden="true"
      data-testid="festive-garland"
      className="pointer-events-none relative w-full overflow-hidden h-5 select-none"
    >
      <div className="absolute inset-x-0 top-0 border-t-[2px] border-[#115E35]/50" />
      <div className="mx-auto flex max-w-6xl items-start justify-between px-3 sm:px-6">
        {bulbs.map((bulb, idx) => (
          <div
            key={idx}
            className={`flex flex-col items-center ${idx >= 12 ? "hidden sm:flex" : "flex"}`}
          >
            <span className="h-1.5 w-1.5 rounded-t-sm bg-[#0E1713]" />
            <span
              className={`h-3 w-2.5 rounded-full ${
                idx % 2 === 0 ? "garland-bulb-a" : "garland-bulb-b"
              }`}
              style={{
                backgroundColor: bulb?.color ?? "#A3E635",
                boxShadow: `0 2px 9px 1px ${bulb?.glow ?? "rgba(163,230,53,0.75)"}`,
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
