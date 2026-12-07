// Pagina di un'offerta (prototipo `P.offerta`, R8b): confronto con i dati noti, «rispetto al mercato», punti per
// chiedere di più e la risposta. L'email si apre nel programma di posta: SearchJob non la invia.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { Check } from "lucide-react"
import { useState } from "react"

import { type ApplicationOut, OffersService } from "@/client"
import PageHeader from "@/components/Common/PageHeader"
import { PageError, PageLoading } from "@/components/Common/PageState"
import { parseNumberInput } from "@/components/Settings/numberInput"
import { Button } from "@/components/ui/button"
import { formatDate } from "@/lib/dates"
import { K } from "@/lib/queryKeys"
import OfferEditor from "./OfferEditor"
import {
  askMore,
  mailtoLink,
  marketPosition,
  marketSentence,
  REPLIES,
  referenceSentence,
  type ReplyKind,
  replyText,
} from "./offerReply"
import { ROWS } from "./offerRows"

const box = "rounded-[10px] border bg-card"

export default function OfferPage({
  app,
  others,
  profileId,
}: {
  app: ApplicationOut
  others: ApplicationOut[] // le altre candidature in stato «offerta»
  profileId: string
}) {
  const [kind, setKind] = useState<ReplyKind | null>(null)
  const [until, setUntil] = useState("")
  const [edited, setEdited] = useState<string | null>(null)
  const [editing, setEditing] = useState(false)
  const [picked, setPicked] = useState<string | null>(null)
  const [ralText, setRalText] = useState<string | null>(null)
  const queryClient = useQueryClient()
  const other = picked ?? others[0]?.id ?? ""
  const ids = other ? [app.id, other] : [app.id]
  const cmp = useQuery({
    queryKey: [K.offers, profileId, ids.join(",")],
    queryFn: () =>
      OffersService.compareOffers({
        path: { profile_id: profileId },
        query: { ids },
      }).then((r) => r.data),
  })
  const market = useQuery({
    queryKey: [K.offers, "market", app.id],
    queryFn: () =>
      OffersService.offerMarket({ path: { application_id: app.id } }).then(
        (r) => r.data,
      ),
  })
  const cols = cmp.data?.columns ?? []
  const col = cols.find((c) => c.application_id === app.id)
  const best = (cmp.data?.best ?? {}) as Record<string, string>
  const filled = ROWS.filter((r) => cols.some((c) => r.value(c) !== "—"))
  const empty = ROWS.filter((r) => !filled.includes(r))
  const savedRal = col?.details?.ral as number | null | undefined
  const ral = ralText ?? (savedRal != null ? String(savedRal) : "")
  const parsedRal = parseNumberInput(ral)
  const saveRal = useMutation({
    mutationFn: () =>
      OffersService.updateOffer({
        path: { application_id: app.id },
        body: { ral: "value" in parsedRal ? parsedRal.value : null },
      }),
    onSuccess: () => setRalText(null),
    onSettled: () => queryClient.invalidateQueries({ queryKey: [K.offers] }),
  })
  const points = col ? askMore(col, market.data) : []
  const deadline = col?.details?.scadenza_risposta as string | null | undefined
  const text =
    edited ??
    (kind
      ? replyText(
          kind,
          app.company,
          app.title,
          points,
          until ? formatDate(until) : undefined,
        )
      : "")
  const to = app.recipient ?? ""
  const subject = `Re: offerta${app.company ? ` — ${app.company}` : ""}`
  const meter = market.data ? marketPosition(market.data) : null
  return (
    <div className="flex flex-col gap-4">
      <PageHeader
        className="mb-0"
        title={`Offerta di ${app.company ?? "azienda"}`}
        subtitle={[
          app.title,
          app.location,
          deadline ? `rispondi entro ${formatDate(deadline)}` : undefined,
        ]
          .filter(Boolean)
          .join(" · ")}
        actions={
          <>
            <Button variant="outline" asChild>
              <Link to="/annunci" search={{ annuncio: app.job_id }}>
                Copia dell'annuncio
              </Link>
            </Button>
            <Button variant="outline" asChild>
              <Link to="/candidature" search={{ app: app.id }}>
                Candidatura
              </Link>
            </Button>
          </>
        }
      />
      <section aria-labelledby="confronto" className={box}>
        <div className="flex flex-wrap items-center gap-2 border-b p-4">
          <h2 id="confronto" className="font-semibold">
            Confronto
          </h2>
          <span className="flex-1 text-[13px] text-muted-foreground">
            In evidenza il valore migliore di ogni voce
          </span>
          <Button
            size="sm"
            variant="outline"
            aria-expanded={editing}
            onClick={() => setEditing(!editing)}
          >
            {editing ? "Chiudi i dati" : "Modifica i dati dell'offerta"}
          </Button>
          <label className="sr-only" htmlFor="confronta-con">
            Confronta con
          </label>
          <select
            id="confronta-con"
            value={other}
            disabled={others.length === 0}
            onChange={(e) => setPicked(e.target.value)}
            className="border-input bg-background h-8 rounded-md border px-2 text-sm"
          >
            <option value="">
              {others.length === 0 ? "Nessun'altra offerta" : "Solo questa"}
            </option>
            {others.map((o) => (
              <option key={o.id} value={o.id}>
                {o.company ?? "Azienda"}
                {o.title ? ` · ${o.title}` : ""}
              </option>
            ))}
          </select>
        </div>
        {editing && col && (
          <div className="border-b p-4">
            <OfferEditor
              appId={app.id}
              details={col.details}
              onClose={() => setEditing(false)}
            />
          </div>
        )}
        {cmp.isError ? (
          <div className="p-4">
            <PageError
              what="l'offerta"
              error={cmp.error}
              onRetry={() => cmp.refetch()}
            />
          </div>
        ) : cmp.isPending ? (
          <div className="p-4">
            <PageLoading />
          </div>
        ) : cols.length > 0 ? (
          <>
            <table className="w-full table-fixed text-sm">
              <thead>
                <tr className="border-b border-row-divider text-left text-[13px] text-muted-foreground">
                  <th scope="col" className="w-44 px-4 py-2 font-normal">
                    Voce
                  </th>
                  {cols.map((c) => (
                    <th
                      key={c.application_id}
                      scope="col"
                      className="px-4 py-2 font-semibold text-foreground"
                    >
                      {c.company ?? "Azienda"}
                      {c.application_id === app.id && (
                        <span className="font-normal text-muted-foreground">
                          {" "}
                          (questa)
                        </span>
                      )}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-row-divider">
                {filled.map((r) => (
                  <tr key={r.key}>
                    <th
                      scope="row"
                      className="px-4 py-2 text-left font-normal text-muted-foreground"
                    >
                      {r.label}
                    </th>
                    {cols.map((c) => {
                      const v = r.value(c)
                      const top =
                        cols.length > 1 &&
                        v !== "—" &&
                        best[r.key] === c.application_id
                      return (
                        <td
                          key={c.application_id}
                          data-best={top || undefined}
                          className={
                            top
                              ? "bg-success-soft px-4 py-2 font-mono font-semibold text-success"
                              : v === "—"
                                ? "px-4 py-2 text-muted-foreground"
                                : "px-4 py-2 font-mono"
                          }
                        >
                          {v === "—" ? "non indicato" : v}
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
            {empty.length > 0 && (
              <p className="flex flex-wrap items-center gap-x-2 gap-y-1 border-t border-row-divider px-4 py-3 text-[13px] text-muted-foreground">
                <span>
                  Non indicati nell'annuncio:{" "}
                  {empty.map((r) => r.label.toLowerCase()).join(", ")}.
                </span>
                <button
                  type="button"
                  className="underline underline-offset-4"
                  onClick={() => setEditing(true)}
                >
                  Aggiungi i dati dell'offerta
                </button>
              </p>
            )}
          </>
        ) : null}
        <p className="p-4 pt-3 text-[13px] text-muted-foreground">
          Il netto è una stima dalla RAL, per confrontare: per il valore esatto
          vale la busta paga. I minimi del contratto si leggono solo da tabelle
          ufficiali: SearchJob non li inventa.
        </p>
      </section>
      <section aria-labelledby="mercato" className={box}>
        <div className="flex flex-wrap items-center gap-2 border-b p-4">
          <h2 id="mercato" className="font-semibold">
            Rispetto al mercato
          </h2>
          {market.data && (
            <span className="text-[13px] text-muted-foreground">
              {market.data.count} annunci con lo stipendio scritto, entro{" "}
              {market.data.radius_km} km, ultimi {market.data.days} giorni
            </span>
          )}
        </div>
        <div className="grid gap-2 p-4">
          <form
            className="flex flex-wrap items-end gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              if ("value" in parsedRal) saveRal.mutate()
            }}
          >
            <div className="grid gap-1">
              <label htmlFor="ral-offerta" className="text-sm font-medium">
                RAL dell'offerta (€ lordi l'anno)
              </label>
              <input
                id="ral-offerta"
                inputMode="decimal"
                value={ral}
                onChange={(e) => setRalText(e.target.value)}
                aria-invalid={"error" in parsedRal}
                className="border-input bg-background h-8 w-44 rounded-md border px-2 font-mono text-sm"
              />
            </div>
            <Button
              type="submit"
              size="sm"
              variant="outline"
              disabled={
                saveRal.isPending ||
                "error" in parsedRal ||
                ralText === null ||
                ralText === (savedRal != null ? String(savedRal) : "")
              }
            >
              {saveRal.isPending ? "Salvo…" : "Salva la RAL"}
            </Button>
            {"error" in parsedRal && (
              <span className="text-[13px] text-destructive">
                {parsedRal.error}
              </span>
            )}
            {saveRal.isError && (
              <span className="text-[13px] text-destructive">
                Non sono riuscito a salvare: riprova.
              </span>
            )}
          </form>
          {market.isError ? (
            <p className="text-sm text-muted-foreground">
              Non riesco a leggere gli annunci raccolti.{" "}
              <button
                type="button"
                className="underline underline-offset-4"
                onClick={() => market.refetch()}
              >
                Riprova
              </button>
            </p>
          ) : market.isPending ? (
            <p className="text-sm text-muted-foreground">Carico…</p>
          ) : (
            <>
              {meter != null && market.data.low != null && (
                <div className="flex items-center gap-4">
                  <span className="font-mono text-[13px] text-foreground-secondary">
                    {market.data.low} €
                  </span>
                  <div
                    className="relative h-2 flex-1 rounded-full bg-surface-2"
                    role="img"
                    aria-label={`${app.company ?? "L'offerta"} offre ${market.data.offer_net} € netti: tra ${market.data.low} e ${market.data.high} € degli annunci`}
                  >
                    <i
                      className="bg-primary absolute inset-y-0 left-0 rounded-full"
                      style={{ width: `${meter}%` }}
                    />
                  </div>
                  <span className="font-mono text-[13px] text-foreground-secondary">
                    {market.data.high} €
                  </span>
                </div>
              )}
              <p className="text-sm text-foreground-secondary">
                {marketSentence(market.data, app.company)}
              </p>
              {market.data.reference && (
                <p className="border-t border-row-divider pt-2 text-[13px] text-muted-foreground">
                  {referenceSentence(market.data.reference)}{" "}
                  <a
                    href={market.data.reference.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="underline underline-offset-4"
                  >
                    Fonte: tabella Eurostat
                  </a>
                </p>
              )}
            </>
          )}
        </div>
      </section>
      <div className="grid gap-4 lg:grid-cols-2 lg:items-start">
        <section aria-labelledby="chiedere" className={box}>
          <h2 id="chiedere" className="border-b p-4 font-semibold">
            Se vuoi chiedere di più
          </h2>
          {cmp.isPending ? (
            <p className="p-4 text-sm text-muted-foreground">Carico…</p>
          ) : points.length === 0 ? (
            <p className="p-4 text-sm text-muted-foreground">
              Dai dati che ho non vedo punti deboli. Se ne hai uno tuo, scrivilo
              nella risposta.
            </p>
          ) : (
            <ul className="grid gap-2 p-4">
              {points.map((p) => (
                <li key={p.text} className="flex gap-2">
                  <Check
                    className="mt-0.5 size-4 flex-none text-success"
                    aria-hidden="true"
                  />
                  <span>
                    {p.text}{" "}
                    <span className="text-muted-foreground">· {p.source}</span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section aria-labelledby="rispondi" className={box}>
          <div className="flex flex-wrap items-center gap-2 border-b p-4">
            <h2 id="rispondi" className="font-semibold">
              Rispondi
            </h2>
            {to && (
              <span className="text-[13px] text-muted-foreground">a {to}</span>
            )}
          </div>
          <div className="grid gap-3 p-4">
            <div
              role="radiogroup"
              aria-label="Risposta"
              className="flex flex-wrap gap-2"
            >
              {REPLIES.map(([value, label]) => (
                <Button
                  key={value}
                  type="button"
                  role="radio"
                  size="sm"
                  aria-checked={kind === value}
                  variant={kind === value ? "default" : "outline"}
                  onClick={() => {
                    setKind(value)
                    setEdited(null) // un'altra scelta riparte dal suo testo
                  }}
                >
                  {label}
                </Button>
              ))}
            </div>
            {kind === "tem" && (
              <div className="flex items-center gap-2">
                <label htmlFor="fino-a" className="text-sm">
                  Fino a
                </label>
                <input
                  id="fino-a"
                  type="date"
                  lang="it"
                  value={until}
                  onChange={(e) => {
                    setUntil(e.target.value)
                    setEdited(null)
                  }}
                  className="border-input bg-background h-8 rounded-md border px-2 text-sm"
                />
              </div>
            )}
            {kind ? (
              <>
                <label className="sr-only" htmlFor="testo-risposta">
                  Testo della risposta
                </label>
                <textarea
                  id="testo-risposta"
                  rows={8}
                  value={text}
                  onChange={(e) => setEdited(e.target.value)}
                  className="border-input bg-background w-full rounded-md border p-2 text-sm"
                />
                <div className="flex flex-wrap items-center justify-end gap-2">
                  {!to && (
                    <span className="mr-auto text-[13px] text-muted-foreground">
                      Nessun indirizzo noto: l'email si apre senza destinatario.
                    </span>
                  )}
                  <Button asChild>
                    <a href={mailtoLink(to, subject, text)}>
                      Apri l'email pronta
                    </a>
                  </Button>
                </div>
              </>
            ) : (
              <p className="text-sm text-muted-foreground">
                Scegli una risposta: preparo il testo, lo rileggi e lo invii tu
                dal tuo programma di posta.
              </p>
            )}
          </div>
        </section>
      </div>
    </div>
  )
}
