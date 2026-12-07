// «Impara un sito» (F56): la finestra. Diario, istruzioni e anteprima finale; le domande ferme in alto.
// Chiuderla (X, Esc, clic fuori) non ferma nulla: il lavoro prosegue nel backend.
import { useQueryClient } from "@tanstack/react-query"
import { Loader2 } from "lucide-react"
import { useState } from "react"

import { useConfirm } from "@/components/Common/ConfirmProvider"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Skeleton } from "@/components/ui/skeleton"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import CorrectForm from "./CorrectForm"
import ForgetSession from "./ForgetSession"
import LearnDiary from "./LearnDiary"
import LearnPreview from "./LearnPreview"
import LearnQuestion from "./LearnQuestion"
import LearnRecipe from "./LearnRecipe"
import LearnStart from "./LearnStart"
import {
  accessLine,
  badgeOf,
  isFinal,
  questionKind,
  type RecipeView,
} from "./learnState"
import ReviewAgain from "./ReviewAgain"
import { useSiteLearning } from "./useSiteLearning"

export type LearnTarget = { id: string; name: string; url: string }

export default function LearnDialog({
  target,
  open,
  intent = "follow",
  onOpenChange,
}: {
  target: LearnTarget
  open: boolean
  /** «start»: da «Reimpara», se l'apprendimento è finito si riparte da capo. */
  intent?: "follow" | "start"
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast } = useCustomToast()
  const confirmDialog = useConfirm()
  const learning = useSiteLearning(target.id, open)
  const { state: s, loaded, readFailed, busy, error } = learning
  const [fixing, setFixing] = useState(false)
  const [asking, setAsking] = useState(false) // «Fermo l'apprendimento?» sul posto
  const [lastLogin, setLastLogin] = useState("")
  const recipe = (s?.recipe ?? null) as RecipeView | null
  const final = s ? isFinal(s.status) : false
  const badge = s ? badgeOf(s) : null
  const working = !!s && !final && s.status !== "anteprima"
  const paused = s?.status === "in_pausa" && !s.question
  const stopped = working && s?.status !== "in_pausa" && !s?.window_open
  const previewRows = (s?.preview ?? []) as Record<string, unknown>[]
  const startLabel =
    s?.status === "annullata"
      ? "Riprova da capo"
      : s?.status === "errore"
        ? "Riprova"
        : final
          ? "Impara di nuovo"
          : "Impara questo sito"
  const showStart =
    loaded && (!s || (final && (s.status !== "finita" || intent === "start")))

  const close = (o: boolean) => {
    if (!o) {
      queryClient.invalidateQueries({ queryKey: [K.sources] })
      // anche con Esc o un clic fuori: il lavoro prosegue, e lo si dice
      if (working)
        showSuccessToast(
          "Continuo in background: se ho bisogno di te ti avviso",
        )
    }
    onOpenChange(o)
  }
  const redo = async () => {
    const ok = await confirmDialog({
      title: "Rifare l'accesso?",
      description:
        "Cancello l'accesso salvato e apro la finestra: accedi di nuovo tu.",
      confirmLabel: "Rifai accesso",
      destructive: false,
    })
    if (!ok) return
    await learning.redoLogin()
  }
  const accept = async () => {
    if (await learning.confirm(true)) {
      showSuccessToast(`Fonte attivata: ${target.url}, senza AI`)
      queryClient.invalidateQueries({ queryKey: [K.sources] })
    }
  }

  return (
    <Dialog open={open} onOpenChange={close}>
      <DialogContent
        className="flex max-h-[88vh] w-[min(720px,calc(100vw-2rem))] max-w-none flex-col gap-3 overflow-hidden sm:max-w-none"
        data-testid="finestra-apprendimento"
      >
        <DialogHeader>
          <div className="flex flex-wrap items-center gap-2 pr-6">
            <DialogTitle>Apprendimento sito</DialogTitle>
            {badge && (
              <Badge tone={badge.tone} data-testid="stato-apprendimento">
                {badge.busy && (
                  <Loader2
                    aria-hidden="true"
                    className="animate-spin motion-reduce:animate-none"
                  />
                )}
                {badge.label}
              </Badge>
            )}
          </div>
          <DialogDescription className="font-mono text-xs break-all">
            {target.url}
          </DialogDescription>
          {s && s.captchas_30d > 0 && (
            <p className="text-xs text-muted-foreground">
              CAPTCHA negli ultimi 30 giorni: {s.captchas_30d}
            </p>
          )}
        </DialogHeader>

        <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto pr-1">
          {!loaded && (
            <div role="status" className="flex flex-col gap-2">
              <span className="text-sm text-muted-foreground">
                Apro l'apprendimento…
              </span>
              <Skeleton className="h-10 w-full" />
            </div>
          )}
          {readFailed && (
            <div
              role="alert"
              className="flex flex-wrap items-center gap-2 rounded-md bg-warning-soft p-2 text-sm"
            >
              <span>Non riesco a leggere lo stato: riprovo.</span>
              <Button
                size="sm"
                variant="outline"
                onClick={() => learning.retryRead()}
              >
                Riprova
              </Button>
            </div>
          )}
          {error && !(fixing && questionKind(error) === "domain") && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}

          {showStart && (
            <>
              {s?.status === "errore" && (
                <p role="alert" className="text-sm text-destructive">
                  {s.reason ||
                    learning.events.at(-1)?.text ||
                    "Non sono riuscito a imparare questo sito. Riprova o aggiungilo a mano."}
                </p>
              )}
              {s?.status === "annullata" && (
                <p className="text-sm">Annullato.</p>
              )}
              <LearnStart
                learning={learning}
                initialLogin={lastLogin || (recipe?.login?.url ?? "")}
                label={startLabel}
                onLogin={setLastLogin}
              />
            </>
          )}

          {stopped && (
            <div
              role="alert"
              className="flex flex-col gap-2 rounded-md bg-warning-soft p-3 text-sm"
              data-testid="finestra-chiusa"
            >
              <span>
                La finestra del browser è stata chiusa. Il lavoro è fermo.
              </span>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  disabled={busy}
                  onClick={() => learning.start({})}
                >
                  Riprendi
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={busy}
                  onClick={() => learning.answer("annulla")}
                >
                  Annulla
                </Button>
              </div>
            </div>
          )}

          {s && !final && !stopped && (
            <LearnQuestion learning={learning} captchas={s.captchas} />
          )}

          {s?.status === "anteprima" &&
            (fixing && recipe ? (
              <CorrectForm
                recipe={recipe}
                learning={learning}
                onClose={() => setFixing(false)}
              />
            ) : (
              <LearnPreview rows={previewRows} reason={s.reason} />
            ))}

          {s?.status === "finita" && !showStart && (
            <p className="text-sm" data-testid="fonte-attivata">
              Fonte attivata. Istruzioni pronte: da ora le letture sono senza
              AI. {recipe?.login?.url && `${accessLine(s)}.`}
            </p>
          )}

          {s && (
            <>
              <LearnDiary events={learning.events} />
              <LearnRecipe recipe={recipe} />
            </>
          )}
        </div>

        {s && (
          <div className="flex flex-wrap items-center gap-2 border-t pt-3">
            {s.status === "anteprima" && !fixing && (
              <>
                <Button
                  disabled={busy || previewRows.length === 0}
                  aria-describedby={
                    previewRows.length === 0 ? "usa-motivo" : undefined
                  }
                  onClick={accept}
                >
                  Usa questo sito
                </Button>
                {recipe && (
                  <Button
                    variant="outline"
                    disabled={busy}
                    onClick={() => setFixing(true)}
                  >
                    Correggi a mano
                  </Button>
                )}
                <ReviewAgain learning={learning} />
                <Button
                  variant="ghost"
                  className="ml-auto"
                  disabled={busy}
                  onClick={() => learning.confirm(false)}
                >
                  Scarta
                </Button>
                {previewRows.length === 0 && (
                  <p
                    id="usa-motivo"
                    className="w-full text-xs text-muted-foreground"
                  >
                    Senza annunci di prova non posso attivare il sito: correggi
                    a mano o scartalo.
                  </p>
                )}
                <p className="w-full text-xs text-muted-foreground">
                  Cambi la frequenza dalla riga della fonte.
                </p>
              </>
            )}
            {s.status === "finita" && !showStart && (
              <>
                <ReviewAgain learning={learning} />
                {recipe?.login && (
                  <Button variant="outline" disabled={busy} onClick={redo}>
                    Rifai accesso
                  </Button>
                )}
                {s.session_saved && (
                  <ForgetSession
                    sourceId={target.id}
                    name={target.name}
                    onDone={() => learning.retryRead()}
                  />
                )}
                <Button className="ml-auto" onClick={() => close(false)}>
                  Chiudi
                </Button>
              </>
            )}
            {paused && (
              <>
                <Button disabled={busy} onClick={() => learning.start({})}>
                  Riprendi
                </Button>
                <Button
                  variant="outline"
                  disabled={busy}
                  title="Fa un solo passo (accesso o lettura) e si rimette in pausa"
                  onClick={() => learning.step()}
                >
                  Avanti un passo
                </Button>
              </>
            )}
            {working &&
              !paused &&
              s.window_open &&
              s.status !== "in_pausa" &&
              !s.question && (
                <Button
                  variant="outline"
                  disabled={busy || learning.pausing}
                  onClick={() => learning.pause()}
                >
                  {learning.pausing ? "Metto in pausa…" : "Pausa"}
                </Button>
              )}
            {working && (
              <>
                <Button
                  variant="outline"
                  className="ml-auto"
                  onClick={() => close(false)}
                >
                  Continua in background
                </Button>
                {asking ? (
                  <fieldset className="flex min-w-0 flex-wrap items-center gap-2 text-sm">
                    <legend className="sr-only">
                      Conferma: fermo l'apprendimento
                    </legend>
                    Fermo l'apprendimento? Le pagine già lette restano nel
                    diario.
                    <Button
                      size="sm"
                      variant="destructive"
                      disabled={busy}
                      onClick={async () => {
                        await learning.answer("annulla")
                        setAsking(false)
                      }}
                    >
                      Sì, fermo
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => setAsking(false)}
                    >
                      No, continua
                    </Button>
                  </fieldset>
                ) : (
                  !stopped && (
                    <Button
                      variant="ghost"
                      disabled={busy}
                      onClick={() => setAsking(true)}
                    >
                      Annulla
                    </Button>
                  )
                )}
              </>
            )}
            {showStart && (
              <Button variant="outline" onClick={() => close(false)}>
                Chiudi
              </Button>
            )}
          </div>
        )}
        {!s && loaded && (
          <div className="flex justify-end">
            <Button variant="outline" onClick={() => close(false)}>
              Chiudi
            </Button>
          </div>
        )}
      </DialogContent>
    </Dialog>
  )
}
