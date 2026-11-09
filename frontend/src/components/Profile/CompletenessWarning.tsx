import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"

import { ProfileDataService } from "@/client"
import { Alert, AlertDescription } from "@/components/ui/alert"

const PAGES = {
  "/preferenze": "Completa le preferenze",
  "/profilo": "Completa il profilo",
} as const
type Page = keyof typeof PAGES

/** Avviso non bloccante: dice cosa manca a profilo e preferenze prima di una ricerca o di un CV. */
export default function CompletenessWarning({
  profileId,
  purpose,
}: {
  profileId: string
  purpose: "search" | "cv"
}) {
  const { data } = useQuery({
    queryKey: ["completeness", profileId, purpose],
    queryFn: () =>
      ProfileDataService.dataGetCompleteness({
        path: { profile_id: profileId },
        query: { purpose },
      }).then((r) => r.data),
  })
  if (!data?.message) return null
  const links = [...new Set((data.missing ?? []).map((m) => m.link))].filter(
    (link): link is Page => link in PAGES,
  )
  return (
    <Alert data-testid={`avviso-completezza-${purpose}`}>
      <AlertDescription className="flex flex-col gap-1">
        <span>{data.message}</span>
        <span className="flex flex-wrap gap-3">
          {links.map((link) => (
            <Link key={link} to={link} className="underline">
              {PAGES[link]}
            </Link>
          ))}
        </span>
      </AlertDescription>
    </Alert>
  )
}
