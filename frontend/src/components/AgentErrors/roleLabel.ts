export type RoleName = { role: string; label: string }

/** Il nome del ruolo per l'utente, mai la chiave (`valutatore_lotto`). */
export const roleLabel = (key: string, roles: RoleName[] = []): string =>
  roles.find((r) => r.role === key)?.label ??
  (key === "sconosciuto" ? "Ruolo sconosciuto" : key.replaceAll("_", " "))
