import { createContext, useContext } from "react";
import type { ErrorCode, Language } from "./types";

const es = {
  tagline: "Asistente inteligente con RAG y modelos locales",
  disclaimer: "Proyecto educativo independiente. No es un producto oficial de MongoDB, Inc.",
  newChat: "Nueva conversación",
  history: "Conversaciones",
  historyEmpty: "Tus conversaciones se guardarán aquí.",
  historyError: "No se pudo cargar el historial.",
  historyLocked: "Detén la respuesta para cambiar de conversación",
  today: "Hoy",
  yesterday: "Ayer",
  earlier: "Anteriores",
  openMenu: "Abrir conversaciones",
  openPanel: "Abrir actividad",
  close: "Cerrar",
  language: "Idioma",
  welcomeTitle: "Pregunta a la documentación de MongoDB",
  welcomeText:
    "Un modelo de lenguaje en tu equipo elige qué buscar, consulta la documentación oficial guardada en Atlas y responde citando cada fuente.",
  suggestions: [
    "¿Cuáles son las mejores prácticas para respaldar MongoDB?",
    "¿Cómo funciona MongoDB Atlas Vector Search?",
    "¿Cuándo conviene embeber documentos y cuándo usar referencias?",
    "¿Cómo puedo mejorar el rendimiento de las consultas en MongoDB?",
  ],
  memorySuggestion: "¿Qué te pregunté anteriormente?",
  placeholder: "Escribe tu pregunta sobre MongoDB",
  send: "Enviar",
  stop: "Detener respuesta",
  composerHint: "Intro para enviar, Mayús + Intro para otra línea",
  aiNotice: "El modelo puede equivocarse. Comprueba las fuentes.",
  charactersLeft: (n: number) => `${n} caracteres disponibles`,
  choosing: "Eligiendo qué consultar",
  coldStart: "Cargando el modelo en la memoria de la GPU",
  coldStartHint: "Solo ocurre la primera vez. Las siguientes respuestas empiezan en pocos segundos.",
  writing: "Redactando la respuesta",
  writingFrom: (n: number) => `Redactando a partir de ${n} ${n === 1 ? "pasaje" : "pasajes"}`,
  stopped: "Detuviste esta respuesta.",
  unfinished: "Esta respuesta no llegó a completarse.",
  copy: "Copiar",
  copyAnswer: "Copiar respuesta",
  copyCode: "Copiar código",
  copied: "Copiado",
  retry: "Reintentar",
  showSource: (n: number) => `Ver la fuente ${n}`,
  sourcesCount: (n: number) => `${n} ${n === 1 ? "fuente" : "fuentes"}`,
  noTools: "Sin consultar documentación",
  scrollDown: "Ir al final",
  loadingChat: "Recuperando la conversación desde Atlas",
  sessionNotFound: "Esta conversación no existe o no se pudo recuperar.",
  activity: "Actividad del agente",
  activityEmpty: "Aquí verás qué herramienta usa el agente, qué busca y qué documentos encuentra.",
  activityChat: "El agente respondió con la memoria de la conversación, sin consultar la documentación.",
  tools: {
    search_docs: "Búsqueda semántica",
    get_page: "Lectura de una página",
    list_topics: "Lista de temas",
  } as Record<string, string>,
  running: "En curso",
  success: "Completada",
  failed: "Con error",
  nothingFound: "Sin resultados relevantes",
  sources: "Documentos recuperados",
  cited: "Citada",
  similarity: "Similitud",
  fullPage: "Página completa",
  openDocs: "Abrir en la documentación",
  totalTime: "Tiempo total",
  system: "Sistema",
  backend: "Servidor",
  localModel: "Modelo local",
  atlas: "MongoDB Atlas",
  vectorIndex: "Índice vectorial",
  memory: "Memoria",
  online: "Conectado",
  offline: "Sin conexión",
  checking: "Comprobando",
  crashed: "La interfaz encontró un error inesperado. Tus conversaciones siguen guardadas.",
  reload: "Recargar",
  unknown: "Sin datos",
  modelReady: (gpu: number) => (gpu === 100 ? "En la GPU" : `${gpu} % en la GPU`),
  modelIdle: "En reposo",
  modelMissing: "No instalado",
  indexReady: (n: string) => `${n} fragmentos`,
  indexMissing: "No disponible",
  memoryEmpty: "Sin mensajes todavía",
  memoryTurns: (n: number) => `${n} ${n === 1 ? "turno guardado" : "turnos guardados"}`,
  errors: {
    mongodb_unavailable: "No hay conexión con MongoDB Atlas. Revisa tu internet y que tu IP esté autorizada en Atlas.",
    index_unavailable: "El índice vectorial no está disponible. Ejecuta setup.ps1 para crearlo o espera a que termine.",
    ollama_unavailable: "Ollama no responde. Comprueba que esté en marcha y vuelve a intentarlo.",
    ollama_error: "El modelo local falló al responder. Puede faltar memoria: cierra otras aplicaciones y reintenta.",
    model_missing: "Falta un modelo local. Ejecuta setup.ps1 para descargarlo.",
    busy: "El modelo aún está terminando otra respuesta. Espera unos segundos y reintenta.",
    internal_error: "Algo falló en el servidor. Inténtalo de nuevo; el registro está en .runtime/api.log.",
    backend_offline: "Se perdió la conexión con el servidor local. Comprueba que siga abierto.",
  } satisfies Record<ErrorCode, string>,
};

const en: typeof es = {
  tagline: "Intelligent assistant with RAG and local models",
  disclaimer: "Independent educational project. Not an official MongoDB, Inc. product.",
  newChat: "New conversation",
  history: "Conversations",
  historyEmpty: "Your conversations will be saved here.",
  historyError: "The history could not be loaded.",
  historyLocked: "Stop the answer to switch conversations",
  today: "Today",
  yesterday: "Yesterday",
  earlier: "Earlier",
  openMenu: "Open conversations",
  openPanel: "Open activity",
  close: "Close",
  language: "Language",
  welcomeTitle: "Ask the MongoDB documentation",
  welcomeText:
    "A language model on your machine decides what to look up, searches the official documentation stored in Atlas and answers citing every source.",
  suggestions: [
    "What are the best practices for MongoDB backups?",
    "How does MongoDB Atlas Vector Search work?",
    "When should I embed documents and when should I use references?",
    "How can I improve MongoDB query performance?",
  ],
  memorySuggestion: "What did I ask you previously?",
  placeholder: "Type your question about MongoDB",
  send: "Send",
  stop: "Stop answer",
  composerHint: "Enter to send, Shift + Enter for a new line",
  aiNotice: "The model can make mistakes. Check the sources.",
  charactersLeft: (n) => `${n} characters left`,
  choosing: "Choosing what to look up",
  coldStart: "Loading the model into GPU memory",
  coldStartHint: "This only happens the first time. The next answers start within seconds.",
  writing: "Writing the answer",
  writingFrom: (n) => `Writing from ${n} ${n === 1 ? "passage" : "passages"}`,
  stopped: "You stopped this answer.",
  unfinished: "This answer was never completed.",
  copy: "Copy",
  copyAnswer: "Copy answer",
  copyCode: "Copy code",
  copied: "Copied",
  retry: "Try again",
  showSource: (n) => `Show source ${n}`,
  sourcesCount: (n) => `${n} ${n === 1 ? "source" : "sources"}`,
  noTools: "No documentation used",
  scrollDown: "Go to the end",
  loadingChat: "Loading the conversation from Atlas",
  sessionNotFound: "This conversation does not exist or could not be loaded.",
  activity: "Agent activity",
  activityEmpty: "Here you will see which tool the agent uses, what it searches for and which documents it finds.",
  activityChat: "The agent answered from the conversation memory, without searching the documentation.",
  tools: {
    search_docs: "Semantic search",
    get_page: "Page reading",
    list_topics: "Topic list",
  },
  running: "Running",
  success: "Completed",
  failed: "Failed",
  nothingFound: "No relevant results",
  sources: "Retrieved documents",
  cited: "Cited",
  similarity: "Similarity",
  fullPage: "Full page",
  openDocs: "Open in the documentation",
  totalTime: "Total time",
  system: "System",
  backend: "Server",
  localModel: "Local model",
  atlas: "MongoDB Atlas",
  vectorIndex: "Vector index",
  memory: "Memory",
  online: "Connected",
  offline: "Offline",
  checking: "Checking",
  crashed: "The interface hit an unexpected error. Your conversations are still saved.",
  reload: "Reload",
  unknown: "Unknown",
  modelReady: (gpu) => (gpu === 100 ? "On the GPU" : `${gpu}% on the GPU`),
  modelIdle: "Idle",
  modelMissing: "Not installed",
  indexReady: (n) => `${n} chunks`,
  indexMissing: "Unavailable",
  memoryEmpty: "No messages yet",
  memoryTurns: (n) => `${n} saved ${n === 1 ? "turn" : "turns"}`,
  errors: {
    mongodb_unavailable: "MongoDB Atlas is unreachable. Check your internet connection and that your IP is allowed in Atlas.",
    index_unavailable: "The vector index is unavailable. Run setup.ps1 to create it, or wait until it finishes building.",
    ollama_unavailable: "Ollama is not responding. Make sure it is running and try again.",
    ollama_error: "The local model failed to answer. Memory may be low: close other apps and try again.",
    model_missing: "A local model is missing. Run setup.ps1 to download it.",
    busy: "The model is still finishing another answer. Wait a few seconds and try again.",
    internal_error: "Something failed on the server. Try again; the log is in .runtime/api.log.",
    backend_offline: "The connection to the local server was lost. Make sure it is still open.",
  },
};

export type Dictionary = typeof es;
export const dictionaries: Record<Language, Dictionary> = { es, en };

const STORAGE_KEY = "mongodb-ai-agent.language";

export function readLanguage(): Language {
  try {
    return localStorage.getItem(STORAGE_KEY) === "en" ? "en" : "es";
  } catch {
    return "es";
  }
}

export function saveLanguage(language: Language): void {
  try {
    localStorage.setItem(STORAGE_KEY, language);
  } catch {
    // Sin almacenamiento disponible, el idioma dura lo que la pestaña.
  }
}

export const LanguageContext = createContext<Language>("es");

export function useText() {
  const language = useContext(LanguageContext);
  return {
    language,
    t: dictionaries[language],
    seconds: (ms: number) =>
      `${new Intl.NumberFormat(language, { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(ms / 1000)} s`,
    score: (value: number) =>
      new Intl.NumberFormat(language, { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(value),
    // En español, los números de cuatro cifras no llevan separador.
    count: (value: number) => new Intl.NumberFormat(language).format(value),
  };
}
