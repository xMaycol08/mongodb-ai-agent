import { CircleAlert, CircleStop, FileText, MessageCircle, RotateCcw } from "lucide-react";
import { memo, useCallback, useEffect, useState } from "react";
import { useText } from "../i18n";
import { withoutSourceList } from "../citations";
import type { Turn } from "../types";
import { Answer } from "./Answer";
import { CopyButton } from "./CopyButton";

function Progress({ turn }: { turn: Turn }) {
  const { t, seconds } = useText();
  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    const start = performance.now();
    const timer = setInterval(() => setElapsed(performance.now() - start), 100);
    return () => clearInterval(timer);
  }, []);

  const last = turn.tools.at(-1);
  const passages = turn.tools.reduce((n, tool) => n + tool.sources.length, 0);
  let label = t.choosing;
  if (last?.status === "running") label = t.tools[last.name] ?? last.name;
  else if (last) label = passages ? t.writingFrom(passages) : t.writing;
  else if (turn.coldStart) label = t.coldStart;

  return (
    <div className="progress" role="status">
      <span className="pulse" aria-hidden="true">
        <i />
        <i />
        <i />
      </span>
      <div>
        <p>
          {label}
          <span className="progress-time" aria-hidden="true">
            {seconds(elapsed)}
          </span>
        </p>
        {turn.coldStart && !last && <p className="progress-hint">{t.coldStartHint}</p>}
      </div>
    </div>
  );
}

interface Props {
  turn: Turn;
  selected: boolean;
  onSelect: (key: string, source?: number) => void;
  onRetry: (question: string) => void;
}

export const TurnView = memo(function TurnView({ turn, selected, onSelect, onRetry }: Props) {
  const { t, seconds } = useText();
  const sources = turn.tools.flatMap((tool) => tool.sources);
  const cite = useCallback((n: number) => onSelect(turn.key, n), [onSelect, turn.key]);
  const answer = withoutSourceList(turn.answer);
  const long = turn.question.length > 140;

  return (
    <article className="turn" data-selected={selected}>
      <h2 className={long ? "question question-long" : "question"}>{turn.question}</h2>
      {turn.answer && (
        <div data-streaming={turn.state === "working"}>
          <Answer text={answer} sourceNumbers={sources.map((s) => s.number)} onCite={cite} />
        </div>
      )}
      {turn.state === "working" && !turn.answer && <Progress turn={turn} />}
      {turn.state === "stopped" && (
        <p className="notice">
          <CircleStop size={16} aria-hidden="true" />
          <span>{turn.answer ? t.stopped : t.unfinished}</span>
        </p>
      )}
      {turn.state === "error" && (
        <div className="notice notice-error" role="alert">
          <CircleAlert size={16} aria-hidden="true" />
          <span>{t.errors[turn.error ?? "internal_error"]}</span>
          <button type="button" className="quiet-button" onClick={() => onRetry(turn.question)}>
            <RotateCcw size={15} aria-hidden="true" />
            {t.retry}
          </button>
        </div>
      )}
      {turn.state === "done" && (
        <footer className="turn-footer">
          <button type="button" className="quiet-button" data-active={selected} onClick={() => onSelect(turn.key)}>
            {turn.tools.length ? <FileText size={15} aria-hidden="true" /> : <MessageCircle size={15} aria-hidden="true" />}
            {sources.length ? t.sourcesCount(sources.length) : turn.tools.length ? t.tools[turn.tools[0]!.name] : t.noTools}
          </button>
          {turn.elapsed_ms !== null && <span className="turn-time">{seconds(turn.elapsed_ms)}</span>}
          <CopyButton getText={() => answer} label={t.copyAnswer} />
        </footer>
      )}
    </article>
  );
});
