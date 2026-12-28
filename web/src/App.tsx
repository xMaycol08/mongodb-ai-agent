import { ArrowDown, CornerDownRight, Menu, PanelRight, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { fetchSessions, warmUp } from "./api";
import { ActivityPanel } from "./components/ActivityPanel";
import { Composer } from "./components/Composer";
import { Mark } from "./components/Mark";
import { Sidebar } from "./components/Sidebar";
import { SystemStatus } from "./components/SystemStatus";
import { TurnView } from "./components/TurnView";
import { dictionaries, LanguageContext, readLanguage, saveLanguage, useText } from "./i18n";
import type { Language, Session } from "./types";
import { useChat } from "./useChat";
import { useStatus } from "./useStatus";

export function App() {
  const [language, setLanguage] = useState(readLanguage);
  useEffect(() => {
    document.documentElement.lang = language;
    document.title = `MongoDB AI Agent | ${dictionaries[language].tagline}`;
    saveLanguage(language);
  }, [language]);
  return (
    <LanguageContext value={language}>
      <Workspace onLanguage={setLanguage} />
    </LanguageContext>
  );
}

function LanguageSwitch({ onChange }: { onChange: (language: Language) => void }) {
  const { t, language } = useText();
  return (
    <div className="language" role="group" aria-label={t.language}>
      {(["es", "en"] as const).map((code) => (
        <button key={code} type="button" lang={code} aria-pressed={language === code} onClick={() => onChange(code)}
          aria-label={code === "es" ? "Español" : "English"}>
          {code.toUpperCase()}
        </button>
      ))}
    </div>
  );
}

function Workspace({ onLanguage }: { onLanguage: (language: Language) => void }) {
  const { t, language } = useText();
  const { backend, status, refresh } = useStatus();
  const [sessions, setSessions] = useState<Session[] | null>(null);
  const [historyFailed, setHistoryFailed] = useState(false);
  const [drawer, setDrawer] = useState<"history" | "activity" | null>(null);
  const [selection, setSelection] = useState<{ key: string; source: number | null } | null>(null);

  const loadSessions = useCallback(async () => {
    try {
      setSessions(await fetchSessions());
      setHistoryFailed(false);
    } catch {
      setHistoryFailed(true);
    }
  }, []);
  const refreshAll = useCallback(() => {
    void loadSessions();
    void refresh();
  }, [loadSessions, refresh]);
  // Se carga al abrir y otra vez cuando el servidor vuelve tras una caída.
  const offline = backend === false;
  useEffect(() => {
    if (!offline) void loadSessions();
  }, [offline, loadSessions]);

  const chat = useChat(refreshAll);
  const { turns, busy, sessionId } = chat;
  const activeTurn = turns.find((turn) => turn.key === selection?.key) ?? turns.at(-1);

  const send = useCallback(
    (question: string) => {
      setSelection(null);
      followEnd.current = true;
      void chat.send(question, language, status?.ollama.online === true && !status.ollama.llm_loaded);
    },
    [chat.send, language, status],
  );
  const select = useCallback((key: string, source?: number) => {
    setSelection({ key, source: source ?? null });
    setDrawer("activity");
  }, []);
  const go = (hash: string) => {
    setSelection(null);
    setDrawer(null);
    location.hash = hash;
  };

  // El texto se sigue solo si el lector ya está al final.
  const scroller = useRef<HTMLDivElement>(null);
  const followEnd = useRef(true);
  const [atEnd, setAtEnd] = useState(true);
  useEffect(() => {
    const el = scroller.current;
    if (el && followEnd.current) el.scrollTop = el.scrollHeight;
  }, [turns]);
  useEffect(() => {
    followEnd.current = true;
  }, [sessionId]);

  useEffect(() => {
    if (!drawer) return;
    const close = (e: KeyboardEvent) => e.key === "Escape" && setDrawer(null);
    window.addEventListener("keydown", close);
    // El foco entra en el panel deslizante y vuelve a su sitio al cerrarlo.
    const opener = document.activeElement as HTMLElement | null;
    const button = document.querySelector<HTMLElement>(
      drawer === "history" ? ".sidebar .drawer-close" : ".panel .drawer-close",
    );
    button?.focus({ preventScroll: true });
    return () => {
      window.removeEventListener("keydown", close);
      if (button?.offsetParent) opener?.focus({ preventScroll: true });
    };
  }, [drawer]);

  const title = useMemo(() => sessions?.find((s) => s.id === sessionId)?.title, [sessions, sessionId]);
  const empty = turns.length === 0 && !chat.loading && !chat.notFound;
  const askedMemory = turns.some((turn) => Object.values(dictionaries).some((d) => d.memorySuggestion === turn.question));
  const savedTurns = turns.filter((turn) => turn.state === "done").length;

  return (
    <div className="app" data-drawer={drawer ?? undefined}>
      <aside className="sidebar">
        <button type="button" className="icon-button drawer-close" onClick={() => setDrawer(null)} aria-label={t.close}>
          <X size={18} />
        </button>
        <Sidebar
          sessions={sessions}
          failed={historyFailed}
          currentId={sessionId}
          locked={busy}
          backend={backend}
          onNew={() => (location.hash ? go("") : setDrawer(null))}
          onOpen={(id) => go(`/c/${id}`)}
        />
      </aside>

      <main className="main">
        <header className="topbar">
          <button type="button" className="icon-button only-narrow" onClick={() => setDrawer("history")} aria-label={t.openMenu}>
            <Menu size={19} />
          </button>
          <p className="topbar-title">{turns.length ? (title ?? turns[0]!.question) : ""}</p>
          <LanguageSwitch onChange={onLanguage} />
          <button type="button" className="icon-button only-medium" onClick={() => setDrawer("activity")} aria-label={t.openPanel}>
            <PanelRight size={19} />
          </button>
        </header>

        <div
          className="scroller"
          ref={scroller}
          onScroll={(e) => {
            const el = e.currentTarget;
            const end = el.scrollHeight - el.scrollTop - el.clientHeight < 60;
            followEnd.current = end;
            setAtEnd(end);
          }}
        >
          {empty && (
            <div className="welcome">
              <Mark size={44} />
              <h1>{t.welcomeTitle}</h1>
              <p>{t.welcomeText}</p>
              <ul>
                {t.suggestions.map((question) => (
                  <li key={question}>
                    <button type="button" onClick={() => send(question)}>
                      {question}
                      <CornerDownRight size={17} aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {chat.loading && (
            <p className="center-note" role="status">
              {t.loadingChat}
            </p>
          )}
          {chat.notFound && (
            <div className="center-note" role="alert">
              <p>{t.sessionNotFound}</p>
              <button type="button" className="quiet-button" onClick={() => go("")}>
                {t.newChat}
              </button>
            </div>
          )}
          {turns.length > 0 && (
            <div className="conversation">
              {turns.map((turn) => (
                <TurnView
                  key={turn.key}
                  turn={turn}
                  selected={turns.length > 1 && turn.key === activeTurn?.key}
                  onSelect={select}
                  onRetry={send}
                />
              ))}
              {!busy && savedTurns > 0 && !askedMemory && (
                <button type="button" className="follow-up" onClick={() => send(t.memorySuggestion)}>
                  <CornerDownRight size={16} aria-hidden="true" />
                  {t.memorySuggestion}
                </button>
              )}
            </div>
          )}
        </div>

        <div className="dock">
          {!atEnd && turns.length > 0 && (
            <button
              type="button"
              className="scroll-end"
              aria-label={t.scrollDown}
              title={t.scrollDown}
              onClick={() => scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" })}
            >
              <ArrowDown size={17} />
            </button>
          )}
          <Composer sessionId={sessionId} busy={busy} onSend={send} onStop={chat.stop} onTyping={warmUp} />
        </div>
      </main>

      <aside className="panel" aria-label={t.activity}>
        <div className="panel-head">
          <h2>{t.activity}</h2>
          <button type="button" className="icon-button drawer-close" onClick={() => setDrawer(null)} aria-label={t.close}>
            <X size={18} />
          </button>
        </div>
        <div className="panel-body" key={activeTurn?.key}>
          <ActivityPanel turn={activeTurn} focusedSource={selection?.source ?? null} />
        </div>
        <SystemStatus backend={backend} status={status} savedTurns={savedTurns} />
      </aside>
      <button type="button" className="scrim" tabIndex={-1} aria-label={t.close} onClick={() => setDrawer(null)} />
    </div>
  );
}
