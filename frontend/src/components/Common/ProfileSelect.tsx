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

/** Selettore del profilo in fondo alla barra laterale (con la barra a icone resta il solo tondino con le iniziali):
 * il nome lungo si tronca, intero nel `title`. */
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
    <label className="relative flex min-w-0 items-center text-sm">
      <span
        aria-hidden="true"
        className="pointer-events-none absolute left-1 flex size-6 items-center justify-center rounded-md bg-primary-soft text-[12px] font-semibold text-foreground group-data-[collapsible=icon]:left-1"
      >
        {initials(label(active))}
      </span>
      <select
        aria-label="Profilo attivo"
        title={label(active)}
        className="h-8 w-full min-w-0 cursor-pointer appearance-none truncate rounded-md border border-transparent bg-transparent pr-2 pl-9 font-medium text-foreground transition-colors hover:bg-surface-2 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none touch:h-10 group-data-[collapsible=icon]:w-8 group-data-[collapsible=icon]:px-0 group-data-[collapsible=icon]:text-transparent"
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
