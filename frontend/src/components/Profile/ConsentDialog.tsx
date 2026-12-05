// Conferma prima di mandare un documento dell'utente a un provider in cloud (spec Provider AI liberi §5.2):
// per l'identità ogni volta, senza «ricorda»; per l'immagine intera di un altro documento anche «sempre».
// Nel dubbio anche «È un documento d'identità?» (§5.3): senza risposta resta un documento d'identità.
import { useState } from "react"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"

export type ConsentKind = "identita" | "immagine"
export type ConsentRequest = {
  ask: ConsentKind
  provider: string
  in_doubt?: boolean
}
export type ConsentChoice = {
  consent: ConsentKind[]
  remember_image: boolean
  is_identity?: boolean | null
}

const IMAGE_WARNING =
  "L'immagine contiene i tuoi dati in chiaro: la pseudonimizzazione vale solo per il testo."

export default function ConsentDialog({
  request,
  name,
  busy,
  onChoose,
  onClose,
}: {
  request: ConsentRequest | null
  name: string
  busy: boolean
  onChoose: (choice: ConsentChoice) => void
  onClose: () => void
}) {
  const identity = request?.ask === "identita"
  const doubt = identity && Boolean(request?.in_doubt)
  const [answer, setAnswer] = useState("")
  const cloud = `${request?.provider ?? "AI"} (cloud)`
  const choose = (consent: ConsentKind[], remember = false) =>
    onChoose({
      consent,
      remember_image: remember,
      // la risposta vale solo per questo documento; nessuna risposta = d'identità (scelta prudente)
      ...(doubt && answer ? { is_identity: answer === "si" } : {}),
    })
  return (
    <Dialog open={Boolean(request)} onOpenChange={(o) => !o && onClose()}>
      <DialogContent data-testid="conferma-documento">
        <DialogHeader>
          <DialogTitle>
            {identity
              ? `Mandare «${name}» a ${cloud}?`
              : `Leggere «${name}» con ${cloud}?`}
          </DialogTitle>
          <DialogDescription>
            {identity
              ? `Può essere un documento d'identità. Il testo, senza nome, codici e righe MRZ, andrà a ${cloud}. La conferma vale solo questa volta.`
              : `Al cloud va il testo letto sul PC, senza nome e recapiti. L'immagine intera solo se lo scegli.`}
          </DialogDescription>
        </DialogHeader>
        {doubt && (
          <div className="flex flex-col gap-2" data-testid="domanda-identita">
            <p className="text-sm font-medium">È un documento d'identità?</p>
            <ToggleGroup
              type="single"
              variant="outline"
              value={answer}
              onValueChange={setAnswer}
              aria-label="È un documento d'identità?"
            >
              <ToggleGroupItem value="si">Sì</ToggleGroupItem>
              <ToggleGroupItem value="no">No</ToggleGroupItem>
            </ToggleGroup>
            <p className="text-xs text-muted-foreground">
              {answer === "no"
                ? "Sarà un documento normale: il testo, senza nome e recapiti, servirà anche al profilo. L'immagine parte solo con «Invia anche l'immagine»."
                : "Se non rispondi resta un documento d'identità: archiviato senza testo."}
            </p>
          </div>
        )}
        <p className="text-sm text-muted-foreground">{IMAGE_WARNING}</p>
        <DialogFooter className="flex-wrap gap-2">
          <Button variant="outline" onClick={onClose}>
            Annulla
          </Button>
          {identity ? (
            <>
              <Button disabled={busy} onClick={() => choose(["identita"])}>
                Invia solo il testo, questa volta
              </Button>
              <Button
                variant="outline"
                disabled={busy}
                onClick={() => choose(["identita", "immagine"])}
              >
                Invia anche l'immagine, questa volta
              </Button>
            </>
          ) : (
            <>
              <Button disabled={busy} onClick={() => choose([])}>
                Solo il testo (consigliato)
              </Button>
              <Button
                variant="outline"
                disabled={busy}
                onClick={() => choose(["immagine"])}
              >
                Immagine, solo questa volta
              </Button>
              <Button
                variant="outline"
                disabled={busy}
                onClick={() => choose(["immagine"], true)}
              >
                Immagine, sempre per questo documento
              </Button>
            </>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
