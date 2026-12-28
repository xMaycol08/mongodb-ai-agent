import { memo, useMemo, useRef, type ComponentProps, type ReactElement } from "react";
import Markdown, { type Components } from "react-markdown";
import rehypeHighlight from "rehype-highlight";
import remarkGfm from "remark-gfm";
import { CITATION_PREFIX, remarkCitations } from "../citations";
import { useText } from "../i18n";
import { CopyButton } from "./CopyButton";

function CodeBlock({ children }: ComponentProps<"pre">) {
  const { t } = useText();
  const ref = useRef<HTMLPreElement>(null);
  const className = (children as ReactElement<{ className?: string }> | undefined)?.props?.className ?? "";
  const language = /language-([\w+#-]+)/.exec(className)?.[1];
  return (
    <div className="code-block">
      <div className="code-bar">
        <span>{language ?? "code"}</span>
        <CopyButton getText={() => ref.current?.textContent?.trimEnd() ?? ""} label={t.copyCode} showText />
      </div>
      <pre ref={ref} tabIndex={0}>
        {children}
      </pre>
    </div>
  );
}

interface Props {
  text: string;
  sourceNumbers: number[];
  onCite: (number: number) => void;
}

export const Answer = memo(function Answer({ text, sourceNumbers, onCite }: Props) {
  const { t } = useText();
  const key = sourceNumbers.join();
  const plugins = useMemo<ComponentProps<typeof Markdown>["remarkPlugins"]>(
    () => [remarkGfm, [remarkCitations, { available: new Set(sourceNumbers) }]],
    [key],
  );
  const components = useMemo<Components>(
    () => ({
      pre: CodeBlock,
      // Las respuestas no cargan imágenes remotas: podrían revelar datos a otro servidor.
      img: ({ alt }) => <>{alt}</>,
      table: (props) => (
        <div className="table-scroll" tabIndex={0}>
          <table>{props.children}</table>
        </div>
      ),
      a: ({ href, children }) => {
        if (href?.startsWith(CITATION_PREFIX)) {
          const number = Number(href.slice(CITATION_PREFIX.length));
          return (
            <button type="button" className="citation" onClick={() => onCite(number)} aria-label={t.showSource(number)}>
              {number}
            </button>
          );
        }
        return (
          <a href={href} target="_blank" rel="noopener noreferrer">
            {children}
          </a>
        );
      },
    }),
    [onCite, t],
  );
  return (
    <div className="prose">
      <Markdown remarkPlugins={plugins} rehypePlugins={[rehypeHighlight]} components={components}>
        {text}
      </Markdown>
    </div>
  );
});
