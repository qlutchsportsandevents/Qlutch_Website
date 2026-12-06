"use client";

import { useRef } from "react";
import { m, useMotionValue, useSpring } from "motion/react";
import { ArrowUpRight } from "lucide-react";

type Props = {
  href: string;
  children: React.ReactNode;
  variant?: "primary" | "ghost";
  className?: string;
  /** External links open in a new tab. */
  external?: boolean;
  icon?: React.ReactNode;
};

/**
 * A link that leans toward the pointer (mouse only) and springs back.
 * Label moves a little less than the button for depth. Press scales to 0.97.
 */
export default function MagneticButton({
  href,
  children,
  variant = "primary",
  className = "",
  external = true,
  icon,
}: Props) {
  const ref = useRef<HTMLAnchorElement>(null);
  const x = useMotionValue(0);
  const y = useMotionValue(0);
  const spring = { stiffness: 220, damping: 16, mass: 0.5 };
  const sx = useSpring(x, spring);
  const sy = useSpring(y, spring);
  const lx = useSpring(useMotionValue(0), spring);
  const ly = useSpring(useMotionValue(0), spring);

  const onMove = (e: React.PointerEvent) => {
    if (e.pointerType !== "mouse" || !ref.current) return;
    const r = ref.current.getBoundingClientRect();
    const dx = e.clientX - (r.left + r.width / 2);
    const dy = e.clientY - (r.top + r.height / 2);
    x.set(dx * 0.3);
    y.set(dy * 0.4);
    lx.set(dx * 0.12);
    ly.set(dy * 0.15);
  };
  const reset = () => {
    x.set(0);
    y.set(0);
    lx.set(0);
    ly.set(0);
  };

  return (
    <m.a
      ref={ref}
      href={href}
      {...(external ? { target: "_blank", rel: "noopener noreferrer" } : {})}
      onPointerMove={onMove}
      onPointerLeave={reset}
      style={{ x: sx, y: sy }}
      whileTap={{ scale: 0.97 }}
      className={`btn ${variant === "primary" ? "btn-primary" : "btn-ghost"} min-h-14 px-7 text-base ${className}`}
    >
      <m.span style={{ x: lx, y: ly }} className="inline-flex items-center gap-2.5">
        {icon}
        {children}
        <ArrowUpRight size={18} className="btn-icon" aria-hidden />
      </m.span>
    </m.a>
  );
}
