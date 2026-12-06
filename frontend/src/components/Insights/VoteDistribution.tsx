// «Voti degli annunci» (spec ridisegno §3.4, F7): quanti annunci hanno ogni voto, dal 10 all'1, ognuno col suo
// quadrante. I voti da avviso (sopra la soglia) hanno la barra più chiara e la scritta «da avviso».
import Box from "@/components/Box/Box"
import Quadrant from "@/components/Vote/Quadrant"
import { cn } from "@/lib/utils"
import { voteLabel } from "@/lib/vote"

export default function VoteDistribution({
  counts,
  thresholdVote,
}: {
  /** Dieci numeri: il primo è il voto 1. Vuoto o corto = nessun annuncio valutato. */
  counts: number[] | undefined
  thresholdVote: number
}) {
  const values = Array.from({ length: 10 }, (_, i) => counts?.[i] ?? 0)
  const total = values.reduce((a, b) => a + b, 0)
  const max = Math.max(1, ...values)
  return (
    <Box title="Voti degli annunci" tint="f-sage" className="min-w-0">
      <div className="p-4" data-testid="voti-annunci">
        {total === 0 ? (
          <p className="text-muted-foreground text-sm" data-testid="voti-vuoti">
            Ancora nessun annuncio valutato: dopo la prima ricerca vedi qui
            quanti ne hai per ogni voto.
          </p>
        ) : (
          <>
            <p className="text-foreground-secondary mb-3 text-sm">
              {total} {total === 1 ? "annuncio valutato" : "annunci valutati"} ·
              avviso dal voto {thresholdVote}
            </p>
            <ul className="flex flex-col gap-1">
              {values
                .map((n, i) => ({ n, vote: i + 1 }))
                .reverse()
                .map(({ n, vote }) => {
                  const alert = vote >= thresholdVote
                  return (
                    <li
                      key={vote}
                      data-vote={vote}
                      className="flex items-center gap-3"
                    >
                      <Quadrant vote={vote} size={22} decorative />
                      <span
                        className="w-28 shrink-0 text-sm"
                        title={voteLabel(vote)}
                      >
                        <span className="font-mono font-semibold">{vote}</span>{" "}
                        <span className="text-muted-foreground">
                          {voteLabel(vote)}
                        </span>
                      </span>
                      <span className="bg-[var(--s3)] h-2 min-w-0 flex-1 rounded-full">
                        <span
                          className={cn(
                            "block h-2 rounded-full",
                            alert ? "bg-[var(--tx)]" : "bg-[var(--txd)]",
                          )}
                          style={{ width: `${(n / max) * 100}%` }}
                        />
                      </span>
                      <span className="w-8 shrink-0 text-right font-mono text-sm tabular-nums">
                        {n}
                      </span>
                      <span className="text-muted-foreground w-16 shrink-0 text-xs">
                        {alert ? "da avviso" : ""}
                      </span>
                    </li>
                  )
                })}
            </ul>
          </>
        )}
      </div>
    </Box>
  )
}
