// Passo «Cosa cerchi e dove» della procedura guidata: tutto facoltativo, i vuoti diventano «nessun valore».
export function wishesBody(roles: string, zone: string | null) {
  return {
    roles_wanted: roles
      .split(",")
      .map((r) => r.trim())
      .filter(Boolean),
    zone: zone?.trim() || null,
  }
}
