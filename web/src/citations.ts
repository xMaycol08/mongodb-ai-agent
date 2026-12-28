import type { Link, PhrasingContent, Root, RootContent, Text } from "mdast";

const CITATION = /\[(\d+(?:\s*,\s*\d+)*)\]/g;
export const CITATION_PREFIX = "#cita-";

/** Convierte [1] o [1, 2] en enlaces, solo si esas fuentes existen en el turno. */
export function splitCitations(text: string, available: ReadonlySet<number>): PhrasingContent[] {
  const parts: PhrasingContent[] = [];
  let position = 0;
  for (const match of text.matchAll(CITATION)) {
    const numbers = match[1]!.split(",").map(Number);
    if (!numbers.every((n) => available.has(n))) continue;
    if (match.index > position) parts.push({ type: "text", value: text.slice(position, match.index) });
    for (const n of numbers) {
      parts.push({ type: "link", url: `${CITATION_PREFIX}${n}`, children: [{ type: "text", value: String(n) }] });
    }
    position = match.index + match[0].length;
  }
  if (position < text.length) parts.push({ type: "text", value: text.slice(position) } satisfies Text);
  return parts;
}

type Parent = { children: (RootContent | PhrasingContent)[] };

function transform(node: Parent, available: ReadonlySet<number>): void {
  node.children = node.children.flatMap((child): Parent["children"] => {
    if (child.type === "text") return splitCitations(child.value, available);
    if ("children" in child && (child as Link).type !== "link") transform(child as Parent, available);
    return [child];
  });
}

/** Plugin de remark: el código queda intacto porque no contiene nodos de texto. */
export function remarkCitations(options: { available: ReadonlySet<number> }) {
  return (tree: Root) => transform(tree as Parent, options.available);
}

/** El modelo a veces cierra con una lista "[1] Página > Sección" que repite el panel de fuentes. */
export const withoutSourceList = (text: string) => text.replace(/(?:\n\s*(?:[-*]\s+)?\[\d+\][^\n>]+ > [^\n]*)+\s*$/, "");
