"use client";

import { useSyncExternalStore } from "react";

const subscribers = new Map<string, (cb: () => void) => () => void>();

/** One stable subscribe function per query, so React does not resubscribe each render. */
function subscribeMQ(query: string) {
  let fn = subscribers.get(query);
  if (!fn) {
    fn = makeSubscribe(query);
    subscribers.set(query, fn);
  }
  return fn;
}

function makeSubscribe(query: string) {
  return (cb: () => void) => {
    const mql = window.matchMedia(query);
    mql.addEventListener("change", cb);
    return () => mql.removeEventListener("change", cb);
  };
}

/** Live media-query match; false during server render. */
export function useMediaQuery(query: string) {
  return useSyncExternalStore(
    subscribeMQ(query),
    () => window.matchMedia(query).matches,
    () => false,
  );
}

export const useReducedMotion = () => useMediaQuery("(prefers-reduced-motion: reduce)");
export const useFinePointer = () => useMediaQuery("(hover: hover) and (pointer: fine)");
