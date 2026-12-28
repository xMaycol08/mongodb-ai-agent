# MongoDB AI Agent

**Asistente inteligente con RAG y modelos locales**

Responde preguntas sobre MongoDB a partir de su documentación oficial, cita sus fuentes y muestra en vivo qué hace el agente en cada paso.

**Los modelos se ejecutan en tu equipo; los datos se guardan en la nube.** Ollama genera las respuestas en local, mientras que la documentación indexada y tus conversaciones se almacenan en tu clúster gratuito de MongoDB Atlas. No usa claves de API ni servicios de pago.

Es un proyecto educativo independiente, pensado para ejecutarse en tu computadora. Cada persona usa sus propias credenciales de Atlas: el repositorio no incluye ninguna.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langgraph&logoColor=white)
![MongoDB Atlas](https://img.shields.io/badge/MongoDB_Atlas-47A248?logo=mongodb&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-000000?logo=ollama&logoColor=white)
![React](https://img.shields.io/badge/React-19-087EA4?logo=react&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)

![Respuesta con fuentes citadas y actividad del agente](docs/screenshots/03-rag-busqueda-vectorial.png)

| Código con respaldo en la documentación | Conversaciones que se conservan | En el móvil |
| :---: | :---: | :---: |
| ![Respuesta con código](docs/screenshots/05-codigo.png) | ![Historial de conversaciones](docs/screenshots/10-historial-conversaciones.png) | <img src="docs/screenshots/08-movil-conversacion.png" alt="Conversación en el móvil" width="180"> |

## Qué hace

- **Responde con fuentes.** Las citas de cada respuesta enlazan a los fragmentos de la documentación en que se basa.
- **Admite lo que no sabe.** Si la documentación no cubre la pregunta, lo dice; si un operador del código no aparece en las fuentes, lo advierte.
- **Actividad del agente en tiempo real.** Herramientas, consultas, fragmentos recuperados, similitud y tiempos.
- **Recuerda.** Las conversaciones se guardan en Atlas y se retoman después de reiniciar.
- **Habla español e inglés**, tanto en la interfaz como en las respuestas.
- **Falla con claridad.** Avisa qué ocurre y cómo resolverlo si faltan Ollama, un modelo, Atlas o el índice.

## Arquitectura

```mermaid
flowchart LR
    UI["Interfaz web<br/>React"] <-->|"SSE"| API["API local<br/>FastAPI"]
    API <--> Router
    subgraph Agente["Agente · LangGraph"]
        Router["Decidir"] --> Tools["Herramientas"]
        Tools --> Router
        Router --> Answer["Responder"]
        Tools --> Answer
    end
    Router & Answer <--> LLM["Ollama<br/>Qwen3 4B"]
    Tools <--> Emb["Ollama<br/>Qwen3 Embedding"]
    Tools <-->|"$vectorSearch"| Atlas[("MongoDB Atlas<br/>documentación y memoria")]
    API <--> Atlas
```

| Capa | Tecnología |
| --- | --- |
| Agente | Python 3.12, LangGraph, LangChain |
| Modelos locales | Ollama, `qwen3:4b-instruct-2507-q4_K_M`, `qwen3-embedding:0.6b` |
| Datos | MongoDB Atlas M0, Vector Search, memoria con checkpoints |
| Servidor | FastAPI, Server-Sent Events |
| Interfaz | React 19, TypeScript, Vite |

## Instalación

Necesitas:

- Windows 10 u 11 con unos 10 GB libres. Está probado con 16 GB de RAM y una GPU NVIDIA de 4 GB.
- [Node.js](https://nodejs.org) 22.18 o posterior.
- Un clúster gratuito de [MongoDB Atlas](https://www.mongodb.com/atlas), con tu IP autorizada y un usuario con el rol `readWrite` sobre la base `mongodb_ai_agent`.

```powershell
git clone https://github.com/xMaycol08/mongodb-ai-agent.git
cd mongodb-ai-agent
Copy-Item .env.example .env   # escribe en .env tu MONGODB_URI
powershell -ExecutionPolicy RemoteSigned -File .\setup.ps1
```

`setup.ps1` instala todo dentro del proyecto, sin permisos de administrador ni cambios en la configuración de Windows. La primera vez descarga unos 5 GB; si lo repites, omite lo que ya está hecho.

## Uso

```powershell
powershell -ExecutionPolicy RemoteSigned -File .\start.ps1
```

Comprueba los servicios, los inicia y abre <http://127.0.0.1:8010>. `Ctrl+C` detiene lo que haya iniciado. Solo se puede acceder desde tu equipo.

## Pruebas

```powershell
.venv\Scripts\python.exe -m pytest                  # unitarias, sin servicios externos
.venv\Scripts\python.exe -m pytest -m integration   # con Ollama en marcha y Atlas reales
npm --prefix web test                               # interfaz
```

## Limitaciones

- Conoce una selección de 82 páginas de la documentación, no toda.
- Las citas indican de dónde parte la respuesta, pero no garantizan que sea correcta: un modelo de 4B puede equivocarse. Comprueba las fuentes.
- Atiende una pregunta a la vez.
- Es para uso local y no tiene inicio de sesión: no lo expongas a Internet ni guardes datos sensibles en las conversaciones.
- Los scripts de instalación e inicio son para Windows.

## Autor

**Maycol Stiven Celi Gómez** · Estudiante de Ingeniería de Software · [github.com/xMaycol08](https://github.com/xMaycol08)

## Licencia

[Apache 2.0](LICENSE). La documentación consultada pertenece a MongoDB, Inc. ([CC BY-NC-SA 3.0 US](https://creativecommons.org/licenses/by-nc-sa/3.0/us/)); de ella solo aparecen breves extractos en las capturas. Sin afiliación con MongoDB.
