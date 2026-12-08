// Aziende preferite (spec dell'invio §6.6): per loro si prepara tutto, ma l'invio aspetta la conferma. Elenco
// accanto alle escluse (Preferenze) e tasto nella scheda dell'azienda.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { CompaniesService, type CompanyPreferred } from "@/client"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { profileKey } from "@/lib/queryKeys"
import { handleError } from "@/utils"

function usePreferred(profileId: string) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const key = profileKey(profileId, "preferred-companies")
  const list = useQuery({
    queryKey: key,
    queryFn: () =>
      CompaniesService.listPreferred({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const options = {
    onError: handleError.bind(showErrorToast),
    onSettled: () => queryClient.invalidateQueries({ queryKey: key }),
  }
  const add = useMutation({
    mutationFn: (body: { name?: string; company_id?: string | null }) =>
      CompaniesService.addPreferred({ path: { profile_id: profileId }, body }),
    ...options,
  })
  const remove = useMutation({
    mutationFn: (row: CompanyPreferred) =>
      CompaniesService.removePreferred({
        path: { preferred_id: row.id ?? "" },
      }),
    ...options,
  })
  return { rows: list.data ?? [], ready: list.isSuccess, add, remove }
}

export function PreferredToggle({
  profileId,
  companyId,
  name,
}: {
  profileId: string
  companyId: string | null
  name: string
}) {
  const { rows, ready, add, remove } = usePreferred(profileId)
  const found = rows.find(
    (r) =>
      (companyId && r.company_id === companyId) ||
      r.name?.toLowerCase() === name.toLowerCase(),
  )
  return (
    <Button
      size="sm"
      variant="outline"
      disabled={!ready || add.isPending || remove.isPending}
      onClick={() =>
        found
          ? remove.mutate(found)
          : add.mutate(companyId ? { company_id: companyId } : { name })
      }
    >
      {found ? "Togli dai preferiti" : "Aggiungi ai preferiti"}
    </Button>
  )
}

export default function PreferredCompanies({
  profileId,
}: {
  profileId: string
}) {
  const { rows, add, remove } = usePreferred(profileId)
  const [name, setName] = useState("")
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor="preferite">Aziende preferite</Label>
      <p className="text-xs text-muted-foreground">
        SearchJob prepara tutto, ma l'invio aspetta sempre la tua conferma,
        anche in «Da solo».
      </p>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          if (name.trim())
            add.mutate({ name: name.trim() }, { onSuccess: () => setName("") })
        }}
      >
        <Input
          id="preferite"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Nome dell'azienda"
        />
        <Button type="submit" variant="outline" disabled={add.isPending}>
          Aggiungi
        </Button>
      </form>
      {rows.length > 0 && (
        <ul className="mt-1 flex flex-wrap gap-2">
          {rows.map((r) => (
            <li
              key={r.id}
              className="flex items-center gap-1 rounded-md border px-2 py-1 text-sm break-all"
            >
              {r.name}
              <button
                type="button"
                aria-label={`Togli dai preferiti: ${r.name}`}
                className="text-muted-foreground hover:text-foreground"
                disabled={remove.isPending}
                onClick={() => remove.mutate(r)}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
