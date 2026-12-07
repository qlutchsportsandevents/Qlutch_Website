"use client";

import { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { AnimatePresence, m } from "motion/react";
import { X } from "lucide-react";
import { lockScroll } from "@/lib/scroll";

export type LightboxMedia = {
  title: string;
  meta?: string;
  vertical?: boolean;
} & (
  | { kind?: "video"; mp4: string; webm?: string; poster: string }
  | { kind: "image"; src: string; alt: string; width: number; height: number }
);

/** Fullscreen photo or video (with sound). Esc or the close button ends it; focus stays inside. */
export default function Lightbox({
  media,
  onClose,
}: {
  media: LightboxMedia | null;
  onClose: () => void;
}) {
  const closeRef = useRef<HTMLButtonElement>(null);
  const boxRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!media) return;
    const previous = document.activeElement as HTMLElement | null;
    lockScroll(true);
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "Tab" && boxRef.current) {
        const f = boxRef.current.querySelectorAll<HTMLElement>("button, video");
        const first = f[0];
        const last = f[f.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      lockScroll(false);
      previous?.focus?.();
    };
  }, [media, onClose]);

  if (typeof document === "undefined") return null;

  return createPortal(
    <AnimatePresence>
      {media && (
        <m.div
          key="lightbox"
          ref={boxRef}
          role="dialog"
          aria-modal="true"
          aria-label={media.title}
          className="fixed inset-0 z-[80] grid place-items-center bg-ground/95 p-4 backdrop-blur-md md:p-10"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0, transition: { duration: 0.18 } }}
          onClick={(e) => e.target === e.currentTarget && onClose()}
        >
          <button
            ref={closeRef}
            type="button"
            onClick={onClose}
            aria-label={media.kind === "image" ? "Close photo" : "Close video"}
            className="absolute top-4 right-4 grid h-12 w-12 place-items-center rounded-full bg-panel-2 text-steel transition-transform hover:scale-105 active:scale-95 md:top-6 md:right-6"
          >
            <X size={22} />
          </button>
          <m.figure
            initial={{ scale: 0.92, y: 20 }}
            animate={{ scale: 1, y: 0 }}
            exit={{ scale: 0.96, y: 10, transition: { duration: 0.18 } }}
            transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
            className={`flex max-h-full flex-col gap-3 ${media.vertical ? "w-auto" : "w-full max-w-5xl"}`}
          >
            {media.kind === "image" ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={media.src}
                alt={media.alt}
                width={media.width}
                height={media.height}
                className="max-h-[80vh] w-full rounded-sm object-contain"
              />
            ) : (
            <video
              controls
              autoPlay
              playsInline
              poster={media.poster}
              className={`rounded-sm bg-black ${
                media.vertical ? "max-h-[80vh] aspect-[9/16]" : "aspect-video w-full max-h-[80vh]"
              }`}
            >
              {media.webm && <source src={media.webm} type="video/webm" />}
              <source src={media.mp4} type="video/mp4" />
            </video>
            )}
            <figcaption className="text-sm text-muted">
              <span className="font-semibold text-steel">{media.title}</span>
              {media.meta && <span> · {media.meta}</span>}
            </figcaption>
          </m.figure>
        </m.div>
      )}
    </AnimatePresence>,
    document.body,
  );
}
