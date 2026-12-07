// «Corsi per te» (spec funzioni utili §2.8): proposte per le competenze che mancano, filtri di spesa e giro
// settimanale (spento di serie).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { CoursesService, type Preferences, ProfileDataService } from "@/client"
import Box from "@/components/Box/Box"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import useCustomToast from "@/hooks/useCustomToast"
import { formatTime } from "@/hooks/useSaveStatus"
import { errorText } from "@/lib/errorText"
import { profileKey } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import CourseList, { CourseLinks } from "./CourseList"
import { parseBudget } from "./courseText"

export default function CourseProposals({ profileId }: { profileId: string }) {
  const path = { profile_id: profileId }
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const prefs = useQuery({
    queryKey: profileKey(profileId, "preferences"),
    queryFn: () =>
      ProfileDataService.dataGetPreferences({ path }).then((r) => r.data),
  })
  const key = profileKey(profileId, "course-suggestions")
  const saved = useQuery({
    queryKey: key,
    queryFn: () =>
      CoursesService.savedSuggestions({ path }).then((r) => r.data),
    meta: { errorToast: false },
  })
  const find = useMutation({
    mutationFn: () =>
      CoursesService.suggestCourses({ path }).then((r) => r.data),
    onSuccess: (data) => queryClient.setQueryData(key, data),
    meta: { errorToast: false }, // l'errore sta nel riquadro, con «Riprova»
  })
  const [budgetSaved, setBudgetSaved] = useState<Date | null>(null)
  const save = useMutation({
    mutationFn: async (change: Partial<Preferences>) => {
      const { data } = await ProfileDataService.dataGetPreferences({ path })
      await ProfileDataService.dataPutPreferences({
        path,
        body: { ...(data as Preferences), ...change },
      })
    },
    onSuccess: (_, change) => {
      find.reset()
      if ("courses_budget_eur" in change) setBudgetSaved(new Date())
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      queryClient.invalidateQueries({
        queryKey: profileKey(profileId, "preferences"),
      })
      queryClient.invalidateQueries({ queryKey: key })
    },
  })
  const out = saved.data
  const p = prefs.data
  const failure = find.error ?? saved.error
  return (
    <Box
      id="profilo-corsi"
      title="Corsi per te"
      tint="none"
      actions={
        <Button
          size="sm"
          variant="outline"
          disabled={find.isPending}
          onClick={() => find.mutate()}
        >
          {find.isPending ? "Cerco…" : "Proponi corsi"}
        </Button>
      }
    >
      <div
        data-testid="corsi-proposti"
        className="flex flex-col gap-3 p-4 text-sm"
      >
        {!out?.items?.length && !out?.notice && !failure && (
          <p className="text-muted-foreground">
            «Proponi corsi» cerca sul web corsi per le 5 competenze più
            richieste negli annunci che ancora non hai.
          </p>
        )}
        <div aria-live="polite">
          {failure ? (
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-destructive">{errorText(failure)}</p>
              <Button
                size="sm"
                variant="outline"
                onClick={() => (find.error ? find.mutate() : saved.refetch())}
              >
                Riprova
              </Button>
            </div>
          ) : (
            out?.notice && <p className="text-muted-foreground">{out.notice}</p>
          )}
        </div>
        {!!out?.items?.length && (
          <CourseList
            profileId={profileId}
            items={out.items}
            summaryTokens={out.summary_tokens ?? 0}
          />
        )}
        <CourseLinks links={out?.links ?? []} />
        {p && (
          <fieldset
            className="flex flex-wrap items-center gap-x-4 gap-y-2 border-t pt-3"
            disabled={save.isPending}
          >
            <legend className="sr-only">Preferenze dei corsi</legend>
            <label className="flex items-center gap-2" htmlFor="corsi-gratuiti">
              <Switch
                id="corsi-gratuiti"
                checked={p.courses_free_only ?? false}
                onCheckedChange={(on) => save.mutate({ courses_free_only: on })}
              />
              Solo corsi gratuiti
            </label>
            <label className="flex items-center gap-2" htmlFor="corsi-tetto">
              Spesa massima (€)
              <Input
                id="corsi-tetto"
                key={String(p.courses_budget_eur ?? "")}
                className="w-28"
                inputMode="decimal"
                placeholder="nessun tetto"
                defaultValue={p.courses_budget_eur ?? ""}
                onBlur={(e) => {
                  const value = parseBudget(e.target.value)
                  if (value === undefined)
                    showErrorToast("Scrivi la spesa massima in cifre")
                  else if (value !== (p.courses_budget_eur ?? null))
                    save.mutate({ courses_budget_eur: value })
                }}
              />
            </label>
            <span className="text-muted-foreground text-xs" aria-live="polite">
              {budgetSaved && `Salvato alle ${formatTime(budgetSaved)}`}
            </span>
            <label
              className="flex items-center gap-2"
              htmlFor="corsi-settimanali"
            >
              <Switch
                id="corsi-settimanali"
                checked={p.courses_weekly ?? false}
                onCheckedChange={(on) => save.mutate({ courses_weekly: on })}
              />
              Proponi corsi ogni settimana
            </label>
          </fieldset>
        )}
        <p className="text-muted-foreground text-xs">
          Alla ricerca web vanno solo la competenza e la regione.
        </p>
      </div>
    </Box>
  )
}
