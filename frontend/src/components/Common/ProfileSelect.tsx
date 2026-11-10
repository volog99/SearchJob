type Option = { id?: string | null; name?: string | null }

const NO_NAME = "Profilo senza nome"
const label = (p?: Option) => p?.name?.trim() || NO_NAME

/** Selettore del profilo nella barra in alto: il nome lungo si tronca, intero nel `title`. */
export function ProfileSelect({
  profiles,
  activeId,
  onChange,
}: {
  profiles: Option[]
  activeId: string
  onChange: (value: string) => void
}) {
  const active = profiles.find((p) => p.id === activeId)
  return (
    <label className="ml-auto flex min-w-0 items-center gap-2 text-sm">
      <span className="hidden shrink-0 text-muted-foreground sm:inline">
        Profilo
      </span>
      <select
        aria-label="Profilo attivo"
        title={label(active)}
        className="h-9 w-full min-w-0 max-w-64 truncate rounded-md border bg-background px-2 touch:h-10"
        value={activeId}
        onChange={(e) => onChange(e.target.value)}
      >
        {profiles.map((p) => (
          <option key={p.id} value={p.id ?? ""}>
            {label(p)}
          </option>
        ))}
        <option value="__new__">+ Nuovo profilo…</option>
      </select>
    </label>
  )
}
