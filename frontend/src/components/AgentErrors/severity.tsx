/** Livelli degli errori, dal più banale al più grave, con i colori di stato della guida di stile. */
export const SEVERITIES = ["banale", "medio", "grave", "critico"] as const

const LABEL: Record<string, string> = {
  banale: "Banale",
  medio: "Medio",
  grave: "Grave",
  critico: "Critico",
}

const STYLE: Record<string, string> = {
  banale: "bg-muted text-muted-foreground",
  medio: "bg-warning-soft text-warning",
  grave: "bg-destructive-soft text-destructive",
  critico: "bg-destructive text-background",
}

export const severityLabel = (value: string) => LABEL[value] ?? value

export function SeverityBadge({ value }: { value: string }) {
  return (
    <span
      className={`inline-flex shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ${STYLE[value] ?? STYLE.medio}`}
      data-testid="livello-errore"
    >
      {severityLabel(value)}
    </span>
  )
}
