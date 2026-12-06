// «Spesa AI di dicembre 0,38 € di 5 €» nella barra di stato (R9, F54): chi la paga e dove si imposta il tetto.
import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"

import { AiService, type SpendOut } from "@/client"
import { euro, spendHint, spendLabel } from "@/lib/agenda"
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
      <span aria-hidden="true">· la paghi tu al fornitore</span>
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

/** Quarta cella della fascia del Pannello (prototipo): spesa del mese, barra sul tetto e segno del ritmo del mese. */
export function SpendTile({ spend }: { spend?: SpendOut }) {
  if (!spend || (spend.spent_eur === 0 && !spend.cap_eur)) return null
  const used = Math.min(100, spend.percent_of_cap ?? 0)
  const pace =
    spend.under_pace === null
      ? null
      : spend.under_pace
        ? "sotto il ritmo del mese"
        : "sopra il ritmo del mese"
  return (
    <div
      data-testid="spesa-ai-riquadro"
      className="animate-list-in flex flex-col justify-between gap-1 px-4 py-2 sm:min-h-24 sm:px-5 sm:py-4"
    >
      <span className="text-muted-foreground flex justify-between text-sm font-medium">
        <span>Spesa AI di {spend.month_name}</span>
        <Link
          to="/settings/$section"
          params={{ section: "ai" }}
          className="text-xs hover:underline"
        >
          Budget
        </Link>
      </span>
      <span className="font-mono text-[22px] leading-7 font-semibold tabular-nums sm:text-[32px] sm:leading-9">
        {euro(spend.cap_eur ? (spend.capped_eur ?? 0) : spend.spent_eur)}
        {spend.cap_eur ? (
          <small className="text-muted-foreground text-sm font-normal">
            {" "}
            di {euro(spend.cap_eur)}
          </small>
        ) : null}
      </span>
      {(spend.uncapped_eur ?? 0) > 0 && spend.cap_eur ? (
        <span className="text-muted-foreground text-xs">
          e {euro(spend.uncapped_eur ?? 0)} senza tetto
        </span>
      ) : null}
      {spend.cap_eur ? (
        <>
          <div
            role="img"
            aria-label={`Usato il ${Math.round(used)} % del tetto; il ritmo del mese è il ${Math.round(spend.pace_percent)} %`}
            className="bg-muted relative h-1.5 rounded-full"
          >
            <i
              className="bg-muted-foreground absolute inset-y-0 left-0 rounded-full"
              style={{ width: `${used}%` }}
            />
            <u
              className="bg-foreground absolute -top-0.5 h-2.5 w-0.5 no-underline"
              style={{ left: `${spend.pace_percent}%` }}
            />
          </div>
          {pace && (
            <span className="text-muted-foreground text-xs">{pace}</span>
          )}
        </>
      ) : null}
    </div>
  )
}
