// Guida in 3 passi per Gmail: la password normale non funziona, serve una «password per le app».
import { ExternalLink } from "lucide-react"

export const isGmail = (address: string, presetId?: string | null) =>
  presetId === "gmail" || /@(gmail|googlemail)\.com\s*$/i.test(address.trim())

const link = (href: string, text: string) => (
  <a
    href={href}
    target="_blank"
    rel="noreferrer"
    className="inline-flex items-center gap-1 underline"
  >
    {text}
    <ExternalLink className="size-3" aria-hidden />
  </a>
)

export default function GmailGuide() {
  return (
    <div
      className="flex flex-col gap-1 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900 dark:bg-amber-950 dark:text-amber-100"
      data-testid="guida-gmail"
    >
      <b>
        Gmail non accetta la password normale: servono 3 passi (una volta sola).
      </b>
      <ol className="ml-5 list-decimal">
        <li>
          Attiva la verifica in due passaggi:{" "}
          {link(
            "https://myaccount.google.com/signinoptions/twosv",
            "Verifica in due passaggi",
          )}
        </li>
        <li>
          Crea una password per le app (nome a piacere, es. «SearchJob»):{" "}
          {link(
            "https://myaccount.google.com/apppasswords",
            "Password per le app",
          )}
        </li>
        <li>
          Incolla qui le 16 lettere (gli spazi non contano) e attiva IMAP in
          Gmail: Impostazioni → Inoltro e POP/IMAP → Attiva IMAP.
        </li>
      </ol>
    </div>
  )
}
