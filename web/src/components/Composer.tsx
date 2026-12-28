import { ArrowUp, Square } from "lucide-react";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useText } from "../i18n";

const LIMIT = 2000;

interface Props {
  sessionId: string;
  busy: boolean;
  onSend: (text: string) => void;
  onStop: () => void;
  onTyping: () => void;
}

export function Composer({ sessionId, busy, onSend, onStop, onTyping }: Props) {
  const { t } = useText();
  const [text, setText] = useState("");
  const field = useRef<HTMLTextAreaElement>(null);
  const left = LIMIT - text.length;

  useLayoutEffect(() => {
    const el = field.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  }, [text]);

  // En pantallas táctiles el foco abriría el teclado sin pedirlo.
  useEffect(() => {
    if (matchMedia("(pointer: fine)").matches) field.current?.focus();
  }, [sessionId, busy]);

  const submit = () => {
    const question = text.trim();
    if (!question || busy) return;
    onSend(question);
    setText("");
  };

  return (
    <form
      className="composer"
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}
    >
      <div className="composer-box">
        <textarea
          ref={field}
          rows={1}
          value={text}
          maxLength={LIMIT}
          placeholder={t.placeholder}
          aria-label={t.placeholder}
          onChange={(e) => {
            if (!text && e.target.value) onTyping();
            setText(e.target.value);
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              submit();
            }
          }}
        />
        {busy ? (
          <button type="button" className="send-button stop-button" onClick={onStop} aria-label={t.stop} title={t.stop}>
            <Square size={14} fill="currentColor" />
          </button>
        ) : (
          <button type="submit" className="send-button" disabled={!text.trim()} aria-label={t.send} title={t.send}>
            <ArrowUp size={19} strokeWidth={2.4} />
          </button>
        )}
      </div>
      <p className="composer-hint">
        <span>{t.aiNotice}</span>
        <span className="composer-keys">{left <= 200 ? t.charactersLeft(left) : t.composerHint}</span>
      </p>
    </form>
  );
}
