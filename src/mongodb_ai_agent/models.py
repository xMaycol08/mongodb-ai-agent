"""Descarga en Ollama los modelos configurados que falten.

Uso: python -m mongodb_ai_agent.models
"""

import ollama

from .config import get_settings


def main() -> None:
    settings = get_settings()
    client = ollama.Client(host=settings.ollama_base_url)
    installed = {m.model for m in client.list().models}
    for name in (settings.embedding_model, settings.llm_model):
        if name in installed:
            print(f"{name}: ya instalado")
            continue
        last = -1
        for progress in client.pull(name, stream=True):
            if progress.total and progress.completed:
                percent = progress.completed * 100 // progress.total
                if percent // 10 != last // 10:
                    print(f"{name}: {percent} %", flush=True)
                last = percent
        print(f"{name}: descargado")


if __name__ == "__main__":
    main()
