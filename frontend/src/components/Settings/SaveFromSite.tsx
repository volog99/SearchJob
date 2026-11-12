// «Salva da qualunque sito» (spec otto funzioni §2.2): il pulsante da trascinare nei preferiti.
import { useEffect, useRef } from "react"

import { bookmarkletCode } from "@/lib/bookmarklet"

export default function SaveFromSite() {
  const link = useRef<HTMLAnchorElement>(null)
  useEffect(() => {
    // React blocca gli href «javascript:» nel markup: l'indirizzo si imposta qui, sul nodo
    link.current?.setAttribute("href", bookmarkletCode(window.location.origin))
  }, [])
  return (
    <div className="flex flex-col gap-2">
      <span className="text-sm font-medium">Salva da qualunque sito</span>
      {/* biome-ignore lint/a11y/useValidAnchor: è un link da trascinare nei preferiti; il clic qui non deve partire */}
      <a
        ref={link}
        href="#salva-da-sito"
        onClick={(e) => e.preventDefault()}
        className="w-fit rounded-md border bg-secondary px-3 py-1.5 text-sm font-medium"
        data-testid="bookmarklet"
      >
        Salva in SearchJob
      </a>
      <span className="text-xs text-muted-foreground">
        Trascina il pulsante nella barra dei preferiti. Quando guardi un
        annuncio su qualunque sito, anche con l'accesso, cliccalo: SearchJob lo
        legge, gli dà il punteggio e lo salva. Se il browser lo chiede, consenti
        le finestre popup per quel sito.
      </span>
    </div>
  )
}
