// Finestra «Salva in SearchJob» (spec otto funzioni §2.2): la apre il pulsante dei preferiti, riceve i dati
// della pagina dell'annuncio con postMessage (solo dalla finestra che l'ha aperta) e usa l'import che esiste.
import { useMutation } from "@tanstack/react-query"
import { createFileRoute, redirect } from "@tanstack/react-router"
import { useEffect, useState } from "react"

import { JobsService } from "@/client"
import { AuthHeading, AuthLayout } from "@/components/Common/AuthLayout"
import { Button } from "@/components/ui/button"
import useActiveProfile from "@/hooks/useActiveProfile"
import { autoLogin, isLoggedIn } from "@/hooks/useAuth"
import {
  type ImportPayload,
  READY_MESSAGE,
  readPayload,
} from "@/lib/bookmarklet"
import { waitTask } from "@/lib/waitTask"

export const Route = createFileRoute("/importa")({
  component: Importa,
  beforeLoad: async () => {
    if (!isLoggedIn() && !(await autoLogin())) throw redirect({ to: "/login" })
  },
  head: () => ({ meta: [{ title: "Salva in SearchJob" }] }),
})

function Importa() {
  const { active, isLoading } = useActiveProfile()
  const [payload, setPayload] = useState<ImportPayload | null>(null)
  const [jobId, setJobId] = useState<string | null>(null)
  const opener = typeof window !== "undefined" ? window.opener : null

  useEffect(() => {
    if (!opener) return
    const listen = (e: MessageEvent) => {
      if (e.source !== opener) return // solo la pagina che ha aperto questa finestra
      const data = readPayload(e.data)
      if (data) setPayload(data)
    }
    window.addEventListener("message", listen)
    opener.postMessage(READY_MESSAGE, "*") // solo un segnale, nessun dato
    return () => window.removeEventListener("message", listen)
  }, [opener])

  const save = useMutation({
    mutationFn: async (p: ImportPayload) => {
      const res = await JobsService.addJob({
        path: { profile_id: active?.id ?? "" },
        body: {
          url: p.url || null,
          text: [p.title, p.text].filter(Boolean).join("\n\n") || null,
          jsonld: p.jsonld,
        },
      })
      await waitTask(res.data.id ?? "", {
        label: "L'analisi",
        onProgress: (t) => {
          const id = (t.result as { job_id?: string } | null)?.job_id
          if (id) setJobId(id)
        },
      })
    },
  })

  useEffect(() => {
    if (payload && active && save.isIdle) save.mutate(payload)
  }, [payload, active, save])

  let body: React.ReactNode
  if (!opener)
    body = (
      <p className="text-sm text-muted-foreground">
        Questa finestra si apre dal pulsante «Salva in SearchJob» nei preferiti,
        mentre guardi un annuncio. Lo trovi in Impostazioni → Generale.
      </p>
    )
  else if (!isLoading && !active)
    body = (
      <p className="text-sm">
        Crea prima un profilo in SearchJob: gli annunci si salvano nel profilo.
      </p>
    )
  else if (save.isError)
    body = (
      <div className="flex flex-col gap-3" role="alert">
        <p className="text-sm">
          Non sono riuscito a salvare l'annuncio: {save.error.message}
        </p>
        <Button onClick={() => payload && save.mutate(payload)}>Riprova</Button>
      </div>
    )
  else if (save.isSuccess)
    body = (
      <div className="flex flex-col gap-3" role="status">
        <p className="text-sm font-medium">Salvato in SearchJob</p>
        <div className="flex gap-2">
          <Button asChild>
            <a
              href={jobId ? `/annunci?annuncio=${jobId}` : "/annunci"}
              target="_blank"
              rel="noopener"
            >
              Apri
            </a>
          </Button>
          <Button variant="secondary" onClick={() => window.close()}>
            Chiudi
          </Button>
        </div>
      </div>
    )
  else
    body = (
      <p className="text-sm" role="status">
        {payload ? "Sto leggendo l'annuncio…" : "In attesa dell'annuncio…"}
      </p>
    )
  return (
    <AuthLayout>
      <AuthHeading title="Salva in SearchJob" />
      {body}
    </AuthLayout>
  )
}
