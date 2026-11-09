import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { DevmodeService } from "@/client"
import useCustomToast from "@/hooks/useCustomToast"

/** ⚙ Assistente: modalità sviluppatore (solo amministratore, spenta di default). */
export default function AssistantSection() {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const state = useQuery({
    queryKey: ["dev-mode"],
    queryFn: () => DevmodeService.readDevMode().then((r) => r.data),
  })
  const toggle = useMutation({
    mutationFn: (enabled: boolean) =>
      DevmodeService.setDevMode({ body: { enabled } }),
    onError: (e) =>
      showErrorToast(
        (e as { body?: { detail?: string } })?.body?.detail ??
          "Operazione non riuscita",
      ),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["dev-mode"] }),
  })
  if (!state.data)
    return <p className="text-sm text-muted-foreground">Caricamento…</p>
  return (
    <div className="flex max-w-2xl flex-col gap-3 text-sm">
      <label className="flex items-center gap-2 font-medium">
        <input
          type="checkbox"
          checked={state.data.enabled}
          disabled={!state.data.available && !state.data.enabled}
          onChange={(e) => toggle.mutate(e.target.checked)}
        />
        Modalità sviluppatore
      </label>
      {state.data.reason && (
        <p className="text-amber-700">{state.data.reason}</p>
      )}
      <p className="text-muted-foreground">
        Con la modalità attiva, dal pannello dell'assistente puoi chiedere
        modifiche all'app. L'agente lavora su una copia separata, esegue tutti i
        test e ti mostra cosa cambia. «Applica» è sempre manuale e salva un
        punto di ripristino; «Annulla» torna alla versione precedente. L'agente
        non legge la cassaforte, i tuoi dati o i documenti e non pubblica nulla
        online. Serve l'avvio da sorgente con <code>scripts/avvio.sh</code>.
      </p>
    </div>
  )
}
