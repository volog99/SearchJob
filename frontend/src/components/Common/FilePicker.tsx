// Selettore di file sobrio (piano M7): input nativo nascosto ma leggibile dalle tecnologie assistive
// (etichetta e id restano), pulsante secondario «Scegli file» e nome del file accanto.
import { useRef, useState } from "react"

import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"

export default function FilePicker({
  id,
  label,
  accept,
  onFile,
  disabled = false,
  className,
}: {
  id?: string
  label?: string // aria-label dell'input quando non c'è una <Label htmlFor>
  accept?: string
  onFile: (file: File) => void
  disabled?: boolean
  className?: string
}) {
  const input = useRef<HTMLInputElement>(null)
  const [name, setName] = useState<string>()
  return (
    <div className={cn("flex min-w-0 items-center gap-2", className)}>
      <input
        ref={input}
        id={id}
        type="file"
        accept={accept}
        aria-label={label}
        className="sr-only"
        tabIndex={-1}
        disabled={disabled}
        onChange={(e) => {
          const file = e.target.files?.[0]
          if (!file) return
          setName(file.name)
          onFile(file)
          e.target.value = "" // lo stesso file può essere scelto di nuovo
        }}
      />
      <Button
        type="button"
        variant="secondary"
        size="sm"
        disabled={disabled}
        onClick={() => input.current?.click()}
      >
        Scegli file
      </Button>
      <span
        className="min-w-0 truncate text-[13px] text-muted-foreground"
        title={name}
      >
        {name ?? "Nessun file scelto"}
      </span>
    </div>
  )
}
