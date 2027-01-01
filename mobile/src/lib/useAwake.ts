import { activateKeepAwakeAsync, deactivateKeepAwake } from "expo-keep-awake";
import { useEffect } from "react";

const TAG = "scoring";
const ignore = () => {}; // the screen may just go off as usual

/** Keep the screen on while a match is being scored. */
export function useAwake(): void {
  useEffect(() => {
    activateKeepAwakeAsync(TAG).catch(ignore);
    return () => void deactivateKeepAwake(TAG).catch(ignore);
  }, []);
}
