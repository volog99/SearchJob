import { useQuery } from "@tanstack/react-query"

import { AppSettingsService } from "@/client"
import { K } from "@/lib/queryKeys"

export const AUTO_SEND_NOT_READY =
  "Invio automatico non ancora disponibile: con «Da solo» acceso SearchJob per ora non prepara e non invia nulla da sé. Gli annunci restano pronti per te: ti candidi con «Candidatura veloce» e «Conferma»."

/** Il messaggio di «Da solo» (spec dell'invio §6.3): solo se il capo l'ha acceso e un pezzo manca ancora. */
export function autoSendNotice(
  autoApply: boolean | null | undefined,
  available: boolean | undefined,
): string | null {
  return autoApply && available === false ? AUTO_SEND_NOT_READY : null
}

export function AutoSendNotice({ autoApply }: { autoApply?: boolean | null }) {
  const status = useQuery({
    queryKey: [K.appSettings, "auto-send"],
    queryFn: () => AppSettingsService.readAutoSend().then((r) => r.data),
    enabled: Boolean(autoApply),
  })
  const text = autoSendNotice(autoApply, status.data?.available)
  if (!text) return null
  return (
    <p role="status" className="text-xs text-warning">
      {text}
    </p>
  )
}
