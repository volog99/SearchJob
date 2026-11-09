import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { type ReactNode, useState } from "react"

import { VaultService } from "@/client"
import Wizard from "@/components/Onboarding/Wizard"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { PasswordInput } from "@/components/ui/password-input"

export function useVaultStatus() {
  return useQuery({
    queryKey: ["vault"],
    queryFn: () => VaultService.status().then((r) => r.data),
  })
}

function Unlock() {
  const [password, setPassword] = useState("")
  const queryClient = useQueryClient()
  const unlock = useMutation({
    mutationFn: () => VaultService.unlock({ body: { password } }),
    onSuccess: () => queryClient.invalidateQueries(),
    meta: { errorToast: false }, // «Password errata» sotto il campo
  })
  return (
    <Card className="mx-auto mt-10 max-w-md">
      <CardHeader>
        <CardTitle>Sblocca la cassaforte</CardTitle>
      </CardHeader>
      <CardContent>
        <form
          className="flex flex-col gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            unlock.mutate()
          }}
        >
          <p className="text-sm text-muted-foreground">
            Documenti, chiavi e password sono cifrati: inserisci la master
            password per usarli.
          </p>
          <Label htmlFor="master">Master password</Label>
          <PasswordInput
            id="master"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {unlock.isError && (
            <p className="text-sm text-destructive">Password errata</p>
          )}
          <Button
            type="submit"
            disabled={password.length < 8 || unlock.isPending}
          >
            Sblocca
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}

export default function VaultGate({ children }: { children: ReactNode }) {
  const { data, isLoading } = useVaultStatus()
  if (isLoading || !data) return null
  if (!data.initialized) return <Wizard />
  if (!data.unlocked) return <Unlock />
  return <>{children}</>
}
