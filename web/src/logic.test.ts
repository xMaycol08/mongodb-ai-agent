import { withoutRetried } from "./turns.ts";
import assert from "node:assert/strict";
import { test } from "node:test";
import { splitCitations, withoutSourceList } from "./citations.ts";
import { readEvents } from "./sse.ts";

function streamOf(...chunks: Uint8Array[]) {
  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(chunk);
      controller.close();
    },
  });
}

test("los eventos se leen aunque lleguen partidos, incluso a mitad de una tilde", async () => {
  const bytes = new TextEncoder().encode(
    'data: {"type":"token","text":"búsqueda"}\n\ndata: {"type":"done","elapsed_ms":5,"cited":[1]}\n\n',
  );
  const cut = bytes.indexOf(0xc3) + 1;
  const events = [];
  for await (const event of readEvents(streamOf(bytes.slice(0, cut), bytes.slice(cut, 60), bytes.slice(60)))) {
    events.push(event);
  }
  assert.deepEqual(events, [
    { type: "token", text: "búsqueda" },
    { type: "done", elapsed_ms: 5, cited: [1] },
  ]);
});

test("las citas válidas se convierten en enlaces", () => {
  const parts = splitCitations("Usa mongodump [1][2, 3].", new Set([1, 2, 3]));
  assert.deepEqual(
    parts.map((p) => (p.type === "link" ? p.url : p.type === "text" ? p.value : "")),
    ["Usa mongodump ", "#cita-1", "#cita-2", "#cita-3", "."],
  );
});

test("los números sin fuente quedan como texto", () => {
  const parts = splitCitations("items[0] y [9]", new Set([1]));
  assert.deepEqual(parts, [{ type: "text", value: "items[0] y [9]" }]);
});

test("un intento fallido desaparece si se reintentó, pero no si quedó pendiente", () => {
  const turn = (question: string, answer: string) => ({
    question, answer, elapsed_ms: null, stopped: !answer, cited: [], tools: [],
  });
  const kept = withoutRetried([turn("a", ""), turn("a", "sí"), turn("b", "")]);
  assert.deepEqual(kept.map((t) => t.question + t.answer), ["así", "b"]);
});

test("se oculta la lista final de fuentes, pero no las citas del texto", () => {
  assert.equal(withoutSourceList("Hola [1].\n\n[1] Índices > Crear\n[2] TTL > Notas"), "Hola [1].");
  for (const text of ["Código\n\n[2]", "Usa a > b [1].", "[3] indica que sí."]) assert.equal(withoutSourceList(text), text);
});
