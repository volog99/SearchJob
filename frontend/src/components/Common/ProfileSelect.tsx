import {
  profileLabel as label,
  MANAGE,
} from "@/components/Common/profileManage"

type Option = { id?: string | null; name?: string | null }

/** «Mario Finti» → «MF»; un nome vuoto → «?» (nessun campo è obbligatorio). */
const initials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() ?? "")
    .join("") || "?"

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
      <span
        aria-hidden="true"
        className="hidden size-7 shrink-0 items-center justify-center rounded-md bg-primary-soft text-xs font-medium text-primary sm:flex"
      >
        {initials(label(active))}
      </span>
      <select
        aria-label="Profilo attivo"
        title={label(active)}
        className="h-9 w-full min-w-0 max-w-64 truncate rounded-md border bg-surface-2 px-2 text-foreground transition-colors hover:border-border-strong touch:h-10"
        value={activeId}
        onChange={(e) => onChange(e.target.value)}
      >
        {profiles.map((p) => (
          <option key={p.id} value={p.id ?? ""}>
            {label(p)}
          </option>
        ))}
        <option value={MANAGE}>Gestisci profili…</option>
      </select>
    </label>
  )
}
