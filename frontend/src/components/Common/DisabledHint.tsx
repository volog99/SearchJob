/** Testo breve accanto a un pulsante spento: cosa fare per attivarlo. Il pulsante lo richiama con `aria-describedby`. */
export default function DisabledHint({
  id,
  reason,
}: {
  id: string
  reason: string | null
}) {
  if (!reason) return null
  return (
    <p id={id} className="text-xs text-muted-foreground">
      {reason}
    </p>
  )
}
