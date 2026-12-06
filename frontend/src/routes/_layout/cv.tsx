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
import CvVersions from "@/components/CvStudio/CvVersions"
import EnrichDialog, {
  type EnrichScope,
} from "@/components/CvStudio/EnrichDialog"
import PreviewControls from "@/components/CvStudio/PreviewControls"
import SectionOrder, { SECTION_LABEL } from "@/components/CvStudio/SectionOrder"
import StudioEditor, {
  type Draft,
  type Settings,
} from "@/components/CvStudio/StudioEditor"
import { cvPhases, type Style } from "@/components/CvStudio/sheet"
import type { AtsPdf } from "@/components/Profile/CvAtsCheck"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useActiveProfile from "@/hooks/useActiveProfile"
import useAutosave from "@/hooks/useAutosave"
import useCustomToast from "@/hooks/useCustomToast"
import { downloadDocument, runDownload, saveBlob } from "@/lib/download"
import { createRevision } from "@/lib/drafts"
import { PROFILES_KEY, profileKey, refreshProfile } from "@/lib/queryKeys"
import { handleError } from "@/utils"

export const Route = createFileRoute("/_layout/cv")({
  component: CvStudioPage,
  head: () => ({ meta: [{ title: "Crea CV - SearchJob" }] }),
})

type Tab = "contenuto" | "ats" | "versioni"
const TABS: [Tab, string][] = [
  ["contenuto", "Contenuto"],
  ["ats", "Filtri online (ATS)"],
  ["versioni", "Versioni"],
]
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
    languages: sheet.languages ?? [],
  })
  const [langBase, setLangBase] = useState(() =>
    JSON.stringify(sheet.languages ?? []),
  ) // le lingue si riscrivono solo se cambiate: altrimenti perderebbero la fonte
  const [section, setSection] = useState("summary")
  const [tab, setTab] = useState<Tab>("contenuto")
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
    if (JSON.stringify(draft.languages) !== langBase) {
      await CvService.editSection({
        path: { ...path, section: "languages" },
        body: draft.languages.filter((l) => (l.language ?? "").trim()),
      })
      setLangBase(JSON.stringify(draft.languages))
    }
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
  const readability = useMutation({
    mutationFn: async () => {
      await save()
      return CvService.atsCheck({
        path: { profile_id: profileId },
        body: { style: style === "stampa" ? "ats" : style, lang: "it" },
      }).then((r) => r.data as AtsPdf)
    },
    onSuccess: setPdfCheck,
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
  const txt = () =>
    runDownload("cv-txt", async () => {
      await save()
      const res = await CvService.textVersion({
        path: { profile_id: profileId },
        body: { style, lang: "it" },
        responseType: "text",
      })
      saveBlob(
        new Blob([String(res.data ?? "")], { type: "text/plain" }),
        "CV.txt",
      )
    })
  const concrete = (scope: EnrichScope) => (
    <EnrichDialog
      profileId={profileId}
      beforeStart={save}
      scope={scope}
      work={draft.work}
      onAccepted={(p) => {
        const work = ((p.sheet ?? {}) as Sheet).work ?? []
        setDraft((d) => ({ ...d, work }))
        queryClient.invalidateQueries({ queryKey: PROFILES_KEY })
      }}
    />
  )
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
            <Button variant="outline" onClick={txt}>
              Scarica TXT
            </Button>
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
      <div className="flex flex-wrap items-start gap-4 xl:flex-nowrap">
        <nav
          aria-label="Sezioni del CV"
          className="flex w-full min-w-0 flex-col gap-2 lg:w-[240px] lg:shrink-0"
        >
          <h2 className="text-sm font-semibold">Sezioni</h2>
          <span className="text-[13px] text-muted-foreground">
            {
              settings.order.filter((id) => !settings.hidden.includes(id))
                .length
            }{" "}
            di {settings.order.length} nel CV · trascina per riordinare
          </span>
          <SectionOrder
            order={settings.order}
            hidden={settings.hidden}
            current={section}
            onSelect={(id) => {
              setSection(id)
              setTab("contenuto")
            }}
            onChange={(order, hidden) => {
              setSettings({ ...settings, order, hidden })
              touch()
            }}
          />
        </nav>
        <div className="flex w-full min-w-0 flex-1 flex-col gap-3 lg:basis-[340px]">
          <div role="tablist" aria-label="Parti del CV" className="flex gap-1">
            {TABS.map(([id, label]) => (
              <button
                key={id}
                type="button"
                role="tab"
                id={`cv-tab-${id}`}
                aria-selected={tab === id}
                aria-controls={`cv-pannello-${id}`}
                onClick={() => setTab(id)}
                className={`min-h-9 rounded-md border px-3 text-sm ${tab === id ? "border-primary bg-accent" : "bg-background"}`}
              >
                {label}
              </button>
            ))}
          </div>
          <div
            role="tabpanel"
            id="cv-pannello-contenuto"
            aria-labelledby="cv-tab-contenuto"
            hidden={tab !== "contenuto"}
          >
            <Card>
              <CardHeader>
                <CardTitle>{SECTION_LABEL[section] ?? "Contenuto"}</CardTitle>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">
                {settings.hidden.includes(section) && (
                  <span className="text-[13px] text-muted-foreground">
                    Questa sezione è nascosta: non compare nel CV.
                  </span>
                )}
                <StudioEditor
                  section={section}
                  draft={draft}
                  settings={settings}
                  concrete={concrete}
                  onDraft={(d) => {
                    setDraft(d)
                    touch()
                  }}
                  onSettings={(s) => {
                    setSettings(s)
                    touch()
                  }}
                />
                <EnrichDialog
                  profileId={profileId}
                  beforeStart={save}
                  work={draft.work}
                  onAccepted={(p) => {
                    const work = ((p.sheet ?? {}) as Sheet).work ?? []
                    setDraft((d) => ({ ...d, work }))
                    queryClient.invalidateQueries({ queryKey: PROFILES_KEY })
                  }}
                />
              </CardContent>
            </Card>
          </div>
          <div
            role="tabpanel"
            id="cv-pannello-ats"
            aria-labelledby="cv-tab-ats"
            hidden={tab !== "ats"}
          >
            <AtsPanel
              profileId={profileId}
              beforeCheck={save}
              pdfCheck={pdfCheck}
              onKnow={(name) => know.mutate(name)}
              onReadability={() => readability.mutate()}
              readabilityPending={readability.isPending}
            />
          </div>
          <div
            role="tabpanel"
            id="cv-pannello-versioni"
            aria-labelledby="cv-tab-versioni"
            hidden={tab !== "versioni"}
          >
            <CvVersions profileId={profileId} />
          </div>
        </div>
        <div className="flex w-full min-w-0 flex-col gap-3 lg:basis-[360px] xl:w-[400px] xl:shrink-0 xl:flex-none">
          <PreviewControls
            style={style}
            onStyle={setStyle}
            settings={settings}
            onSettings={(s) => {
              setSettings(s)
              touch()
            }}
            onPhoto={(file) => photo.mutate(file)}
          />
          <CvPreview
            profileId={profileId}
            style={style}
            sheet={{ ...sheet, ...draft }}
            settings={settings}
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
