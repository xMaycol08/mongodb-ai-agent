import { ArrowUpRight, BookOpenText, Check, ListTree, LoaderCircle, Search, TriangleAlert, Waypoints } from "lucide-react";
import { useEffect, useRef } from "react";
import { useText } from "../i18n";
import type { Source, ToolRun, Turn } from "../types";

const ICONS = { search_docs: Search, get_page: BookOpenText, list_topics: ListTree };

function SourceCard({ source, cited, focused }: { source: Source; cited: boolean; focused: boolean }) {
  const { t, score } = useText();
  const ref = useRef<HTMLLIElement>(null);
  // La flecha acompaña siempre a la última palabra.
  const lastWord = source.title.lastIndexOf(" ") + 1;
  useEffect(() => {
    if (focused) ref.current?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [focused]);

  return (
    <li ref={ref} className="source" data-cited={cited} data-focused={focused}>
      <span className="source-number">{source.number}</span>
      <div>
        <a href={source.url} target="_blank" rel="noopener noreferrer" title={t.openDocs}>
          {source.title.slice(0, lastWord)}
          <span className="nowrap">
            {source.title.slice(lastWord)}
            <ArrowUpRight size={14} aria-hidden="true" />
          </span>
        </a>
        {source.section && source.section !== source.title && <p className="source-section">{source.section}</p>}
        <p className="source-excerpt" lang="en">
          {source.excerpt}
        </p>
        <p className="source-meta">
          {source.score === null ? (
            <span>{t.fullPage}</span>
          ) : (
            <>
              <span>{t.similarity}</span>
              <span className="meter" aria-hidden="true">
                <i style={{ transform: `scaleX(${source.score})` }} />
              </span>
              <span className="mono">{score(source.score)}</span>
            </>
          )}
          {cited && <span className="cited-tag">{t.cited}</span>}
        </p>
      </div>
    </li>
  );
}

function ToolStep({ tool }: { tool: ToolRun }) {
  const { t, seconds } = useText();
  const Icon = ICONS[tool.name as keyof typeof ICONS] ?? Search;
  const argument = Object.values(tool.args)[0];
  const state = tool.status === "success" && tool.found === false ? "empty" : tool.status;
  return (
    <li className="tool" data-state={state}>
      <span className="tool-icon">
        <Icon size={16} aria-hidden="true" />
      </span>
      <div>
        <p className="tool-name">
          {t.tools[tool.name] ?? tool.name}
          <code>{tool.name}</code>
        </p>
        {argument && (
          <p className="tool-argument" lang="en">
            {argument}
          </p>
        )}
        <p className="tool-state">
          {state === "running" && <LoaderCircle size={14} className="spin" aria-hidden="true" />}
          {state === "success" && <Check size={14} aria-hidden="true" />}
          {(state === "error" || state === "empty") && <TriangleAlert size={14} aria-hidden="true" />}
          {{ running: t.running, success: t.success, error: t.failed, empty: t.nothingFound }[state]}
          {tool.duration_ms !== undefined && <span className="mono">{seconds(tool.duration_ms)}</span>}
        </p>
      </div>
    </li>
  );
}

export function ActivityPanel({ turn, focusedSource }: { turn: Turn | undefined; focusedSource: number | null }) {
  const { t, seconds } = useText();
  if (!turn)
    return (
      <div className="panel-blank">
        <Waypoints size={30} strokeWidth={1.5} aria-hidden="true" />
        <p className="panel-empty">{t.activityEmpty}</p>
      </div>
    );

  const sources = turn.tools.flatMap((tool) => tool.sources);
  const cited = new Set(turn.cited);
  return (
    <div className="activity" key={turn.key}>
      <p className="activity-question">{turn.question}</p>
      {turn.tools.length > 0 && (
        <ol className="tools">
          {turn.tools.map((tool) => (
            <ToolStep key={tool.id} tool={tool} />
          ))}
        </ol>
      )}
      {turn.tools.length === 0 && turn.state === "done" && <p className="panel-empty">{t.activityChat}</p>}
      {turn.elapsed_ms !== null && (
        <p className="total-time">
          {t.totalTime}
          <span className="mono">{seconds(turn.elapsed_ms)}</span>
        </p>
      )}
      {sources.length > 0 && (
        <>
          <h3>{t.sources}</h3>
          <ul className="sources">
            {sources.map((s) => (
              <SourceCard key={s.number} source={s} cited={cited.has(s.number)} focused={focusedSource === s.number} />
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
