/** Símbolo propio: las llaves de un documento con su dato en el centro. */
export function Mark({ size = 28 }: { size?: number }) {
  return (
    <svg className="mark" width={size} height={size} viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <path
        d="M11 5c-3.6 0-4 2.2-4 5s.2 6-3 6c3.2 0 3 3.2 3 6s.4 5 4 5M21 5c3.6 0 4 2.2 4 5s-.2 6 3 6c-3.2 0-3 3.2-3 6s-.4 5-4 5"
        stroke="currentColor"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="16" cy="16" r="3" fill="currentColor" />
    </svg>
  );
}
