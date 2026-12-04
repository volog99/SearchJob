// «Leggi con il modello locale» per un sito letto con una ricetta (spec estrazione locale §4b, `PATCH /sources/{id}`
// con `local_reading`): alternativa scelta per sito, di serie resta la ricetta.
import { useMutation } from "@tanstack/react-query"
import { useEffect, useState } from "react"

import { type Source, SourcesService } from "@/client"
import { Switch } from "@/components/ui/switch"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"

/** Chiave di `Source.config` scritta dal backend (`recipe_page.LOCAL_READING`). */
export const LOCAL_READING = "modello_locale"

export const LOCAL_READING_HELP =
  "La ricetta è veloce ma si rompe quando il sito cambia; il modello locale regge i cambi, resta sul PC ma usa la scheda video."

export default function LocalReadingSwitch({
  source,
  onDone,
  indent = false,
}: {
  source: Source
  onDone: () => void
  indent?: boolean
}) {
  const { showErrorToast } = useCustomToast()
  const saved = source.config?.[LOCAL_READING] === true
  const [on, setOn] = useState(saved) // cambia subito sullo schermo, poi si salva
  useEffect(() => setOn(saved), [saved])
  const save = useMutation({
    mutationFn: (value: boolean) =>
      SourcesService.setSourceStatus({
        path: { source_id: source.id ?? "" },
        body: { local_reading: value },
      }),
    onError: (e) => {
      setOn(saved)
      showErrorToast(errorText(e))
    },
    onSettled: onDone,
  })
  const id = `locale-${source.id}`
  return (
    <span
      className={`flex basis-full flex-col gap-0.5 text-[13px] ${indent ? "pl-11" : ""}`}
    >
      <span className="flex items-center gap-2">
        <Switch
          id={id}
          checked={on}
          disabled={save.isPending}
          aria-describedby={`${id}-aiuto`}
          onCheckedChange={(value) => {
            setOn(value)
            save.mutate(value)
          }}
        />
        <label htmlFor={id}>Leggi con il modello locale</label>
      </span>
      <span id={`${id}-aiuto`} className="text-muted-foreground">
        {LOCAL_READING_HELP}
      </span>
    </span>
  )
}
