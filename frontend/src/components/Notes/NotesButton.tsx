import { NotebookPen } from "lucide-react"

import { Button } from "@/components/ui/button"

/** Icona «Appunti» nell'intestazione, accanto alle notifiche. */
export default function NotesButton({
  open,
  onToggle,
}: {
  open: boolean
  onToggle: () => void
}) {
  return (
    <Button
      variant="ghost"
      size="icon"
      aria-label="Appunti"
      aria-pressed={open}
      onClick={onToggle}
    >
      <NotebookPen className="size-5" />
    </Button>
  )
}
