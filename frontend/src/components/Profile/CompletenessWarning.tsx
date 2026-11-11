import { useQuery } from "@tanstack/react-query"
import { Link, useRouterState } from "@tanstack/react-router"

import { ProfileDataService } from "@/client"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { K } from "@/lib/queryKeys"
import { completenessLinks } from "./completenessLinks"

/** Avviso non bloccante: dice cosa manca a profilo e preferenze prima di una ricerca o di un CV. */
export default function CompletenessWarning({
  profileId,
  purpose,
}: {
  profileId: string
  purpose: "search" | "cv"
}) {
  const pathname = useRouterState({ select: (s) => s.location.pathname })
  const { data } = useQuery({
    queryKey: [K.completeness, profileId, purpose],
    queryFn: () =>
      ProfileDataService.dataGetCompleteness({
        path: { profile_id: profileId },
        query: { purpose },
      }).then((r) => r.data),
  })
  if (!data?.message) return null
  const links = completenessLinks(data.missing, pathname)
  return (
    <Alert data-testid={`avviso-completezza-${purpose}`}>
      <AlertDescription className="flex flex-col gap-1">
        <span>{data.message}</span>
        <span className="flex flex-wrap gap-3">
          {links.map((link) => (
            <Link
              key={link.to}
              to={link.to}
              search={link.search}
              className="underline touch:inline-block touch:py-2.5"
            >
              {link.label}
            </Link>
          ))}
        </span>
      </AlertDescription>
    </Alert>
  )
}
