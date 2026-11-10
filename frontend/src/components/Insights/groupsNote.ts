// «Inviate» conta tutte le candidature inviate; i gruppi solo quelle che si possono già valutare.
import { plural } from "@/lib/italian"

/** Spiegazione quando i gruppi sommano meno delle inviate; null se i conti tornano. */
export function groupsNote(
  sent: number,
  groups: { n: number }[],
): string | null {
  const counted = groups.reduce((sum, g) => sum + g.n, 0)
  if (counted >= sent) return null
  return (
    `Qui contano ${plural(counted, "candidatura", "candidature")} su ` +
    `${plural(sent, "inviata", "inviate")}: solo quelle nate da un annuncio che hanno già ` +
    "una risposta o aspettano da più di 30 giorni. Le altre si aggiungono più avanti."
  )
}
