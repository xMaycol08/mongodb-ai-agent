import { useCallback, useEffect, useState } from "react";
import { fetchStatus } from "./api";
import type { Status } from "./types";

const INTERVAL = 20_000;

export interface Health {
  /** null mientras se hace la primera comprobación. */
  backend: boolean | null;
  status: Status | null;
}

/** Consulta el estado real cada 20 s, solo con la pestaña visible. */
export function useStatus() {
  const [health, setHealth] = useState<Health>({ backend: null, status: null });

  const refresh = useCallback(async () => {
    try {
      setHealth({ backend: true, status: await fetchStatus() });
    } catch {
      setHealth({ backend: false, status: null });
    }
  }, []);

  useEffect(() => {
    void refresh();
    const tick = () => {
      if (!document.hidden) void refresh();
    };
    const timer = setInterval(tick, INTERVAL);
    document.addEventListener("visibilitychange", tick);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [refresh]);

  return { ...health, refresh };
}
