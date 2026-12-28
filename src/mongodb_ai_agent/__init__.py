"""MongoDB AI Agent: asistente con RAG y modelos locales."""

import os

# LangChain puede enviar las conversaciones a LangSmith si el equipo tiene activada esa variable.
os.environ["LANGSMITH_TRACING_V2"] = "false"
