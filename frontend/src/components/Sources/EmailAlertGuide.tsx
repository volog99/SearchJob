// C34: la via lecita per LinkedIn e per i portali che non si leggono, in 3 passi.
import { Link } from "@tanstack/react-router"
import { useState } from "react"

import Steps from "@/components/Common/Steps"
import { Button } from "@/components/ui/button"
import { portalsSentence } from "./emailPortals"

export default function EmailAlertGuide({
  address,
}: {
  address: string | null
}) {
  const [open, setOpen] = useState(false)
  return (
    <div className="flex flex-col gap-2" data-testid="guida-avvisi-email">
      <div className="flex items-start gap-2">
        <p className="min-w-0 flex-1 text-sm text-foreground-secondary">
          Riconosco gli avvisi di {portalsSentence()}: ogni annuncio arriva con
          la fonte vera, per esempio «LinkedIn via email». Per LinkedIn è
          l'unica via: il sito non si legge in automatico.
        </p>
        <Button
          size="sm"
          variant="ghost"
          className="-my-1 shrink-0"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {open ? "Nascondi" : "Come si attiva"}
        </Button>
      </div>
      {open && (
        <Steps>
          <span>
            Sul sito crea un avviso con mansione e zona: su LinkedIn «Offerte di
            lavoro › Avviso», su Indeed «Ricevi nuove offerte via email», su
            Subito «Salva ricerca».
          </span>
          <span>
            {address ? (
              <>
                Scegli di riceverlo via email, all'indirizzo della{" "}
                <Link
                  to="/collegamenti"
                  hash="collegamenti-email"
                  className="underline"
                >
                  posta collegata
                </Link>{" "}
                ({address}).
              </>
            ) : (
              <>
                Prima collega la posta: senza, gli avvisi non arrivano a
                SearchJob.{" "}
                <Link
                  to="/collegamenti"
                  hash="collegamenti-email"
                  className="underline"
                >
                  Collega la posta
                </Link>
              </>
            )}
          </span>
          <span>
            Fatto: a ogni avviso leggo gli annunci, li valuto come gli altri e
            lascio l'email nella tua casella.
          </span>
        </Steps>
      )}
    </div>
  )
}
