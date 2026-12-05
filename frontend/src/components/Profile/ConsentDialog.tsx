// Conferma prima di mandare un documento dell'utente a un provider in cloud (spec Provider AI liberi §5.2):
// per l'identità ogni volta, senza «ricorda»; per l'immagine intera di un altro documento anche «sempre».
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"

export type ConsentKind = "identita" | "immagine"
export type ConsentRequest = { ask: ConsentKind; provider: string }
export type ConsentChoice = { consent: ConsentKind[]; remember_image: boolean }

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
  const cloud = `${request?.provider ?? "AI"} (cloud)`
  const choose = (consent: ConsentKind[], remember = false) =>
    onChoose({ consent, remember_image: remember })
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
