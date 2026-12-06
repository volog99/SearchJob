// Voto in una riga o in un riquadro: quadrante e numero accanto (il quadrante da solo, a 20-28 px, non si legge).
// Il nome per il lettore di schermo è uno solo, «Voto 7 su 10, Buono»; senza valutazione resta il trattino.
import { cn } from "@/lib/utils"
import { voteLabel } from "@/lib/vote"
import Quadrant, { clampVote } from "./Quadrant"

export default function VoteBadge({
  vote,
  size = 20,
  className,
}: {
  vote: number | null | undefined
  size?: number
  className?: string
}) {
  if (vote == null)
    return (
      <span
        role="img"
        aria-label="Non ancora valutato"
        className={cn(
          "text-muted-foreground flex shrink-0 items-center justify-center font-mono",
          className,
        )}
        style={{ width: size + 18 }}
      >
        –
      </span>
    )
  const v = clampVote(vote)
  return (
    <span
      role="img"
      aria-label={`Voto ${v} su 10, ${voteLabel(v)}`}
      data-slot="vote-badge"
      data-vote={v}
      className={cn("flex shrink-0 items-center gap-1.5", className)}
    >
      <Quadrant vote={v} size={size} decorative />
      <span
        aria-hidden="true"
        className="min-w-4 font-mono text-sm font-semibold tabular-nums"
      >
        {v}
      </span>
    </span>
  )
}
