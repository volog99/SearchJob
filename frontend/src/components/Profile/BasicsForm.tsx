// Dati personali e Disponibilità scritti a mano (spec 2026-11-10 §1). Il nome del profilo non si copia da
// solo (può essere «Magazziniere»): con il nome vuoto c'è il pulsante «Usa "<nome del profilo>"».
import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation } from "@tanstack/react-query"
import { type Resolver, useForm, useWatch } from "react-hook-form"

import { CvService } from "@/client"
import { Button } from "@/components/ui/button"
import { Form } from "@/components/ui/form"
import SheetDialog from "./SheetDialog"
import SheetFieldInputs from "./SheetFieldInputs"
import {
  AVAILABILITY_FIELDS,
  BASICS_FIELDS,
  basicsPayload,
  type FormValues,
  schemaFor,
  showUseProfileName,
  toFormValues,
} from "./sheetFields"
import useSheetSave from "./useSheetSave"

export default function BasicsForm({
  profileId,
  profileName,
  kind,
  sheet,
  onClose,
}: {
  profileId: string
  profileName?: string
  kind: "basics" | "disponibilita"
  sheet: { basics?: Record<string, unknown>; disponibilita?: string }
  onClose: () => void
}) {
  const basics = kind === "basics"
  const fields = basics ? BASICS_FIELDS : AVAILABILITY_FIELDS
  const initial = basics
    ? toFormValues(fields, sheet.basics ?? {})
    : { value: sheet.disponibilita ?? "" }
  const form = useForm<FormValues>({
    resolver: zodResolver(schemaFor(fields)) as Resolver<FormValues>,
    defaultValues: initial,
  })
  const name = useWatch({ control: form.control, name: "name" })
  const handlers = useSheetSave(form, onClose)
  const save = useMutation({
    mutationFn: (values: FormValues) =>
      CvService.editSection({
        path: { profile_id: profileId, section: kind },
        body: basics ? basicsPayload(values) : String(values.value ?? ""),
      }),
    ...handlers,
  })
  const error = form.formState.errors.root?.message
  return (
    <SheetDialog
      open
      onClose={onClose}
      title={basics ? "Modifica dati personali" : "Modifica disponibilità"}
    >
      <Form {...form}>
        <form
          className="flex flex-col gap-4"
          onSubmit={form.handleSubmit((v) => save.mutate(v))}
          data-testid={`modulo-${kind}`}
        >
          {basics &&
            profileName &&
            showUseProfileName(String(name ?? ""), profileName) && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="self-start"
                onClick={() =>
                  form.setValue("name", profileName, { shouldDirty: true })
                }
              >
                Usa "{profileName}"
              </Button>
            )}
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
          <div className="flex gap-2">
            <Button type="submit" disabled={save.isPending}>
              Salva
            </Button>
            <Button type="button" variant="outline" onClick={onClose}>
              Annulla
            </Button>
          </div>
        </form>
      </Form>
    </SheetDialog>
  )
}
