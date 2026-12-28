import { Check, Copy } from "lucide-react";
import { useEffect, useState } from "react";
import { useText } from "../i18n";

export function CopyButton({ getText, label, showText = false }: { getText: () => string; label: string; showText?: boolean }) {
  const { t } = useText();
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 1800);
    return () => clearTimeout(timer);
  }, [copied]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(getText());
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };

  return (
    <button type="button" className="quiet-button" data-active={copied} onClick={copy} aria-label={label} title={label}>
      {copied ? <Check size={15} /> : <Copy size={15} />}
      {(showText || copied) && <span aria-live="polite">{copied ? t.copied : t.copy}</span>}
    </button>
  );
}
