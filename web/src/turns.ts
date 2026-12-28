import type { SavedTurn } from "./types.ts";

/** Omite los intentos sin respuesta que se repitieron justo después con la misma pregunta. */
export function withoutRetried(turns: SavedTurn[]): SavedTurn[] {
  return turns.filter((turn, i) => turn.answer || turn.question !== turns[i + 1]?.question);
}
