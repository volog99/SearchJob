// Ultima ricerca: senza ricerche il server risponde null (o un oggetto vuoto), e il riepilogo non si mostra.

export function isFinishedRun(
  run: { status?: string | null } | null | undefined,
): boolean {
  return Boolean(run?.status) && run?.status !== "in_corso"
}
