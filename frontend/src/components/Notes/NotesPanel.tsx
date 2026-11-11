import { useQuery } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"

import { NotesService } from "@/client"
import { Button } from "@/components/ui/button"
import useActiveProfile from "@/hooks/useActiveProfile"
import { K } from "@/lib/queryKeys"
import History from "./History"
import LinkDialog from "./LinkDialog"
import NotesEditor from "./NotesEditor"
import useNoteSync from "./useNoteSync"

const LABEL = {
  saved: "Salvato",
  saving: "Salvataggio…",
  error: "Non salvato: nuovo tentativo",
} as const

/** Bloc note laterale: resta aperto cambiando pagina, si salva da solo. */
export default function NotesPanel({ onClose }: { onClose: () => void }) {
  const { active } = useActiveProfile()
  const last = useRef("") // il profilo attivo può sparire un istante durante un ricaricamento
  if (active?.id) last.current = active.id
  // cambio di profilo: tutto lo stato del foglio riparte da zero (mai il testo di A salvato su B)
  return (
    <NotesSheet key={last.current} profileId={last.current} onClose={onClose} />
  )
}

function NotesSheet({
  profileId,
  onClose,
}: {
  profileId: string
  onClose: () => void
}) {
  const sync = useNoteSync(profileId)
  const [selection, setSelection] = useState({ text: "", anchor: 0 })
  const [linking, setLinking] = useState(false)
  const [history, setHistory] = useState(false)
  const links = useQuery({
    queryKey: [K.noteLinks, profileId, "all"],
    queryFn: () =>
      NotesService.readLinks({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(profileId),
  })
  const highlights = (links.data ?? [])
    .filter((l) => l.status === "ok")
    .map((l) => l.snippet)
  const close = () => {
    sync.flush() // alla chiusura si salva subito
    onClose()
  }
  // Esc chiude come gli altri pannelli (G16); `close` cambia a ogni disegno, si legge dal ref
  const closeRef = useRef(close)
  closeRef.current = close
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !e.defaultPrevented) closeRef.current()
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [])
  return (
    <aside
      data-testid="notes-panel"
      aria-label="Appunti"
      className="fixed top-16 right-0 bottom-0 z-30 flex w-full flex-col gap-3 overflow-y-auto border-l bg-background p-4 sm:w-[400px]"
      style={{ boxShadow: "0 8px 24px rgba(15,17,21,.12)" }}
    >
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Appunti</h2>
        <span
          className={`text-xs ${sync.state === "error" ? "text-destructive" : "text-muted-foreground"}`}
          aria-live="polite"
        >
          {LABEL[sync.state]}
        </span>
        <Button
          size="sm"
          variant="ghost"
          aria-label="Chiudi appunti"
          onClick={close}
        >
          ✕
        </Button>
      </div>
      {sync.rejected !== null && (
        <div className="rounded-md border border-destructive p-2 text-sm">
          <p className="font-medium">Testo non salvato</p>
          <p className="text-muted-foreground">
            Il foglio è stato modificato in un'altra scheda: qui sotto c'è il
            testo aggiornato. Copia il tuo testo se ti serve.
          </p>
          <pre className="mt-1 max-h-32 overflow-auto whitespace-pre-wrap text-xs">
            {sync.rejected}
          </pre>
          <div className="mt-1 flex gap-2">
            <Button
              size="sm"
              variant="outline"
              onClick={() =>
                navigator.clipboard?.writeText(sync.rejected ?? "")
              }
            >
              Copia
            </Button>
            <Button size="sm" variant="ghost" onClick={sync.clearRejected}>
              Chiudi
            </Button>
          </div>
        </div>
      )}
      <div className="flex gap-2">
        <Button
          size="sm"
          variant="outline"
          disabled={!selection.text.trim()}
          title="Seleziona del testo nel foglio"
          onClick={() => setLinking(true)}
        >
          Collega a…
        </Button>
        <Button size="sm" variant="outline" onClick={() => setHistory(true)}>
          Cronologia
        </Button>
      </div>
      {sync.loadError && sync.content === null && (
        <div role="alert" className="flex items-center gap-2 text-sm">
          Non riesco a leggere gli appunti.
          <Button size="sm" variant="outline" onClick={sync.retryLoad}>
            Riprova
          </Button>
        </div>
      )}
      {sync.content !== null && (
        <NotesEditor
          value={sync.content}
          onChange={sync.change}
          onSelect={(text, anchor) => setSelection({ text, anchor })}
          highlights={highlights}
        />
      )}
      <LinkDialog
        profileId={profileId}
        snippet={selection.text}
        anchor={selection.anchor}
        open={linking}
        onOpenChange={setLinking}
      />
      <History
        profileId={profileId}
        open={history}
        onOpenChange={setHistory}
        onRestored={sync.reload}
      />
      <p className="text-xs text-muted-foreground">
        Gli appunti restano sul tuo computer e non vengono mai mandati all'AI.
      </p>
    </aside>
  )
}
