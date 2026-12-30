export function Brand({ className }: { className: string }) {
  return (
    <h1 className={`font-score uppercase ${className}`}>
      Googly<span className="text-amber">Guru</span>
    </h1>
  )
}

export function Scripted() {
  return (
    <p className="rounded border border-amber px-2 py-0.5 text-sm text-amber">
      Scripted mode: no model is called.
    </p>
  )
}

export const ADVICE = 'Advice can be wrong. Back up anything important first.'
