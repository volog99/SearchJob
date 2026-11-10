import { Search } from "lucide-react"

import { Button } from "@/components/ui/button"

export default function SearchButton({
  running,
  onStart,
}: {
  running: boolean
  onStart: () => void
}) {
  return (
    <Button onClick={onStart} disabled={running} size="lg">
      <Search className="size-4" />
      {running ? "Ricerca in corso…" : "Avvia ricerca"}
    </Button>
  )
}
