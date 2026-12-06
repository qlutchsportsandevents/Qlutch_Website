"use client";

import { LazyMotion, MotionConfig } from "motion/react";

// Load Motion's feature bundle (drag, layout) after first paint.
const loadFeatures = () => import("./motion-features").then((m) => m.default);

export default function MotionProvider({ children }: { children: React.ReactNode }) {
  return (
    <LazyMotion features={loadFeatures} strict>
      {/* "user": Motion follows prefers-reduced-motion for transforms */}
      <MotionConfig reducedMotion="user">{children}</MotionConfig>
    </LazyMotion>
  );
}
