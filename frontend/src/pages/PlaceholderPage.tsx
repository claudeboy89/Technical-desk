interface PlaceholderPageProps {
  title: string;
  phase: string;
}

export function PlaceholderPage({ title, phase }: PlaceholderPageProps) {
  return (
    <div className="rounded-lg border border-surface-border bg-surface-raised p-6">
      <h1 className="text-xl font-semibold text-gray-100">{title}</h1>
      <p className="mt-2 text-sm text-gray-400">
        Esta sección se construirá en {phase}. La estructura de navegación y
        el layout ya están listos para integrarla.
      </p>
    </div>
  );
}
