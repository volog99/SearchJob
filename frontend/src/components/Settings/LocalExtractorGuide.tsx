// Guida all'installazione di NuExtract (spec estrazione locale §4): niente download dall'app, solo i due comandi
// e il rimando alla «Verifica» di Ollama, che dice se il modello c'è.
import { Link } from "@tanstack/react-router"

import Technical from "@/components/Common/Technical"
import { useKeys } from "./KeysSection"
import {
  NUEXTRACT_COMMANDS,
  NUEXTRACT_ID,
  nuextractInstalled,
} from "./localExtractor"

const STATE: Record<string, string> = {
  true: "Installato: la «Verifica» di Ollama lo trova. Assegnalo al ruolo Estrattore qui sotto, in «Ruoli».",
  false:
    "Non ancora installato: la «Verifica» di Ollama non lo trova. Segui i due passi qui sotto.",
  null: "Ollama non è ancora collegato o verificato: aggiungilo in Chiavi API, poi segui i passi qui sotto.",
}

export default function LocalExtractorGuide({ admin }: { admin: boolean }) {
  const keys = useKeys(admin)
  const installed = admin && keys.data ? nuextractInstalled(keys.data) : null
  return (
    <div
      className="flex flex-col gap-2 text-sm"
      data-testid="guida-modello-locale"
    >
      <p className="text-muted-foreground">
        Facoltativo. Un modello che gira sul tuo PC con Ollama e legge gli
        annunci dalle pagine senza mandarle al cloud: regge i cambi dei siti, ma
        usa la scheda video (circa 3,4 GB da scaricare, regolato per una scheda
        da 8 GB). L'app non scarica nulla da sola.
      </p>
      {admin && !keys.isPending && (
        <p
          className={installed ? "text-success" : "text-warning"}
          data-testid="stato-modello-locale"
        >
          {STATE[String(installed)]}
        </p>
      )}
      <ol className="flex list-decimal flex-col gap-2 pl-5">
        <li>
          Con Ollama installato, apri un terminale nella cartella di SearchJob e
          scrivi:
          {NUEXTRACT_COMMANDS.map((cmd) => (
            <pre
              key={cmd}
              className="mt-1 overflow-x-auto rounded-md bg-surface-2 px-3 py-2 font-mono text-xs"
            >
              {cmd}
            </pre>
          ))}
        </li>
        <li>
          In{" "}
          <Link
            to="/settings/$section"
            params={{ section: "sistema" }}
            className="text-primary underline"
          >
            Chiavi API
          </Link>{" "}
          premi «Verifica di nuovo» sulla voce Ollama: se il modello c'è,
          compare tra quelli offerti.
        </li>
        <li>
          Verificato, diventa il modello consigliato del ruolo Estrattore e lo
          usa chi è su «Automatico»; una scelta fatta in «Ruoli» resta. Per i
          siti letti con una ricetta puoi scegliere sito per sito «Leggi con il
          modello locale» (Annunci › Fonti).
        </li>
      </ol>
      <Technical>Modello nel catalogo: {NUEXTRACT_ID}</Technical>
    </div>
  )
}
