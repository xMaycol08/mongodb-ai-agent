import { Component, type ReactNode } from "react";
import { dictionaries, readLanguage } from "../i18n";

/** Un fallo inesperado al dibujar no debe dejar la pantalla en blanco. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  override state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  override render() {
    if (!this.state.failed) return this.props.children;
    const t = dictionaries[readLanguage()];
    return (
      <div className="center-note" role="alert">
        <p>{t.crashed}</p>
        <button type="button" className="new-chat" onClick={() => location.reload()}>
          {t.reload}
        </button>
      </div>
    );
  }
}
