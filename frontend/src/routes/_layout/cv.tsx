// Studio «Crea CV» (spec Fase 11 §D): editor a sinistra, anteprima al centro, filtri online (ATS) a destra.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { useEffect, useState } from "react"

import { CvService } from "@/client"
import PageHeader from "@/components/Common/PageHeader"
import {
  errorCause,
  NoProfile,
  PageError,
  PageLoading,
} from "@/components/Common/PageState"
import Phases from "@/components/Common/Phases"
import SaveStatus from "@/components/Common/SaveStatus"
import AtsPanel from "@/components/CvStudio/AtsPanel"
import CvPreview from "@/components/CvStudio/CvPreview"
import EnrichDialog from "@/components/CvStudio/EnrichDialog"
import StudioEditor, {
  type Draft,
  type Settings,
} from "@/components/CvStudio/StudioEditor"
import { cvPhases } from "@/components/CvStudio/sheet"
import type { AtsPdf } from "@/components/Profile/CvAtsCheck"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useActiveProfile from "@/hooks/useActiveProfile"
import useAutosave from "@/hooks/useAutosave"
import useCustomToast from "@/hooks/useCustomToast"
import { downloadDocument } from "@/lib/download"
import { createRevision } from "@/lib/drafts"
import { PROFILES_KEY, profileKey, refreshProfile } from "@/lib/queryKeys"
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
    queryKey: profileKey(profileId, "cv-settings"),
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
  const [rev] = useState(createRevision) // F2: modifiche fatte durante il salvataggio non si perdono
  const [style, setStyle] = useState<Style>("ats")
  const [pdfCheck, setPdfCheck] = useState<AtsPdf>()
  useEffect(() => {
    if (saved.data && !settings) setSettings(saved.data)
  }, [saved.data, settings])
  const save = async () => {
    if (!rev.dirty() || !settings) return
    const saving = rev.begin()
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
    rev.done(saving)
    await queryClient.invalidateQueries({ queryKey: PROFILES_KEY })
  }
  // si salva da solo poco dopo l'ultima modifica (piano M6): niente pulsante «Salva»
  const auto = useAutosave(() => save(), 1000)
  const touch = () => {
    rev.touch()
    auto.change(String(Date.now()))
  }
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
      refreshProfile(queryClient, profileId)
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
      queryClient.invalidateQueries({ queryKey: PROFILES_KEY })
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
  const phases = cvPhases({
    status: generate.status,
    cv: generate.data,
    error: generate.error ? errorCause(generate.error) : undefined,
  })
  if (saved.isError && !settings)
    return (
      <PageError
        what="le impostazioni del CV"
        error={saved.error}
        onRetry={() => saved.refetch()}
      />
    )
  if (!settings) return <PageLoading />
  return (
    <div className="flex flex-col gap-4">
      <PageHeader
        className="mb-0"
        title={
          <span className="flex flex-wrap items-center gap-x-4 gap-y-1">
            Crea CV
            <SaveStatus
              state={auto.state}
              onRetry={() => auto.change(String(Date.now()))}
            />
          </span>
        }
        subtitle="Modifica, guarda l'anteprima e controlla come lo leggono i filtri online."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="studio-modello" className="sr-only">
              Modello
            </label>
            <select
              id="studio-modello"
              className="h-9 max-w-full rounded-md border bg-background px-2 text-sm"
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
              disabled={generate.isPending}
              onClick={() => generate.mutate()}
            >
              {generate.isPending ? "Genero…" : "Genera PDF e DOCX"}
            </Button>
          </div>
        }
      />
      {phases.length > 0 && (
        <div className="flex flex-col gap-2 rounded-[10px] border bg-card p-3">
          <Phases items={phases} />
          {generate.data && (
            <p className="flex flex-wrap items-center gap-2 text-[13px]">
              <span className="font-medium">
                Pronto: CV {generate.data.style} v{generate.data.version}
              </span>
              <span className="text-muted-foreground">·</span>
              {generate.data.pdf_document_id && (
                <Button
                  variant="link"
                  size="sm"
                  className="h-auto p-0"
                  onClick={() =>
                    downloadDocument(
                      generate.data.pdf_document_id ?? "",
                      `CV ${generate.data.style} v${generate.data.version}.pdf`,
                    )
                  }
                >
                  Scarica PDF
                </Button>
              )}
              {generate.data.docx_document_id && (
                <Button
                  variant="link"
                  size="sm"
                  className="h-auto p-0"
                  onClick={() =>
                    downloadDocument(
                      generate.data.docx_document_id ?? "",
                      `CV ${generate.data.style} v${generate.data.version}.docx`,
                    )
                  }
                >
                  Scarica DOCX
                </Button>
              )}
            </p>
          )}
        </div>
      )}
      <div className="flex flex-wrap items-start gap-4 2xl:flex-nowrap">
        <Card className="w-full min-w-0 lg:w-[360px] lg:shrink-0">
          <CardHeader>
            <CardTitle>Contenuto</CardTitle>
          </CardHeader>
          <CardContent>
            <StudioEditor
              draft={draft}
              settings={settings}
              onDraft={(d) => {
                setDraft(d)
                touch()
              }}
              onSettings={(s) => {
                setSettings(s)
                touch()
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
                  queryClient.invalidateQueries({ queryKey: PROFILES_KEY })
                }}
              />
            </div>
          </CardContent>
        </Card>
        <div className="min-w-0 flex-1 basis-[360px]">
          <CvPreview
            profileId={profileId}
            style={style}
            sheet={{ ...sheet, ...draft }}
            settings={settings}
          />
        </div>
        {/* il pannello ATS va a lato solo da 1536 px: sotto, l'anteprima resterebbe larga 350 px (G21) */}
        <div className="w-full min-w-0 2xl:w-[320px] 2xl:shrink-0">
          <AtsPanel
            profileId={profileId}
            beforeCheck={save}
            pdfCheck={pdfCheck}
            onKnow={(name) => know.mutate(name)}
          />
        </div>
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
