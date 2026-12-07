// Anteprima finale: gli annunci di prova letti con le istruzioni imparate, in ordine di data.
type Row = Record<string, unknown>

const text = (v: unknown): string => (typeof v === "string" ? v.trim() : "")
const time = (v: unknown): number => {
  const t = Date.parse(text(v))
  return Number.isNaN(t) ? 0 : t
}

/** Dal più recente; a parità l'ordine di lettura (l'ordinamento è stabile). */
export const sortedPreview = (rows: Row[]): Row[] =>
  [...rows].sort((a, b) => time(b.date) - time(a.date))

export default function LearnPreview({
  rows,
  reason,
}: {
  rows: Row[]
  reason: string
}) {
  const sorted = sortedPreview(rows)
  const withCompany = sorted.some((r) => text(r.company) !== "") // la colonna c'è solo se la ricetta la legge
  return (
    <section
      aria-label="Anteprima degli annunci"
      className="flex flex-col gap-2"
      data-testid="anteprima-apprendimento"
    >
      <h3 className="text-sm font-semibold">Anteprima</h3>
      {reason && <p className="text-sm text-muted-foreground">{reason}</p>}
      {sorted.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          Nessun annuncio di prova: controlla il sito prima di usarlo.
        </p>
      ) : (
        <table className="w-full text-left text-[13px]">
          <thead className="text-muted-foreground">
            <tr>
              <th className="py-1 pr-3 font-medium">Titolo</th>
              {withCompany && (
                <th className="py-1 pr-3 font-medium">Azienda</th>
              )}
              <th className="py-1 pr-3 font-medium">Luogo</th>
              <th className="py-1 font-medium">Data</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((r, i) => (
              <tr
                key={`${text(r.url)}-${i}`}
                className="border-t border-row-divider"
              >
                <td className="py-1 pr-3">{text(r.title) || "—"}</td>
                {withCompany && (
                  <td className="py-1 pr-3">{text(r.company) || "—"}</td>
                )}
                <td className="py-1 pr-3">
                  {text(r.location) || (
                    <span className="text-warning">da verificare</span>
                  )}
                </td>
                <td className="py-1 font-mono text-xs">
                  {text(r.date) || "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
