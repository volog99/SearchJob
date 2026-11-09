type Suggestion = { kind: string; text: string; where?: string }
export type Quality = { score: number; suggestions: Suggestion[] }

/** Punteggio di qualità del CV (0–100) e suggerimenti, calcolati senza AI. */
export default function CvQuality({ quality }: { quality?: Quality }) {
  if (!quality) return null
  return (
    <div className="flex flex-col gap-1 text-sm" data-testid="qualita-cv">
      <span>
        Qualità del CV:{" "}
        <strong className="tabular-nums">{quality.score}/100</strong>
      </span>
      {quality.suggestions.length > 0 && (
        <ul className="ml-4 list-disc text-muted-foreground">
          {quality.suggestions.slice(0, 8).map((s, i) => (
            <li key={i}>
              {s.where ? `${s.where}: ` : ""}
              {s.text}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
