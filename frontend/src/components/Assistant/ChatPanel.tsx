import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"
import { useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { AssistantService, DevmodeService } from "@/client"
import { useQuickApply } from "@/components/Applications/useQuickApply"
import {
  type ChatSession,
  chatConversation,
} from "@/components/Assistant/chatSession"
import DevChanges from "@/components/Assistant/DevChanges"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import useActiveProfile from "@/hooks/useActiveProfile"
import useAuth from "@/hooks/useAuth"
import { K } from "@/lib/queryKeys"
import { postStream } from "@/lib/sse"

type Proposal = {
  tipo: "candidati" | "segnalazione" | "vai" | "azione_connettore"
  etichetta: string
  link?: string
  dettaglio?: string
}

export default function ChatPanel({ session }: { session: ChatSession }) {
  const { active } = useActiveProfile()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const conversation = chatConversation(session.state, active?.id)
  const setConversation = (id: string | null) =>
    session.setState({ conversation: id, profileId: active?.id ?? null })
  const text = session.draft
  const setText = session.setDraft
  const log = useRef<HTMLDivElement>(null)
  const [pending, setPending] = useState<string | null>(null)
  const [steps, setSteps] = useState<string[]>([])
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [dev, setDev] = useState(false)
  const { user } = useAuth()
  const devMode = useQuery({
    queryKey: [K.devMode],
    queryFn: () => DevmodeService.readDevMode().then((r) => r.data),
    enabled: Boolean(user?.is_superuser),
  })
  const messages = useQuery({
    queryKey: [K.chat, conversation],
    queryFn: () =>
      AssistantService.listMessages({
        path: { conversation_id: conversation ?? "" },
      }).then((r) => r.data),
    enabled: Boolean(conversation),
  })
  // la risposta nuova resta in vista (A2): l'area scorre all'ultimo messaggio
  const count = (messages.data?.length ?? 0) + steps.length
  useEffect(() => {
    if (log.current && count >= 0)
      log.current.scrollTop = log.current.scrollHeight
  }, [count])
  const quick = useQuickApply(active?.id ?? "")
  const confirm = useMutation({
    mutationFn: (id: string) =>
      AssistantService.confirmProposal({ path: { message_id: id } }),
    onSuccess: (res) => {
      const out = res.data as
        | {
            esito?: string
            motivo?: string
            candidatura?: string
            annuncio?: string
          }
        | undefined
      if (out?.esito !== "anteprima") return
      // «Candidati» prepara soltanto: la finestra «Confermi l'invio?» si apre qui (C0c, C0d)
      if (out.annuncio) return quick.start(out.annuncio)
      toast(out.motivo ?? "Anteprima pronta in Candidature", {
        action: {
          label: "Apri",
          onClick: () =>
            navigate({ to: "/candidature", search: { app: out.candidatura } }),
        },
      })
    },
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.chat, conversation] }),
  })
  if (!active)
    return (
      <p className="p-4 text-sm">
        Crea prima un profilo per usare l'assistente.
      </p>
    )

  async function send() {
    const question = text.trim()
    if (!question || busy || !active) return
    setBusy(true)
    setError(null)
    setSteps([])
    setPending(question)
    setText("")
    const restore = (q: string) => setText((cur) => cur || q) // invio fallito: la domanda torna (F13)
    try {
      let id = conversation
      if (!id) {
        const created = await AssistantService.createConversation({
          path: { profile_id: active.id ?? "" },
          body: { kind: "chat" },
        })
        id = created.data?.id ?? null
        setConversation(id)
      }
      await postStream(
        `/api/v1/conversations/${id}/messages`,
        { text: question },
        (e) => {
          if (e.type === "step" && e.label)
            setSteps((s) => [...s, e.label as string])
          if (e.type === "error") setError(e.label ?? "Errore dell'assistente")
        },
      )
    } catch (e) {
      setError((e as Error).message)
      restore(question)
    } finally {
      setPending(null)
      setBusy(false)
      await queryClient.invalidateQueries({ queryKey: [K.chat] })
    }
  }

  function act(id: string, p: Proposal) {
    // l'errore lo mostra il gestore globale; si naviga solo se l'azione riesce
    confirm.mutate(id, {
      onSuccess: () => {
        if (p.tipo === "vai" && p.link) navigate({ to: p.link })
      },
    })
  }

  return (
    <div className="flex h-full flex-col gap-3">
      {quick.dialog}
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">Assistente</h2>
        {devMode.data?.enabled && (
          <Button variant="ghost" size="sm" onClick={() => setDev(!dev)}>
            {dev ? "Torna alla chat" : "Modifica l'app"}
          </Button>
        )}
        <Button
          variant="ghost"
          size="sm"
          onClick={() => {
            setConversation(null)
            setSteps([])
            setError(null)
          }}
        >
          Nuova conversazione
        </Button>
      </div>
      {dev ? (
        <div className="flex-1 overflow-y-auto">
          <DevChanges />
        </div>
      ) : (
        <>
          <div
            ref={log}
            role="log"
            aria-live="polite"
            aria-label="Conversazione con l'assistente"
            className="flex flex-1 flex-col gap-2 overflow-y-auto text-sm"
            data-testid="chat-messaggi"
          >
            {(messages.data ?? []).map((m) => {
              const p = (m.data?.proposta ?? null) as Proposal | null
              return (
                <div
                  key={m.id}
                  className={
                    m.role === "user"
                      ? "self-end rounded-lg bg-primary px-3 py-2 text-primary-foreground"
                      : "self-start rounded-lg bg-muted px-3 py-2"
                  }
                >
                  <p className="whitespace-pre-wrap">{m.content}</p>
                  {p && !m.data?.confermata_il && (
                    <div className="mt-2 flex flex-col gap-1">
                      <Button
                        size="sm"
                        className="mt-2"
                        disabled={confirm.isPending}
                        onClick={() => act(m.id, p)}
                      >
                        {p.etichetta}
                      </Button>
                      {p.dettaglio && (
                        <span
                          className="text-xs"
                          data-testid="dettaglio-proposta"
                        >
                          Cosa succede: {p.dettaglio}
                        </span>
                      )}
                    </div>
                  )}
                </div>
              )
            })}
            {pending && (
              <div className="self-end rounded-lg bg-primary px-3 py-2 text-primary-foreground">
                {pending}
              </div>
            )}
            {steps.map((s, i) => (
              <p key={`${s}-${i}`} className="text-xs text-muted-foreground">
                {s}
              </p>
            ))}
            {error && <p className="text-xs text-destructive">{error}</p>}
          </div>
          <form
            className="flex gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              send()
            }}
          >
            <Input
              aria-label="Scrivi all'assistente"
              placeholder="Chiedi qualcosa…"
              value={text}
              maxLength={4000}
              onChange={(e) => setText(e.target.value)}
            />
            <Button type="submit" disabled={busy || !text.trim()}>
              Invia
            </Button>
          </form>
        </>
      )}
    </div>
  )
}
