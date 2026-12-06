import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { useState } from "react"

import { AssistantService } from "@/client"
import { useAiReady } from "@/components/Common/AiCost"
import { Button } from "@/components/ui/button"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet"
import { errorText as baseErrorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"

type Evaluation = {
  punti_forti?: string[]
  da_migliorare?: string[]
  risposta_modello?: string | null
}

const errorText = (e: unknown) =>
  baseErrorText(e, "Simulazione non disponibile: controlla il provider AI")

/** Colloquio di prova: una domanda alla volta, valutazione di ogni risposta, giudizio finale. */
export default function InterviewSimulation({
  appId,
  label = "Simula il colloquio",
  size = "sm",
}: {
  appId: string
  label?: string
  size?: "sm" | "default"
}) {
  const queryClient = useQueryClient()
  const ready = useAiReady("intervistatore")
  const [conversation, setConversation] = useState<string | null>(null)
  const [text, setText] = useState("")
  const messages = useQuery({
    queryKey: [K.simulation, conversation],
    queryFn: () =>
      AssistantService.listMessages({
        path: { conversation_id: conversation ?? "" },
      }).then((r) => r.data),
    enabled: Boolean(conversation),
  })
  const start = useMutation({
    mutationFn: () =>
      AssistantService.startSimulation({
        path: { application_id: appId },
      }).then((r) => r.data),
    onSuccess: (c) => setConversation(c?.id ?? null),
    meta: { errorToast: false }, // errore mostrato sotto il pulsante
  })
  const reply = useMutation({
    meta: { errorToast: false }, // errore mostrato sotto la risposta
    mutationFn: (answer: string) =>
      AssistantService.answerSimulation({
        path: { conversation_id: conversation ?? "" },
        body: { text: answer },
      }),
    onSuccess: () => {
      setText("")
      queryClient.invalidateQueries({ queryKey: [K.simulation, conversation] })
    },
  })
  const list = messages.data ?? []
  const finished = list.some((m) => m.data?.fine)
  return (
    <Sheet>
      <SheetTrigger asChild>
        <Button size={size} variant="outline">
          {label}
        </Button>
      </SheetTrigger>
      <SheetContent className="w-full overflow-y-auto p-4 sm:max-w-lg">
        <SheetTitle>Simulazione di colloquio</SheetTitle>
        <SheetDescription>
          Rispondi come faresti davvero: dopo ogni risposta ricevi una
          valutazione.
        </SheetDescription>
        {!ready && (
          <div className="flex flex-col gap-2 text-sm" data-testid="senza-ai">
            <p>
              La simulazione ha bisogno di un'AI e adesso non ce n'è nessuna
              collegata: aggiungi una chiave o un modello sul tuo PC.
            </p>
            <Button asChild className="self-start">
              <Link to="/settings/$section" params={{ section: "ai" }}>
                Collega un'AI
              </Link>
            </Button>
          </div>
        )}
        {ready && !conversation && (
          <Button
            onClick={() => start.mutate()}
            disabled={start.isPending}
            className="self-start"
          >
            {start.isPending ? "Preparo la prima domanda…" : "Inizia"}
          </Button>
        )}
        {start.isError && (
          <p className="text-sm text-destructive">{errorText(start.error)}</p>
        )}
        <div className="flex flex-col gap-3 text-sm">
          {list.map((m) => {
            const v = (m.data?.valutazione ?? null) as Evaluation | null
            return (
              <div key={m.id} className="flex flex-col gap-2">
                {v && (
                  <div
                    className="rounded-md border p-2"
                    data-testid="valutazione"
                  >
                    {!!v.punti_forti?.length && (
                      <p className="text-success">
                        Bene: {v.punti_forti.join("; ")}
                      </p>
                    )}
                    {!!v.da_migliorare?.length && (
                      <p className="text-warning">
                        Da migliorare: {v.da_migliorare.join("; ")}
                      </p>
                    )}
                    {v.risposta_modello && (
                      <p className="text-muted-foreground">
                        Esempio: {v.risposta_modello}
                      </p>
                    )}
                  </div>
                )}
                <p
                  className={
                    m.role === "user"
                      ? "self-end rounded-lg bg-primary px-3 py-2 text-primary-foreground"
                      : m.data?.fine
                        ? "rounded-lg bg-muted px-3 py-2 font-medium"
                        : "self-start rounded-lg bg-muted px-3 py-2"
                  }
                >
                  {m.content}
                </p>
              </div>
            )
          })}
        </div>
        {conversation && (
          <form
            className="flex flex-col gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              if (text.trim()) reply.mutate(text.trim())
            }}
          >
            <textarea
              aria-label="La tua risposta"
              className="min-h-24 rounded-md border bg-transparent p-2 text-sm"
              value={text}
              maxLength={4000}
              disabled={finished || reply.isPending}
              onChange={(e) => setText(e.target.value)}
            />
            {reply.isError && (
              <p className="text-sm text-destructive">
                {errorText(reply.error)}
              </p>
            )}
            <Button
              type="submit"
              disabled={finished || reply.isPending || !text.trim()}
              className="self-end"
            >
              {reply.isPending ? "Valuto…" : "Rispondi"}
            </Button>
          </form>
        )}
      </SheetContent>
    </Sheet>
  )
}
