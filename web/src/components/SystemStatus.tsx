import { ChevronDown } from "lucide-react";
import { useText } from "../i18n";
import type { Health } from "../useStatus";

type State = "on" | "idle" | "off" | "wait" | "unknown";

function Row({ label, value, detail, state }: { label: string; value: string; detail?: string; state?: State }) {
  return (
    <div className="system-row">
      <dt>
        {state && <span className="dot" data-state={state} />}
        {label}
      </dt>
      <dd title={detail}>
        {value}
        {detail && <span className="mono">{detail}</span>}
      </dd>
    </div>
  );
}

export function SystemStatus({ backend, status, sessionId, savedTurns }: Health & { sessionId: string; savedTurns: number }) {
  const { t, count } = useText();
  // Sin servidor no se sabe cómo están los demás servicios: no se da por hecho que hayan caído.
  const unavailable: { value: string; state: State } =
    backend === null
      ? { value: t.checking, state: "wait" }
      : backend
        ? { value: t.offline, state: "off" }
        : { value: t.unknown, state: "unknown" };
  const ollama = status?.ollama;
  const mongodb = status?.mongodb;
  const installed = ollama?.llm_installed && ollama.embedding_installed;

  return (
    <details className="system" open>
      <summary>
        {t.system}
        <ChevronDown size={16} aria-hidden="true" />
      </summary>
      <dl>
        <Row label="Ollama" {...(ollama?.online ? { value: t.online, state: "on" } : unavailable)} />
        <Row
          label={t.localModel}
          detail={ollama?.llm_model}
          {...(!ollama?.online
            ? unavailable
            : !installed
              ? { value: t.modelMissing, state: "off" }
              : ollama.llm_loaded
                ? { value: t.modelReady(ollama.llm_gpu_percent ?? 0), state: "on" }
                : { value: t.modelIdle, state: "idle" })}
        />
        <Row
          label={t.atlas}
          {...(mongodb?.online ? { value: `${t.online}, ${mongodb.latency_ms} ms`, state: "on" } : unavailable)}
        />
        <Row
          label={t.vectorIndex}
          {...(mongodb?.index_ready
            ? { value: t.indexReady(count(mongodb.chunks ?? 0)), state: "on" }
            : mongodb?.online
              ? { value: t.indexMissing, state: "off" }
              : unavailable)}
        />
        <Row
          label={t.memory}
          value={savedTurns ? t.memoryTurns(savedTurns) : t.memoryEmpty}
          state={savedTurns ? "on" : "idle"}
        />
        <Row label={t.session} value="" detail={sessionId.slice(0, 8)} />
      </dl>
    </details>
  );
}
