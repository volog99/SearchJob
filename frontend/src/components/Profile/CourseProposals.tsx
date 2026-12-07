// «Corsi per te» (spec funzioni utili §2.8): proposte per le competenze che mancano, filtri di spesa e giro
// settimanale (spento di serie).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { CoursesService, type Preferences, ProfileDataService } from "@/client"
import Box from "@/components/Box/Box"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import useCustomToast from "@/hooks/useCustomToast"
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
    onError: handleError.bind(showErrorToast),
  })
  const save = useMutation({
    mutationFn: async (change: Partial<Preferences>) => {
      const { data } = await ProfileDataService.dataGetPreferences({ path })
      await ProfileDataService.dataPutPreferences({
        path,
        body: { ...(data as Preferences), ...change },
      })
    },
    onSuccess: () => find.reset(),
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
  const message = saved.isError ? errorText(saved.error) : out?.notice
  return (
    <Box id="profilo-corsi" title="Corsi per te" tint="none">
      <div
        data-testid="corsi-proposti"
        className="flex flex-col gap-3 p-4 text-sm"
      >
        <Button
          size="sm"
          className="self-start"
          disabled={find.isPending}
          onClick={() => find.mutate()}
        >
          {find.isPending ? "Cerco…" : "Proponi corsi"}
        </Button>
        {message && <p className="text-muted-foreground">{message}</p>}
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
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={p.courses_free_only ?? false}
                onChange={(e) =>
                  save.mutate({ courses_free_only: e.target.checked })
                }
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
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={p.courses_weekly ?? false}
                onChange={(e) =>
                  save.mutate({ courses_weekly: e.target.checked })
                }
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
