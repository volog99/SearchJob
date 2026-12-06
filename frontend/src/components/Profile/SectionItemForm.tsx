// Adattato da Resume-Matcher/apps/frontend/components/builder/forms/generic-item-form.tsx (Apache-2.0):
// aggiunta, modifica ed eliminazione di una voce di un elenco della scheda (spec 2026-11-10 §1).
// `before` è la voce come la vede l'utente: se nel frattempo è cambiata il server risponde 409.
import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { type Resolver, useForm } from "react-hook-form"
import { toast } from "sonner"

import { ProfilesService } from "@/client"
import { useConfirm } from "@/components/Common/ConfirmProvider"
import { Button } from "@/components/ui/button"
import { Form } from "@/components/ui/form"
import { errorText } from "@/lib/errorText"
import { PROFILES_KEY } from "@/lib/queryKeys"
import { clearLastEdit, setLastEdit } from "./lastEdit"
import SheetDialog from "./SheetDialog"
import SheetFieldInputs from "./SheetFieldInputs"
import {
  FIELDS,
  type FormValues,
  ITEM_NAME,
  isEmptyItem,
  itemBefore,
  type ListSection,
  schemaFor,
  toFormValues,
  toPayload,
  undoItemPlan,
} from "./sheetFields"
import useSheetSave from "./useSheetSave"

type Item = Record<string, unknown>

export default function SectionItemForm({
  profileId,
  section,
  index,
  item,
  onClose,
}: {
  profileId: string
  section: ListSection
  index?: number
  item?: Item
  onClose: () => void
}) {
  const fields = FIELDS[section]
  const initial = toFormValues(fields, item ?? {})
  const form = useForm<FormValues>({
    resolver: zodResolver(schemaFor(fields)) as Resolver<FormValues>,
    defaultValues: initial,
  })
  const queryClient = useQueryClient()
  const undoEdit = (response: unknown) => {
    if (index === undefined || item === undefined) return null
    // la mutazione restituisce la risposta intera del client: la scheda salvata sta in `data`
    const saved = (response as { data?: unknown } | null)?.data
    const run = async () => {
      try {
        // la scheda di adesso: se la voce è cambiata dopo il salvataggio non si scrive niente alla cieca
        const now = (
          await ProfilesService.readProfile({ path: { profile_id: profileId } })
        ).data.sheet
        const list = undoItemPlan(section, index, item, saved, now)
        if (!list) {
          toast.error(
            "La voce è cambiata nel frattempo: riaprila e correggila a mano.",
          )
          return
        }
        // la voce di adesso fa da `before`: il server rifiuta (409) se nel frattempo è cambiata
        const current = (now as Record<string, Item[]>)[section][index]
        await ProfilesService.restoreItem({
          path: { profile_id: profileId, section, index },
          body: { before: itemBefore(current), value: item },
        })
        await queryClient.invalidateQueries({ queryKey: PROFILES_KEY })
        clearLastEdit()
        toast.success("Voce riportata com'era")
      } catch (err) {
        toast.error(errorText(err, "Non riesco ad annullare"))
      }
    }
    // la riga «Ultima modifica · Annulla» del Profilo resta finché non si cambia altro
    setLastEdit({ at: new Date(), label: ITEM_NAME[section], undo: run })
    return run
  }
  const handlers = useSheetSave(form, onClose)
  const editHandlers = useSheetSave(form, onClose, undoEdit)
  const confirm = useConfirm()
  const editing = index !== undefined && item !== undefined
  const path = { profile_id: profileId, section }
  const save = useMutation({
    mutationFn: (value: Item) =>
      editing
        ? ProfilesService.updateItem({
            path: { ...path, index },
            body: { before: itemBefore(item), value },
          })
        : ProfilesService.addItem({ path, body: { value } }),
    ...(editing ? editHandlers : handlers),
  })
  const remove = useMutation({
    mutationFn: () =>
      ProfilesService.removeItem({
        path: { ...path, index: index ?? 0 },
        body: { before: itemBefore(item ?? {}) },
      }),
    ...handlers,
  })
  const submit = form.handleSubmit((values) => {
    const value = toPayload(fields, values)
    if (isEmptyItem(value))
      form.setError("root", { message: "Scrivi almeno un campo" })
    else save.mutate(value)
  })
  const busy = save.isPending || remove.isPending
  const error = form.formState.errors.root?.message
  return (
    <SheetDialog
      open
      onClose={onClose}
      title={`${editing ? "Modifica" : "Aggiungi"} ${ITEM_NAME[section]}`}
    >
      <Form {...form}>
        <form
          className="flex flex-col gap-4"
          onSubmit={submit}
          data-testid={`modulo-${section}`}
        >
          <SheetFieldInputs
            control={form.control}
            fields={fields}
            initial={initial}
          />
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <Button type="submit" disabled={busy}>
              Salva
            </Button>
            <Button type="button" variant="outline" onClick={onClose}>
              Annulla
            </Button>
            {editing && (
              <Button
                type="button"
                variant="ghost"
                className="text-destructive sm:ml-auto"
                disabled={busy}
                onClick={async () =>
                  (await confirm({
                    title: "Eliminare questa voce dalla scheda?",
                    confirmLabel: "Elimina",
                  })) && remove.mutate()
                }
              >
                Elimina questa voce
              </Button>
            )}
          </div>
        </form>
      </Form>
    </SheetDialog>
  )
}
