import { readEvents } from "./sse";
import type { AgentEvent, Language, SavedTurn, Session, Status } from "./types";

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(String(response.status));
  return response.json() as Promise<T>;
}

export const fetchStatus = () => getJson<Status>("/api/status");
export const fetchSessions = () => getJson<Session[]>("/api/sessions");
export const fetchTurns = async (id: string) => (await getJson<{ turns: SavedTurn[] }>(`/api/sessions/${id}`)).turns;

/** Pide cargar el modelo en memoria; si falla, la propia pregunta mostrará el error. */
export const warmUp = () => void fetch("/api/warmup", { method: "POST" }).catch(() => undefined);

export async function* streamAnswer(
  sessionId: string,
  message: string,
  language: Language,
  signal: AbortSignal,
): AsyncGenerator<AgentEvent> {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, message, language }),
    signal,
  });
  if (!response.ok || !response.body) throw new Error(String(response.status));
  yield* readEvents(response.body);
}
