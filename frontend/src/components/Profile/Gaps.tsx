import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { JobsService, ProfileDataService, type Suggestion } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useCustomToast from "@/hooks/useCustomToast"
import { profileKey } from "@/lib/queryKeys"
import { handleError } from "@/utils"
import CourseProposals from "./CourseProposals"
import FreeCourses from "./FreeCourses"
import SkillDemand from "./SkillDemand"

type Prefs = Record<string, unknown>

function applyChange(prefs: Prefs, change: Prefs): Prefs {
  const next = { ...prefs }
  for (const [key, value] of Object.entries(change)) {
    if (key.endsWith("_add")) {
      const list = key.replace(/_add$/, "")
      next[list] = [...((prefs[list] as string[] | undefined) ?? []), value]
    } else next[key] = value
  }
  return next
}

/** `tipsOnly`: solo i consigli sulle preferenze (le lacune stanno in Suggerimenti, `Improvements.tsx`). */
export default function Gaps({
  profileId,
  tipsOnly = false,
}: {
  profileId: string
  tipsOnly?: boolean
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [hidden, setHidden] = useState<string[]>([])
  const gaps = useQuery({
    queryKey: profileKey(profileId, "gaps"),
    queryFn: () =>
      JobsService.getGaps({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const suggestions = useQuery({
    queryKey: profileKey(profileId, "suggestions"),
    queryFn: () =>
      JobsService.getSuggestions({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const apply = useMutation({
    mutationFn: async (s: Suggestion) => {
      const path = { profile_id: profileId }
      const { data } = await ProfileDataService.dataGetPreferences({ path })
      await ProfileDataService.dataPutPreferences({
        path,
        body: applyChange(data as Prefs, s.change as Prefs),
      })
    },
    onSuccess: () => showSuccessToast("Preferenze aggiornate"),
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      for (const part of ["suggestions", "preferences", "gaps"])
        queryClient.invalidateQueries({ queryKey: profileKey(profileId, part) })
    },
  })
  const tips = (suggestions.data ?? []).filter(
    (s) => !hidden.includes(s.message),
  )
  const shownGaps = tipsOnly ? [] : (gaps.data ?? [])
  const demand = (
    <>
      <SkillDemand profileId={profileId} />
      <CourseProposals profileId={profileId} />
    </>
  )
  if (!shownGaps.length && !tips.length) return demand
  const card = (
    <Card data-testid={tipsOnly ? "consigli-preferenze" : "lacune"}>
      <CardHeader>
        <CardTitle>
          {tipsOnly
            ? "Preferenze da aggiustare"
            : "Competenze richieste spesso"}
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4 text-sm">
        {shownGaps.map((g) => (
          <div key={g.skill}>
            <p>
              <b>{g.skill}</b> · richiesta in {g.count} annunci che non hai
              nella scheda
            </p>
            <ul className="ml-4 list-disc">
              {g.courses.map((c) => (
                <li key={c.url}>
                  <a
                    className="text-primary underline"
                    href={c.url}
                    target="_blank"
                    rel="noreferrer"
                  >
                    {c.name}
                  </a>
                </li>
              ))}
            </ul>
            <div className="mt-2">
              <FreeCourses profileId={profileId} gap={g.skill} />
            </div>
          </div>
        ))}
        {tips.map((s) => (
          <div key={s.message} className="flex flex-wrap items-center gap-2">
            <span className="flex-1">{s.message}</span>
            <Button
              disabled={apply.isPending}
              size="sm"
              onClick={() => apply.mutate(s)}
            >
              Applica
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => setHidden([...hidden, s.message])}
            >
              Ignora
            </Button>
          </div>
        ))}
      </CardContent>
    </Card>
  )
  return (
    <>
      {demand}
      {card}
    </>
  )
}
