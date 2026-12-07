import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { useState } from "react"

import {
  AgenciesService,
  type AgencyOut,
  type CompanyRow,
  ContactsService,
} from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate } from "@/lib/dates"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import { recallText } from "./overview"

const SELECT =
  "border-input h-9 w-full rounded-md border bg-transparent px-2 text-sm"

type Values = {
  enrolled_on: string
  enrolled_how: string
  referent_contact_id: string
  last_call_on: string
  recall_every_days: string
  missions: string
}

const valuesOf = (a?: AgencyOut | null): Values => ({
  enrolled_on: a?.enrolled_on ?? "",
  enrolled_how: a?.enrolled_how ?? "",
  referent_contact_id: a?.referent_contact_id ?? "",
  last_call_on: a?.last_call_on ?? "",
  recall_every_days: String(a?.recall_every_days ?? 14),
  missions: a?.missions ?? "",
})

/** Il corpo da mandare: un campo vuoto diventa «non indicato», il richiamo ha sempre un numero di giorni. */
export function agencyBody(v: Values) {
  const days = Number.parseInt(v.recall_every_days, 10)
  return {
    enrolled_on: v.enrolled_on || null,
    enrolled_how: v.enrolled_how.trim() || null,
    referent_contact_id: v.referent_contact_id || null,
    last_call_on: v.last_call_on || null,
    recall_every_days: Number.isFinite(days) && days >= 1 ? days : 14,
    missions: v.missions.trim() || null,
  }
}

function Kv({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="min-w-0">{children}</dd>
    </>
  )
}

/** Iscrizione a un'agenzia per il lavoro (F45): quando, referente, richiamo ogni N giorni, missioni. */
export default function AgencyBox({
  row,
  profileId,
}: {
  row: CompanyRow
  profileId: string
}) {
  const queryClient = useQueryClient()
  const confirm = useConfirm()
  const { showErrorToast, showSuccessToast } = useCustomToast()
  const agency = row.agency
  const [editing, setEditing] = useState(false)
  const [values, setValues] = useState<Values>(valuesOf(agency))
  const contacts = useQuery({
    queryKey: [K.contacts, profileId, "", undefined],
    queryFn: () =>
      ContactsService.listContacts({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const referent = (contacts.data ?? []).find(
    (c) => c.id === agency?.referent_contact_id,
  )
  const done = () => {
    setEditing(false)
    queryClient.invalidateQueries({ queryKey: [K.companyOverview] })
    queryClient.invalidateQueries({ queryKey: [K.contacts] })
    queryClient.invalidateQueries({ queryKey: [K.dashboard] })
  }
  const save = useMutation({
    mutationFn: () =>
      agency
        ? AgenciesService.edit({
            path: { agency_id: agency.id },
            body: agencyBody(values),
          })
        : AgenciesService.enroll({
            path: { profile_id: profileId },
            body: { name: row.name, ...agencyBody(values) },
          }),
    onSuccess: () => {
      showSuccessToast(
        agency ? "Agenzia aggiornata" : "Iscrizione all'agenzia salvata",
      )
      done()
    },
    onError: handleError.bind(showErrorToast),
  })
  const called = useMutation({
    mutationFn: () =>
      AgenciesService.calledToday({ path: { agency_id: agency?.id ?? "" } }),
    onSuccess: (r) => {
      const next = r.data?.next_recall_on
      showSuccessToast(
        next
          ? `Chiamata segnata: la richiami il ${formatDate(next)}`
          : "Chiamata segnata",
      )
      done()
    },
    onError: handleError.bind(showErrorToast),
  })
  const leave = useMutation({
    mutationFn: () =>
      AgenciesService.leave({ path: { agency_id: agency?.id ?? "" } }),
    onSuccess: () => {
      showSuccessToast("Iscrizione tolta")
      done()
    },
    onError: handleError.bind(showErrorToast),
  })
  const set = (k: keyof Values, v: string) =>
    setValues((p) => ({ ...p, [k]: v }))
  const open = () => {
    setValues(valuesOf(agency))
    setEditing(true)
  }
  if (!agency && !editing)
    return (
      <section className="border-b p-4" aria-label="Agenzia per il lavoro">
        <p className="text-muted-foreground mb-2 text-sm">
          È un'agenzia per il lavoro a cui sei iscritto? Segna iscrizione,
          referente e quando richiamarla.
        </p>
        <Button size="sm" variant="outline" onClick={open}>
          Sono iscritto a questa agenzia
        </Button>
      </section>
    )
  return (
    <section className="border-b p-4" aria-label="Agenzia per il lavoro">
      <h3 className="mb-2 text-sm font-semibold">Agenzia per il lavoro</h3>
      {agency && !editing && (
        <>
          <dl className="grid grid-cols-[7rem_minmax(0,1fr)] gap-x-3 gap-y-1.5 text-sm">
            <Kv label="Iscrizione">
              {agency.enrolled_on || agency.enrolled_how
                ? [
                    agency.enrolled_on && formatDate(agency.enrolled_on),
                    agency.enrolled_how,
                  ]
                    .filter(Boolean)
                    .join(", ")
                : "non indicata"}
            </Kv>
            <Kv label="Referente">
              {agency.referent_contact_id ? (
                <Link
                  to="/contatti"
                  search={{ c: agency.referent_contact_id }}
                  className="underline-offset-2 hover:underline"
                >
                  {referent?.title ?? "Apri il contatto"}
                </Link>
              ) : (
                "non ancora assegnato"
              )}
            </Kv>
            <Kv label="Ultima chiamata">
              {agency.last_call_on ? formatDate(agency.last_call_on) : "mai"}
            </Kv>
            <Kv label="Richiama">
              <span className={agency.overdue ? "text-destructive" : ""}>
                {recallText(agency)}
              </span>
            </Kv>
            <Kv label="Missioni">{agency.missions || "nessuna indicata"}</Kv>
          </dl>
          <div className="mt-3 flex flex-wrap gap-2">
            <Button
              size="sm"
              variant="outline"
              disabled={called.isPending}
              onClick={() => called.mutate()}
            >
              Ho chiamato oggi
            </Button>
            <Button size="sm" variant="ghost" onClick={open}>
              Modifica
            </Button>
            <Button
              size="sm"
              variant="ghost"
              className="text-destructive"
              onClick={async () => {
                if (
                  await confirm(
                    "Togliere l'iscrizione a questa agenzia? Il richiamo non comparirà più in «Da fare».",
                  )
                )
                  leave.mutate()
              }}
            >
              Togli l'iscrizione
            </Button>
          </div>
        </>
      )}
      {editing && (
        <form
          className="grid gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            save.mutate()
          }}
        >
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-1">
              <Label htmlFor="ag-iscritto">Iscritto il</Label>
              <Input
                id="ag-iscritto"
                type="date"
                value={values.enrolled_on}
                onChange={(e) => set("enrolled_on", e.target.value)}
              />
            </div>
            <div className="grid gap-1">
              <Label htmlFor="ag-ultima">Ultima chiamata</Label>
              <Input
                id="ag-ultima"
                type="date"
                value={values.last_call_on}
                onChange={(e) => set("last_call_on", e.target.value)}
              />
            </div>
          </div>
          <div className="grid gap-1">
            <Label htmlFor="ag-come">Come ti sei iscritto</Label>
            <Input
              id="ag-come"
              value={values.enrolled_how}
              placeholder="In filiale, con il CV di novembre"
              onChange={(e) => set("enrolled_how", e.target.value)}
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-1">
              <Label htmlFor="ag-referente">Referente</Label>
              <select
                id="ag-referente"
                className={SELECT}
                value={values.referent_contact_id}
                onChange={(e) => set("referent_contact_id", e.target.value)}
              >
                <option value="">Nessuno per ora</option>
                {(contacts.data ?? []).map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.title}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid gap-1">
              <Label htmlFor="ag-giorni">Richiama ogni (giorni)</Label>
              <Input
                id="ag-giorni"
                type="number"
                min={1}
                max={365}
                value={values.recall_every_days}
                onChange={(e) => set("recall_every_days", e.target.value)}
              />
            </div>
          </div>
          <div className="grid gap-1">
            <Label htmlFor="ag-missioni">Missioni</Label>
            <Input
              id="ag-missioni"
              value={values.missions}
              placeholder="Proposte ricevute, rifiutate o accettate"
              onChange={(e) => set("missions", e.target.value)}
            />
          </div>
          <div className="flex gap-2">
            <Button type="submit" size="sm" disabled={save.isPending}>
              {agency ? "Salva l'agenzia" : "Salva l'iscrizione"}
            </Button>
            <Button
              type="button"
              size="sm"
              variant="ghost"
              onClick={() => setEditing(false)}
            >
              Annulla
            </Button>
          </div>
        </form>
      )}
    </section>
  )
}
