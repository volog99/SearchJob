// Passaggio animato (View Transition) solo quando cambia la pagina. Mentre dura, il browser non consegna i clic:
// scegliere un annuncio o un filtro cambia solo i parametri dell'URL e non deve animare nulla.
export const pageTransition = {
  types: ({ pathChanged }: { pathChanged: boolean }): string[] | false =>
    pathChanged ? ["pagina"] : false,
}
