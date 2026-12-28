export type Language = "es" | "en";

export interface Source {
  number: number;
  title: string;
  section: string;
  url: string;
  score: number | null;
  excerpt: string;
}

export interface ToolRun {
  id: string;
  name: string;
  args: Record<string, string>;
  /** "running" solo existe en el navegador, hasta que llega el resultado. */
  status: "running" | "success" | "error";
  found?: boolean;
  duration_ms?: number;
  sources: Source[];
}

export type ErrorCode =
  | "mongodb_unavailable"
  | "index_unavailable"
  | "ollama_unavailable"
  | "ollama_error"
  | "model_missing"
  | "busy"
  | "internal_error"
  | "backend_offline";

export type AgentEvent =
  | { type: "tool_start"; id: string; name: string; args: Record<string, string> }
  | ({ type: "tool_end" } & Required<Omit<ToolRun, "status">> & { status: "success" | "error" })
  | { type: "token"; text: string }
  | { type: "done"; elapsed_ms: number; cited: number[] }
  | { type: "error"; code: ErrorCode };

export interface SavedTurn {
  question: string;
  answer: string;
  elapsed_ms: number | null;
  /** Cancelada por el usuario: el texto guardado está incompleto. */
  stopped: boolean;
  cited: number[];
  tools: ToolRun[];
}

export interface Turn extends SavedTurn {
  key: string;
  state: "working" | "done" | "stopped" | "error";
  error?: ErrorCode;
  /** El modelo no estaba en memoria al enviar la pregunta. */
  coldStart?: boolean;
}

export interface Session {
  id: string;
  title: string;
  updated_at: string;
}

export interface Status {
  ollama: {
    online: boolean;
    llm_model: string;
    llm_installed: boolean;
    llm_loaded: boolean;
    llm_gpu_percent: number | null;
    embedding_model: string;
    embedding_installed: boolean;
  };
  mongodb: {
    online: boolean;
    latency_ms: number | null;
    index_ready: boolean;
    pages: number | null;
    chunks: number | null;
  };
}
