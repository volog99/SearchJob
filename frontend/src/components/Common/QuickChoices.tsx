// Scelte rapide sopra un campo di testo libero (spec Fase 10 §10.4): un clic compila, si può sempre scrivere.
import { Button } from "@/components/ui/button"

export default function QuickChoices({
  choices,
  onPick,
  label,
}: {
  choices: string[]
  onPick: (value: string) => void
  label: string
}) {
  return (
    <fieldset className="flex flex-wrap gap-1">
      <legend className="sr-only">{label}</legend>
      {choices.map((c) => (
        <Button
          key={c}
          type="button"
          size="sm"
          variant="outline"
          className="h-7 px-2 text-xs touch:h-10"
          onClick={() => onPick(c)}
        >
          {c}
        </Button>
      ))}
    </fieldset>
  )
}
