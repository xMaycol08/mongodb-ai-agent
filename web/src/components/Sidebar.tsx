import { MessageSquarePlus } from "lucide-react";
import { useText } from "../i18n";
import type { Session } from "../types";
import { Mark } from "./Mark";

const DAY = 86_400_000;

function groupByDate(sessions: Session[]) {
  const today = new Date().setHours(0, 0, 0, 0);
  const groups: Record<"today" | "yesterday" | "earlier", Session[]> = { today: [], yesterday: [], earlier: [] };
  for (const session of sessions) {
    const time = new Date(session.updated_at).getTime();
    groups[time >= today ? "today" : time >= today - DAY ? "yesterday" : "earlier"].push(session);
  }
  return groups;
}

interface Props {
  sessions: Session[] | null;
  failed: boolean;
  currentId: string;
  locked: boolean;
  backend: boolean | null;
  onNew: () => void;
  onOpen: (id: string) => void;
}

export function Sidebar({ sessions, failed, currentId, locked, backend, onNew, onOpen }: Props) {
  const { t } = useText();
  const groups = groupByDate(sessions ?? []);
  const lockTitle = locked ? t.historyLocked : undefined;

  return (
    <>
      <div className="brand">
        <Mark />
        <div>
          <strong>MongoDB AI Agent</strong>
          <p>{t.tagline}</p>
        </div>
      </div>
      <button type="button" className="new-chat" onClick={onNew} disabled={locked} title={lockTitle}>
        <MessageSquarePlus size={17} aria-hidden="true" />
        {t.newChat}
      </button>
      <nav className="history" aria-label={t.history}>
        {failed && <p className="history-note">{t.historyError}</p>}
        {!failed && sessions?.length === 0 && <p className="history-note">{t.historyEmpty}</p>}
        {!sessions && !failed && (
          <div className="history-skeleton" aria-hidden="true">
            <i />
            <i />
            <i />
          </div>
        )}
        {(["today", "yesterday", "earlier"] as const).map(
          (name) =>
            groups[name].length > 0 && (
              <section key={name}>
                <h3>{t[name]}</h3>
                {groups[name].map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    className="history-item"
                    aria-current={s.id === currentId ? "page" : undefined}
                    disabled={locked && s.id !== currentId}
                    title={lockTitle && s.id !== currentId ? lockTitle : s.title}
                    onClick={() => onOpen(s.id)}
                  >
                    {s.title}
                  </button>
                ))}
              </section>
            ),
        )}
      </nav>
      <div className="sidebar-foot">
        <p className="connection" role="status">
          <span className="dot" data-state={backend === null ? "wait" : backend ? "on" : "off"} />
          {t.backend}: {backend === null ? t.checking : backend ? t.online : t.offline}
        </p>
        <p>{t.disclaimer}</p>
      </div>
    </>
  );
}
