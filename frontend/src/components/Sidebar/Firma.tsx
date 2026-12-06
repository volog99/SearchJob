// Firma discreta in fondo alla barra laterale (richiesta del capo, 06/12/2026): testo terziario, letto dagli screen reader.
export function Firma() {
  return (
    <p className="text-muted-foreground px-2.5 pt-1 pb-1 text-xs group-data-[collapsible=icon]:sr-only">
      SearchJob · di Volodymyr Ryzhuk
    </p>
  )
}
