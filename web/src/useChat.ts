import { useCallback, useEffect, useRef, useState } from "react";
import { fetchTurns, streamAnswer } from "./api";
import { withoutRetried } from "./turns";
import type { AgentEvent, Language, Turn } from "./types";

const HASH = /^#\/c\/([0-9a-f-]{36})$/;
const sessionFromUrl = () => HASH.exec(location.hash)?.[1];

function applyEvent(turn: Turn, event: AgentEvent): Turn {
  switch (event.type) {
    case "tool_start": {
      const { type: _, ...call } = event;
      return { ...turn, tools: [...turn.tools, { ...call, status: "running", sources: [] }] };
    }
    case "tool_end": {
      const { type: _, ...result } = event;
      return { ...turn, tools: turn.tools.map((t) => (t.id === event.id ? result : t)) };
    }
    case "token":
      return { ...turn, answer: turn.answer + event.text };
    case "done":
      return { ...turn, state: "done", elapsed_ms: event.elapsed_ms, cited: event.cited };
    case "error":
      return { ...turn, state: "error", error: event.code };
  }
}

/** Una conversación: su identificador vive en la URL y sus mensajes, en Atlas. */
export function useChat(onSaved: () => void) {
  const [sessionId, setSessionId] = useState(() => sessionFromUrl() ?? crypto.randomUUID());
  const [turns, setTurns] = useState<Turn[]>([]);
  const [loading, setLoading] = useState(false);
  const [notFound, setNotFound] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const busy = turns.at(-1)?.state === "working";

  const open = useCallback(async (id: string) => {
    controller.current?.abort();
    controller.current = null;
    setSessionId(id);
    setTurns([]);
    setNotFound(false);
    setLoading(true);
    try {
      const saved = await fetchTurns(id);
      if (sessionFromUrl() !== id) return;
      setTurns(withoutRetried(saved).map((t, i) => ({ ...t, key: `${id}-${i}`, state: t.stopped ? "stopped" : "done" })));
    } catch {
      if (sessionFromUrl() === id) setNotFound(true);
    } finally {
      if (sessionFromUrl() === id) setLoading(false);
    }
  }, []);

  const reset = useCallback(() => {
    controller.current?.abort();
    controller.current = null;
    setSessionId(crypto.randomUUID());
    setTurns([]);
    setNotFound(false);
    setLoading(false);
  }, []);

  // La URL manda: recargar, retroceder o compartir el enlace en este equipo abre la misma conversación.
  const current = useRef(sessionId);
  current.current = sessionId;
  useEffect(() => {
    const sync = () => {
      const id = sessionFromUrl();
      if (!id) reset();
      else if (id !== current.current) void open(id);
    };
    const initial = sessionFromUrl();
    if (initial) void open(initial);
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, [open, reset]);

  const send = useCallback(
    async (question: string, language: Language, coldStart: boolean) => {
      const abort = new AbortController();
      controller.current = abort;
      setNotFound(false);
      const key = crypto.randomUUID();
      const update = (change: (turn: Turn) => Turn) =>
        setTurns((all) => all.map((t) => (t.key === key ? change(t) : t)));
      setTurns((all) => [
        // Un intento fallido se sustituye por el nuevo.
        ...all.filter((t) => t.state !== "error" || t.question !== question),
        { key, question, answer: "", tools: [], cited: [], elapsed_ms: null, stopped: false, state: "working", coldStart },
      ]);
      history.replaceState(null, "", `#/c/${sessionId}`);

      // Los tokens se agrupan por fotograma para no redibujar el Markdown con cada uno.
      let queue: AgentEvent[] = [];
      let frame = 0;
      const flush = () => {
        cancelAnimationFrame(frame);
        frame = 0;
        const events = queue;
        queue = [];
        if (events.length) update((turn) => events.reduce(applyEvent, turn));
      };
      try {
        for await (const event of streamAnswer(sessionId, question, language, abort.signal)) {
          queue.push(event);
          if (event.type !== "token") flush();
          else frame ||= requestAnimationFrame(flush);
        }
        flush();
        update((t) => (t.state === "working" ? { ...t, state: "error", error: "backend_offline" } : t));
      } catch {
        flush();
        update((t) =>
          t.state !== "working"
            ? t
            : abort.signal.aborted
              ? { ...t, state: "stopped" }
              : { ...t, state: "error", error: "backend_offline" },
        );
      }
      onSaved();
    },
    [sessionId, onSaved],
  );

  const stop = useCallback(() => controller.current?.abort(), []);
  return { sessionId, turns, busy, loading, notFound, send, stop };
}
