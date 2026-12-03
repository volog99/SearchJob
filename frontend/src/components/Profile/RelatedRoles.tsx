// Ruoli vicini (T14, spec connettori e carriera §2.5): mestieri ESCO con competenze in comune, calcolati sul PC.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { CareerService, ProfileDataService, type RelatedRole } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useCustomToast from "@/hooks/useCustomToast"
import { profileKey } from "@/lib/queryKeys"
import { handleError } from "@/utils"

type Prefs = { roles_wanted?: string[] } & Record<string, unknown>

const same = (a: string, b: string) =>
  a.trim().toLocaleLowerCase("it") === b.trim().toLocaleLowerCase("it")

/** Il ruolo è già tra le mansioni cercate? */
export const isWanted = (prefs: Prefs | undefined, label: string) =>
  (prefs?.roles_wanted ?? []).some((r) => same(r, label))

/** Preferenze con il ruolo aggiunto in fondo alle mansioni (senza doppioni); il resto resta com'è. */
export function addRole(prefs: Prefs | undefined, label: string): Prefs {
  const roles = prefs?.roles_wanted ?? []
  if (isWanted(prefs, label)) return { ...prefs, roles_wanted: roles }
  return { ...prefs, roles_wanted: [...roles, label] }
}

function Role({
  item,
  wanted,
  busy,
  onAdd,
}: {
  item: RelatedRole
  wanted: boolean
  busy: boolean
  onAdd: () => void
}) {
  return (
    <li className="rounded-md border p-3" data-testid="ruolo-vicino">
      <div className="flex flex-wrap items-center gap-2">
        <b className="flex-1">
          {item.label} · affinità {item.affinity}%
        </b>
        <Button
          size="sm"
          variant="outline"
          disabled={wanted || busy}
          onClick={onAdd}
        >
          {wanted ? "Già nella ricerca" : "Aggiungi alla ricerca"}
        </Button>
      </div>
      {!!item.shared?.length && (
        <p className="mt-1">In comune: {item.shared.join(", ")}</p>
      )}
      {!!item.missing?.length && (
        <p className="mt-1 text-muted-foreground">
          Da imparare: {item.missing.join(", ")}
        </p>
      )}
      {!!item.courses?.length && (
        <ul className="mt-1 ml-4 list-disc">
          {item.courses.map((c) => (
            <li key={c.url}>
              <a
                className="text-primary underline"
                href={c.url}
                target="_blank"
                rel="noreferrer"
              >
                {c.name}
              </a>
            </li>
          ))}
        </ul>
      )}
    </li>
  )
}

export default function RelatedRoles({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [role, setRole] = useState<string | null>(null)
  const path = { profile_id: profileId }
  const data = useQuery({
    queryKey: profileKey(profileId, "related-roles", role),
    queryFn: () =>
      CareerService.getRelatedRoles({ path, query: { role } }).then(
        (r) => r.data,
      ),
    staleTime: 5 * 60_000,
  })
  const prefs = useQuery({
    queryKey: profileKey(profileId, "preferences"),
    queryFn: () =>
      ProfileDataService.dataGetPreferences({ path }).then(
        (r) => r.data as Prefs,
      ),
  })
  const add = useMutation({
    mutationFn: async (label: string) => {
      const { data: current } = await ProfileDataService.dataGetPreferences({
        path,
      })
      await ProfileDataService.dataPutPreferences({
        path,
        body: addRole(current as Prefs, label),
      })
    },
    onSuccess: (_, label) =>
      showSuccessToast(`«${label}» aggiunto alle mansioni cercate`),
    onError: handleError.bind(showErrorToast),
    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: profileKey(profileId, "preferences"),
      }),
  })
  const out = data.data
  if (!out) return null
  const candidates = out.candidates ?? []
  return (
    <Card data-testid="ruoli-vicini">
      <CardHeader>
        <CardTitle>Ruoli vicini</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3 text-sm">
        <p className="text-muted-foreground">
          Mestieri che chiedono molte competenze che hai già. Il calcolo avviene
          sul tuo PC. Questo servizio usa la{" "}
          <a
            className="text-primary underline"
            href="https://ec.europa.eu/esco"
            target="_blank"
            rel="noreferrer"
          >
            classificazione ESCO
          </a>{" "}
          della Commissione europea.
        </p>
        {candidates.length > 1 && (
          <label className="flex flex-wrap items-center gap-2">
            Parti da
            <select
              className="h-9 max-w-80 rounded-md border bg-background px-2"
              value={role ?? out.role ?? ""}
              onChange={(e) => setRole(e.target.value)}
            >
              {candidates.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>
        )}
        {out.message && <p data-testid="ruoli-vicini-stato">{out.message}</p>}
        {!!out.items?.length && (
          <ul className="flex flex-col gap-2">
            {out.items.map((item) => (
              <Role
                key={item.uri}
                item={item}
                wanted={isWanted(prefs.data, item.label)}
                busy={add.isPending}
                onAdd={() => add.mutate(item.label)}
              />
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
