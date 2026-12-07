// Media ufficiale Eurostat sotto «Rispetto al mercato»: una richiesta a parte, così non ferma il confronto con gli
// annunci né sparisce se quello fallisce. Se la cifra manca si dice perché; il gruppo si può scegliere a mano.
import { useQuery } from "@tanstack/react-query"
import { useState } from "react"

import { OffersService } from "@/client"
import EscoDownload from "@/components/Common/EscoDownload"
import { K } from "@/lib/queryKeys"
import { referenceCompare, referenceLine, referenceNote } from "./offerReply"

const small = "text-[13px] text-muted-foreground"

export default function ReferencePayRow({
  appId,
  offerRal,
}: {
  appId: string
  offerRal: number | null | undefined
}) {
  const [group, setGroup] = useState("")
  const query = useQuery({
    queryKey: [K.offers, "reference", appId, group],
    queryFn: () =>
      OffersService.offerReference({
        path: { application_id: appId },
        query: group ? { group } : {},
      }).then((r) => r.data),
    meta: { errorToast: false },
  })
  const data = query.data
  const ref = data?.reference
  const compare = ref ? referenceCompare(ref, offerRal) : null
  // il menu serve quando il mestiere non si riconosce e resta per cambiare la scelta
  const choose = data && (group !== "" || !data.source)
  return (
    <div className="grid gap-1 border-t border-row-divider pt-2">
      {query.isError ? (
        <p className={small}>
          Non riesco a leggere la media ufficiale.{" "}
          <button
            type="button"
            className="underline underline-offset-4"
            onClick={() => query.refetch()}
          >
            Riprova
          </button>
        </p>
      ) : !data ? (
        <p className={small}>Cerco la media ufficiale…</p>
      ) : ref ? (
        <>
          <p className="text-sm text-foreground-secondary">
            {referenceLine(ref)}
          </p>
          {compare && (
            <p className="text-sm text-foreground-secondary">{compare}</p>
          )}
          <p className={small}>
            {referenceNote(data.source)}{" "}
            <a
              href={ref.source_url}
              target="_blank"
              rel="noreferrer"
              className="underline underline-offset-4"
            >
              Fonte: tabella Eurostat (si apre in una nuova scheda)
            </a>
          </p>
        </>
      ) : (
        <>
          <p className={small}>{data.message}</p>
          {/* il mestiere si riconosce dal titolo con i dati ESCO: se mancano, si scaricano da qui */}
          {!data.source && <EscoDownload onReady={() => query.refetch()} />}
        </>
      )}
      {choose && (
        <label className="flex flex-wrap items-center gap-2 text-[13px]">
          Gruppo professionale
          <select
            value={group}
            onChange={(e) => setGroup(e.target.value)}
            className="border-input bg-background h-8 rounded-md border px-2 text-sm"
          >
            <option value="">Scegli…</option>
            {data.groups?.map((g) => (
              <option key={g.code} value={g.code}>
                {g.label}
              </option>
            ))}
          </select>
        </label>
      )}
    </div>
  )
}
