// «Servizi per te» (T17, spec connettori e carriera §2.8): servizi pubblici e avvisi normativi dal catalogo del
// backend, scelti con regione ed età del profilo (entrambe facoltative). Informazioni, non consulenza.
import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"

import { ObligationsService, type PublicServicesOut } from "@/client"
import QueryState from "@/components/Common/QueryState"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { K } from "@/lib/queryKeys"

const day = (iso: string) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString("it-IT")

export function PublicServicesView({ data }: { data: PublicServicesOut }) {
  return (
    <div className="flex flex-col gap-4">
      {!data.region && !data.age_known && (
        <p className="text-sm text-muted-foreground">
          Indica età e comune nel{" "}
          <Link to="/profilo" className="underline">
            Profilo
          </Link>{" "}
          (facoltativo) per vedere solo i servizi adatti a te.
        </p>
      )}
      <ul className="flex flex-col gap-3">
        {data.services.map((s) => (
          <li key={s.key}>
            <a
              href={s.link}
              target="_blank"
              rel="noreferrer"
              className="font-medium underline touch:py-2.5"
            >
              {s.title}
            </a>
            <p className="text-sm">{s.text}</p>
            <p className="text-xs text-muted-foreground">
              <a
                href={s.source}
                target="_blank"
                rel="noreferrer"
                className="underline"
              >
                fonte
              </a>
              , verificato il {day(s.verified_on)}
              {s.uncertain && (
                <span className="text-warning">
                  {" "}
                  · da confermare con il CPI
                </span>
              )}
            </p>
          </li>
        ))}
      </ul>
      {data.notices.length > 0 && (
        <>
          <h3 className="font-medium">Avvisi utili</h3>
          <ul className="flex flex-col gap-3">
            {data.notices.map((n) => (
              <li key={n.key} className="rounded-md border p-3">
                <b className="font-medium">{n.title}</b>
                <p className="text-sm">{n.text}</p>
                <p className="text-xs text-muted-foreground">
                  {n.law}
                  {n.law_date && ` del ${day(n.law_date)}`} ·{" "}
                  <a
                    href={n.source}
                    target="_blank"
                    rel="noreferrer"
                    className="underline"
                  >
                    fonte
                  </a>
                  , verificato il {day(n.verified_on)}
                  {n.app_link && (
                    <>
                      {" · "}
                      <Link to={n.app_link} className="underline">
                        apri nell'app
                      </Link>
                    </>
                  )}
                </p>
              </li>
            ))}
          </ul>
        </>
      )}
      <p className="text-xs text-muted-foreground">{data.disclaimer}</p>
    </div>
  )
}

export default function PublicServicesCard({
  profileId,
}: {
  profileId: string
}) {
  const q = useQuery({
    queryKey: [K.publicServices, profileId],
    queryFn: () =>
      ObligationsService.getPublicServices({
        path: { profile_id: profileId },
      }).then((r) => r.data),
  })
  return (
    <Card>
      <CardHeader>
        <CardTitle>Servizi per te</CardTitle>
      </CardHeader>
      <CardContent>
        <QueryState
          what="i servizi pubblici"
          loading={q.isLoading}
          error={q.error}
          onRetry={() => q.refetch()}
        >
          {q.data && <PublicServicesView data={q.data} />}
        </QueryState>
      </CardContent>
    </Card>
  )
}
