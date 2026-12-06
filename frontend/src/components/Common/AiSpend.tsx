// «Spesa AI di dicembre 0,38 € di 5 €» nella barra di stato (R9, F54): chi la paga e dove si imposta il tetto.
import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"

import { AiService, type SpendOut } from "@/client"
import { spendHint, spendLabel } from "@/lib/agenda"
import { K } from "@/lib/queryKeys"

export function AiSpendView({ spend }: { spend?: SpendOut }) {
  // senza spesa e senza tetto non c'è niente da dire: la barra resta com'è
  if (!spend || (spend.spent_eur === 0 && !spend.cap_eur)) return null
  return (
    <Link
      to="/settings/$section"
      params={{ section: "ai" }}
      title={spendHint(spend)}
      data-testid="spesa-ai"
      className="hover:text-foreground flex shrink-0 items-center gap-1 rounded outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <span className="font-mono tabular-nums">{spendLabel(spend)}</span>
      <span className="sr-only">. {spendHint(spend)}</span>
    </Link>
  )
}

export default function AiSpend() {
  const spend = useQuery({
    queryKey: [K.aiSpend],
    queryFn: () => AiService.readSpend().then((r) => r.data),
    refetchInterval: 120_000,
    meta: { errorToast: false },
  })
  return <AiSpendView spend={spend.data} />
}
