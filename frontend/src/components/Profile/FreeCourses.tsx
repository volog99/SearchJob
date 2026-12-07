// «Cerca corsi» per una lacuna (spec Corsi gratuiti §2, §3; funzioni utili §2.8): ricerca web solo al clic.
import { useMutation } from "@tanstack/react-query"
import { useState } from "react"

import { type CoursesOut, CoursesService } from "@/client"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"
import CourseList, { CourseLinks } from "./CourseList"

export default function FreeCourses({
  profileId,
  gap,
}: {
  profileId: string
  gap: string
}) {
  const { showErrorToast } = useCustomToast()
  const [out, setOut] = useState<CoursesOut | null>(null)
  const find = useMutation({
    mutationFn: () =>
      CoursesService.searchCourses({
        path: { profile_id: profileId },
        body: { gap },
      }).then((r) => r.data),
    onSuccess: setOut,
    onError: handleError.bind(showErrorToast),
  })
  if (!out)
    return (
      <Button
        size="sm"
        variant="outline"
        onClick={() => find.mutate()}
        disabled={find.isPending}
      >
        {find.isPending ? "Cerco…" : "Cerca corsi"}
      </Button>
    )
  return (
    <div className="flex flex-col gap-2" data-testid={`corsi-${gap}`}>
      {out.notice && (
        <p className="text-xs text-muted-foreground">{out.notice}</p>
      )}
      <CourseList
        profileId={profileId}
        items={out.items}
        summaryTokens={out.summary_tokens ?? 0}
      />
      <CourseLinks links={out.links ?? []} />
    </div>
  )
}
