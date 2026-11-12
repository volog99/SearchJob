import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useState } from "react"

import { ProfileDataService } from "@/client"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import useCustomToast from "@/hooks/useCustomToast"
import { profileKey } from "@/lib/queryKeys"
import { handleError } from "@/utils"

export default function Contacts({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { data, isPending } = useQuery({
    queryKey: profileKey(profileId, "contacts"),
    queryFn: () =>
      ProfileDataService.dataGetContacts({
        path: { profile_id: profileId },
      }).then((r) => r.data),
  })
  const [email, setEmail] = useState("")
  const [phone, setPhone] = useState("")
  useEffect(() => {
    setEmail(data?.email ?? "")
    setPhone(data?.phone ?? "")
  }, [data])
  const save = useMutation({
    mutationFn: () =>
      ProfileDataService.dataPutContacts({
        path: { profile_id: profileId },
        body: { email: email || null, phone: phone || null },
      }),
    onSuccess: () => showSuccessToast("Contatti salvati"),
    onError: handleError.bind(showErrorToast),
    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: profileKey(profileId, "contacts"),
      }),
  })
  const missing = !data?.email || !data?.phone
  if (isPending)
    // in attesa: lo scheletro, non campi vuoti con l'avviso e «Salva» attivo (G6)
    return (
      <div
        className="flex flex-col gap-3 rounded-lg border p-4"
        aria-busy="true"
      >
        <span className="sr-only">Carico i contatti…</span>
        <Skeleton className="h-4 w-48" />
        <Skeleton className="h-9 w-full" />
        <Skeleton className="h-9 w-full" />
      </div>
    )
  return (
    <form
      className="flex flex-col gap-3 rounded-lg border p-4"
      onSubmit={(e) => {
        e.preventDefault()
        save.mutate()
      }}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-sm font-semibold">Contatti per le candidature</div>
        <span className="text-xs text-muted-foreground">
          Usati in CV, lettere e form
        </span>
      </div>
      {missing && (
        <p className="text-sm text-warning">
          Aggiungi email e telefono per le candidature (facoltativi: senza, il
          CV non li riporta).
        </p>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="flex flex-col gap-1">
          <Label htmlFor="cemail">Email</Label>
          <Input
            id="cemail"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="ctel">Telefono</Label>
          <Input
            id="ctel"
            type="tel"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
          />
        </div>
      </div>
      <Button
        type="submit"
        variant="outline"
        className="self-start"
        disabled={save.isPending}
      >
        Salva contatti
      </Button>
    </form>
  )
}
