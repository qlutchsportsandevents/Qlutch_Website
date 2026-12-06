"use client";

import { useEffect, useRef } from "react";
import Image from "next/image";
import { Play } from "lucide-react";

type Props = {
  mp4: string;
  webm?: string;
  poster: string;
  label: string;
  onOpen: () => void;
  className?: string;
  children?: React.ReactNode;
};

/**
 * Muted preview that plays on hover (mouse) or while mostly in view (touch).
 * Nothing downloads until then: preload="none" and a poster image.
 * Click/Enter opens the lightbox with sound.
 */
export default function VideoTile({ mp4, webm, poster, label, onOpen, className = "", children }: Props) {
  const video = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const v = video.current;
    if (!v) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const mouse = window.matchMedia("(hover: hover) and (pointer: fine)").matches;
    if (reduce || mouse) return; // mouse users get hover-play instead
    const io = new IntersectionObserver(
      ([e]) => (e.isIntersecting ? v.play().catch(() => {}) : v.pause()),
      { threshold: 0.6 },
    );
    io.observe(v);
    return () => io.disconnect();
  }, []);

  const play = () => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    video.current?.play().catch(() => {});
  };
  const stop = () => video.current?.pause();

  return (
    <button
      type="button"
      onClick={onOpen}
      onPointerEnter={(e) => e.pointerType === "mouse" && play()}
      onPointerLeave={(e) => e.pointerType === "mouse" && stop()}
      onFocus={play}
      onBlur={stop}
      aria-label={`Play ${label} with sound`}
      className={`group relative block overflow-hidden rounded-sm bg-panel text-left ${className}`}
    >
      <Image src={poster} alt="" fill sizes="(min-width: 1024px) 40vw, 90vw" className="object-cover" />
      <video
        ref={video}
        muted
        loop
        playsInline
        preload="none"
        poster={poster}
        aria-hidden="true"
        tabIndex={-1}
        className="absolute inset-0 h-full w-full object-cover transition-transform duration-700 ease-[cubic-bezier(0.16,1,0.3,1)] group-hover:scale-[1.03]"
      >
        {webm && <source src={webm} type="video/webm" />}
        <source src={mp4} type="video/mp4" />
      </video>
      <span className="absolute inset-0 bg-gradient-to-t from-ground/85 via-ground/10 to-transparent" />
      <span className="absolute top-4 right-4 grid h-12 w-12 place-items-center rounded-full bg-steel/90 text-ground transition-transform duration-300 group-hover:scale-110 group-active:scale-95">
        <Play size={18} fill="currentColor" aria-hidden />
      </span>
      {children}
    </button>
  );
}
