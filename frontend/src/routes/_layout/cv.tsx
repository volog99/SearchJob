// Studio «Crea CV» (spec Fase 11 §D): editor a sinistra, anteprima al centro, filtri online (ATS) a destra.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useEffect, useState } from "react"

import { CvService } from "@/client"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import AtsPanel from "@/components/CvStudio/AtsPanel"
import CvPreview from "@/components/CvStudio/CvPreview"
import EnrichDialog from "@/components/CvStudio/EnrichDialog"
import StudioEditor, {
  type Draft,
  type Settings,
} from "@/components/CvStudio/StudioEditor"
import type { AtsPdf } from "@/components/Profile/CvAtsCheck"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useActiveProfile from "@/hooks/useActiveProfile"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

export const Route = createFileRoute("/_layout/cv")({
  component: CvStudioPage,
  head: () => ({ meta: [{ title: "Crea CV - SearchJob" }] }),
})

type Style = "ats" | "moderno" | "europass"
type Sheet = Record<string, unknown> & Partial<Draft>

function Studio({ profileId, sheet }: { profileId: string; sheet: Sheet }) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const saved = useQuery({
    queryKey: ["profile", profileId, "cv-settings"],
    queryFn: () =>
      CvService.readSettings({ path: { profile_id: profileId } }).then(
        (r) => r.data as Settings,
      ),
  })
  const [draft, setDraft] = useState<Draft>({
    basics: sheet.basics ?? {},
    work: sheet.work ?? [],
  })
  const [settings, setSettings] = useState<Settings | null>(null)
  const [dirty, setDirty] = useState(false)
  const [style, setStyle] = useState<Style>("ats")
  const [pdfCheck, setPdfCheck] = useState<AtsPdf>()
  useEffect(() => {
    if (saved.data && !settings) setSettings(saved.data)
  }, [saved.data, settings])
  const save = async () => {
    if (!dirty || !settings) return
    const path = { profile_id: profileId }
    await CvService.editSection({
      path: { ...path, section: "basics" },
      body: {
        label: draft.basics.label ?? null,
        summary: draft.basics.summary ?? null,
      },
    })
    await CvService.editSection({
      path: { ...path, section: "work" },
      body: draft.work,
    })
    await CvService.saveSettings({
      path,
      body: {
        ...settings,
        highlight: settings.highlight.filter((h) => h.trim()),
      },
    })
    setDirty(false)
    await queryClient.invalidateQueries({ queryKey: ["profiles"] })
  }
  const saving = useMutation({
    mutationFn: save,
    onSuccess: () => showSuccessToast("Modifiche salvate nella scheda"),
    onError: handleError.bind(showErrorToast),
  })
  const generate = useMutation({
    mutationFn: async () => {
      await save()
      return CvService.createCv({
        path: { profile_id: profileId },
        body: { style, lang: "it" },
      }).then((r) => r.data)
    },
    onSuccess: (cv) => {
      setPdfCheck((cv.report as { ats_pdf?: AtsPdf }).ats_pdf)
      showSuccessToast("CV generato: lo trovi nell'archivio, in «CV generati»")
      queryClient.invalidateQueries({ queryKey: ["profile", profileId] })
    },
    onError: handleError.bind(showErrorToast),
  })
  const know = useMutation({
    mutationFn: (name: string) =>
      CvService.knownSkill({ path: { profile_id: profileId }, body: { name } }),
    onSuccess: (_r, name) => {
      showSuccessToast(
        `«${name}» aggiunta alle competenze: al colloquio preparati a dimostrarla`,
      )
      queryClient.invalidateQueries({ queryKey: ["profiles"] })
    },
    onError: handleError.bind(showErrorToast),
  })
  const photo = useMutation({
    mutationFn: (file: File) =>
      CvService.uploadPhoto({
        path: { profile_id: profileId },
        body: { file },
      }).then((r) => r.data as Settings),
    onSuccess: (s) => setSettings((cur) => ({ ...(cur ?? s), ...s })),
    onError: handleError.bind(showErrorToast),
  })
  if (!settings) return <PageLoading />
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Crea CV</h1>
          <p className="text-muted-foreground">
            Modifica, guarda l'anteprima e controlla come lo leggono i filtri
            online.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="studio-modello" className="sr-only">
            Modello
          </label>
          <select
            id="studio-modello"
            className="h-11 rounded-md border bg-background px-2 text-sm"
            value={style}
            onChange={(e) => setStyle(e.target.value as Style)}
          >
            <option value="ats">Modello: ATS essenziale</option>
            <option value="moderno">Modello: Moderno</option>
            <option value="europass">
              Modello: Europass (meno adatto ai filtri)
            </option>
          </select>
          <Button
            variant="outline"
            disabled={!dirty || saving.isPending}
            onClick={() => saving.mutate()}
          >
            {dirty ? "Salva modifiche" : "Salvato"}
          </Button>
          <Button
            disabled={generate.isPending}
            onClick={() => generate.mutate()}
          >
            {generate.isPending ? "Genero…" : "Genera PDF e DOCX"}
          </Button>
        </div>
      </div>
      <div className="grid items-start gap-4 lg:grid-cols-[5fr_6fr_4fr]">
        <Card>
          <CardHeader>
            <CardTitle>Contenuto</CardTitle>
          </CardHeader>
          <CardContent>
            <StudioEditor
              draft={draft}
              settings={settings}
              onDraft={(d) => {
                setDraft(d)
                setDirty(true)
              }}
              onSettings={(s) => {
                setSettings(s)
                setDirty(true)
              }}
              onPhoto={(file) => photo.mutate(file)}
            />
            <div className="mt-4">
              <EnrichDialog
                profileId={profileId}
                beforeStart={save}
                onAccepted={(p) => {
                  const work = ((p.sheet ?? {}) as Sheet).work ?? []
                  setDraft((d) => ({ ...d, work }))
                  queryClient.invalidateQueries({ queryKey: ["profiles"] })
                }}
              />
            </div>
          </CardContent>
        </Card>
        <CvPreview
          profileId={profileId}
          style={style}
          sheet={{ ...sheet, ...draft }}
          settings={settings}
        />
        <AtsPanel
          profileId={profileId}
          beforeCheck={save}
          pdfCheck={pdfCheck}
          onKnow={(name) => know.mutate(name)}
        />
      </div>
    </div>
  )
}

function CvStudioPage() {
  const { active, isLoading, isError } = useActiveProfile()
  if (isLoading) return <PageLoading />
  if (!active) return <NoProfile error={isError} />
  return (
    <Studio
      key={active.id}
      profileId={active.id ?? ""}
      sheet={(active.sheet ?? {}) as Sheet}
    />
  )
}
