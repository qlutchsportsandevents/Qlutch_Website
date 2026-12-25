"use client";

import { useEffect, useRef } from "react";

/**
 * The muted clip behind the headline. It plays for everyone, reduced motion included (the team's choice).
 * Some phones block autoplay in battery-saver mode; there it starts on the visitor's first touch,
 * and the poster shows until then.
 */
export default function HeroVideo({ mp4, webm, poster }: { mp4: string; webm?: string; poster: string }) {
  const ref = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const video = ref.current;
    if (!video) return;
    const events = ["touchend", "click"] as const;
    const stop = () => events.forEach((e) => window.removeEventListener(e, start));
    // A refusal is expected here (autoplay blocked): keep listening for the next touch.
    const start = () => void video.play().then(stop, () => {});
    events.forEach((e) => window.addEventListener(e, start, { passive: true }));
    start();
    return stop;
  }, []);

  return (
    <video
      ref={ref}
      autoPlay
      muted
      loop
      playsInline
      preload="auto"
      poster={poster}
      className="hero-video absolute inset-0 h-full w-full object-cover"
    >
      {webm && <source src={webm} type="video/webm" />}
      <source src={mp4} type="video/mp4" />
    </video>
  );
}
