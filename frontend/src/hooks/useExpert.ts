// Modalità esperta (spec Fase 10 §10.5): «Mostra dettagli tecnici» in Impostazioni › Generale.
import { useAppSettings } from "@/components/Settings/useAppSettings"

export default function useExpert(): boolean {
  return Boolean(useAppSettings().data?.show_technical)
}
