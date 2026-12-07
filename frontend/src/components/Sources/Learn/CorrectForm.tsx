// «Correggi a mano»: solo i selettori (e, con conferma, la pagina di accesso). L'indirizzo di partenza non si cambia
// e l'AI non c'entra: il backend rifà l'anteprima con le stesse pagine.
import { useState } from "react"

import type { LearnCorrectIn } from "@/client"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { fullAddress, questionKind, type RecipeView } from "./learnState"
import type { Learning } from "./useSiteLearning"

const FIELDS: [string, string][] = [
  ["title", "Dove sta il titolo"],
  ["url", "Dove sta il link all'annuncio"],
  ["company", "Dove sta l'azienda"],
  ["location", "Dove sta il luogo"],
  ["date", "Dove sta la data"],
]

/** Solo ciò che è cambiato: non si rimanda tutto. */
export function diffCorrection(
  recipe: RecipeView,
  values: Record<string, string>,
  loginUrl: string,
  currentLogin: string,
): LearnCorrectIn {
  const out: LearnCorrectIn = {}
  const t = (k: string) => (values[k] ?? "").trim()
  if (t("list_item") && t("list_item") !== (recipe.list_item ?? ""))
    out.list_item = t("list_item")
  const fields: Record<string, { css: string; attr?: string }> = {}
  for (const [key] of FIELDS) {
    const was = recipe.fields?.[key]
    if (t(key) && t(key) !== (was?.css ?? ""))
      fields[key] = { css: t(key), attr: (was?.attr ?? "text") as string }
  }
  if (Object.keys(fields).length) out.fields = fields
  if (
    t("pagination_next") &&
    t("pagination_next") !== (recipe.pagination?.next ?? "")
  )
    out.pagination_next = t("pagination_next")
  if (t("logged_in") && t("logged_in") !== (recipe.login?.logged_in ?? ""))
    out.logged_in = t("logged_in")
  if (loginUrl.trim() && loginUrl.trim() !== currentLogin)
    out.login_url = loginUrl.trim()
  return out
}

export default function CorrectForm({
  recipe,
  learning,
  onClose,
}: {
  recipe: RecipeView
  learning: Learning
  onClose: () => void
}) {
  const initial: Record<string, string> = {
    list_item: recipe.list_item ?? "",
    pagination_next: recipe.pagination?.next ?? "",
    logged_in: recipe.login?.logged_in ?? "",
    ...Object.fromEntries(
      FIELDS.map(([k]) => [k, recipe.fields?.[k]?.css ?? ""]),
    ),
  }
  const [values, setValues] = useState(initial)
  const currentLogin = recipe.login?.url ?? ""
  const [loginUrl, setLoginUrl] = useState(currentLogin)
  const change = diffCorrection(recipe, values, loginUrl, currentLogin)
  const empty = Object.keys(change).length === 0
  // l'indirizzo che il backend ha chiesto di confermare: si conferma solo se è quello scritto ora nel campo
  const asked =
    questionKind(learning.error) === "domain" ? fullAddress(learning.error) : ""
  const otherSite = asked !== "" && asked === loginUrl.trim()
  const send = async (confirm: boolean) => {
    const body: LearnCorrectIn = confirm
      ? { ...change, confirm_login: true, confirm_login_url: asked }
      : change
    if (await learning.correct(body)) onClose()
  }
  const field = (id: string, label: string) => (
    <div className="flex flex-col gap-1" key={id}>
      <Label htmlFor={`corr-${id}`} className="text-xs">
        {label}
      </Label>
      <Input
        id={`corr-${id}`}
        className="h-8 font-mono text-xs"
        value={values[id] ?? ""}
        onChange={(e) => setValues({ ...values, [id]: e.target.value })}
      />
    </div>
  )
  return (
    <form
      className="flex flex-col gap-3 rounded-md border p-3"
      aria-label="Correggi a mano"
      onSubmit={(e) => {
        e.preventDefault()
        if (!empty) send(false)
      }}
    >
      <p
        role="note"
        className="rounded-md bg-warning-soft p-2 text-sm"
        data-testid="avviso-esperto"
      >
        <strong>Da esperto.</strong> Qui si scrivono selettori CSS. Se non sai
        che cosa sono, non toccare nulla: usa «Rivedi da capo» o «Riprova», che
        rileggono il sito da soli. Un selettore sbagliato fa leggere annunci
        sbagliati o nessuno.
      </p>
      <p className="text-sm text-muted-foreground">
        Correggi dove sta ogni dato nella pagina (selettori CSS). L'indirizzo di
        partenza non cambia e l'AI non viene usata: rifaccio l'anteprima con le
        stesse pagine.
      </p>
      <div className="grid gap-2 sm:grid-cols-2">
        {field("list_item", "Dove sta ogni annuncio")}
        {FIELDS.map(([k, label]) => field(k, label))}
        {field("pagination_next", "Dove sta «pagina successiva»")}
        {recipe.login && field("logged_in", "Cosa compare dopo l'accesso")}
      </div>
      {recipe.login && (
        <div className="flex flex-col gap-1">
          <Label htmlFor="corr-login" className="text-xs">
            Pagina di accesso
          </Label>
          <Input
            id="corr-login"
            className="h-8 font-mono text-xs"
            value={loginUrl}
            onChange={(e) => {
              setLoginUrl(e.target.value)
              learning.clearError() // la domanda era per l'indirizzo di prima
            }}
          />
        </div>
      )}
      {otherSite && (
        <div
          role="alert"
          className="flex flex-col gap-2 rounded-md bg-warning-soft p-2 text-sm"
        >
          <span>La pagina di accesso non è sul sito della fonte.</span>
          <span className="font-mono text-xs break-all">{asked}</span>
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={learning.busy}
            onClick={() => send(true)}
          >
            Sì, usa questo indirizzo
          </Button>
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="sm" disabled={empty || learning.busy}>
          Applica la correzione
        </Button>
        <Button type="button" size="sm" variant="outline" onClick={onClose}>
          Chiudi senza cambiare
        </Button>
      </div>
    </form>
  )
}
