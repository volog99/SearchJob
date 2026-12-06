import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { Eye } from "lucide-react"
import { useState } from "react"

import { CvService, ProfilesService } from "@/client"
import { useAiCost } from "@/components/Common/AiCost"
import PageHeader from "@/components/Common/PageHeader"
import { NoProfile, PageLoading } from "@/components/Common/PageState"
import Archive from "@/components/Profile/Archive"
import CompletenessWarning from "@/components/Profile/CompletenessWarning"
import CvAtsCheck, { type AtsPdf } from "@/components/Profile/CvAtsCheck"
import CvQuality, { type Quality } from "@/components/Profile/CvQuality"
import DropZone from "@/components/Profile/DropZone"
import { OPEN_DOCUMENT } from "@/components/Profile/documentKind"
import Gaps from "@/components/Profile/Gaps"
import ImportDialog from "@/components/Profile/ImportDialog"
import Improvements from "@/components/Profile/Improvements"
import LinkedInReview from "@/components/Profile/LinkedInReview"
import ProfileLetter from "@/components/Profile/ProfileLetter"
import ProfileSheet from "@/components/Profile/ProfileSheet"
import Proposals from "@/components/Profile/Proposals"
import RecentAdditions from "@/components/Profile/RecentAdditions"
import RelatedRoles from "@/components/Profile/RelatedRoles"
import Stories from "@/components/Profile/Stories"
import { useBusyPoll } from "@/components/Tasks/useActiveTasks"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import useActiveProfile, { setActiveProfile } from "@/hooks/useActiveProfile"
import { PROFILES_KEY, profileKey, refreshProfile } from "@/lib/queryKeys"

export const Route = createFileRoute("/_layout/profilo")({
  component: Profilo,
  // ?modifica=basics|work|…: apre subito il modulo della scheda (link della completezza, documenti illeggibili)
  validateSearch: (s: Record<string, unknown>): { modifica?: string } => ({
    modifica: typeof s.modifica === "string" ? s.modifica : undefined,
  }),
  head: () => ({ meta: [{ title: "Profilo - SearchJob" }] }),
})

function NewProfile() {
  const [name, setName] = useState("")
  const queryClient = useQueryClient()
  const create = useMutation({
    mutationFn: () =>
      ProfilesService.createProfile({
        body: { name: name.trim(), full_name: name.trim() }, // nome e cognome anche nella scheda
      }),
    onSuccess: (res) => {
      if (res.data.id) setActiveProfile(res.data.id)
      queryClient.invalidateQueries({ queryKey: PROFILES_KEY })
    },
  })
  return (
    <form
      data-testid="pagina-profilo"
      className="mx-auto flex max-w-md flex-col gap-3 py-10"
      onSubmit={(e) => {
        e.preventDefault()
        if (name.trim()) create.mutate()
      }}
    >
      <h1 className="text-2xl font-bold">Crea il tuo profilo</h1>
      <p className="text-muted-foreground">
        Basta un nome: il resto lo ricaviamo dai documenti che caricherai.
      </p>
      <Input
        aria-label="Nome e cognome"
        placeholder="Es. Marco Bianchi"
        value={name}
        onChange={(e) => setName(e.target.value)}
      />
      <Button type="submit" disabled={!name.trim() || create.isPending}>
        Crea profilo
      </Button>
    </form>
  )
}

type CvStyle = "ats" | "moderno" | "europass"

function GenerateCv({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const [style, setStyle] = useState<CvStyle>("ats")
  const [lang, setLang] = useState<"it" | "en">("it")
  const englishCost = useAiCost("redattore_cv")
  const make = useMutation({
    mutationFn: ({
      style,
      lang = "it",
    }: {
      style: CvStyle
      lang?: "it" | "en"
    }) =>
      CvService.createCv({
        path: { profile_id: profileId },
        body: { style, lang },
      }),
    onSettled: () => refreshProfile(queryClient, profileId),
  })
  const poll = useBusyPoll(10000) // solo mentre lavora qualcosa (P4)
  const status = useQuery({
    queryKey: profileKey(profileId, "cv-status"),
    queryFn: () =>
      CvService.status({ path: { profile_id: profileId } }).then((r) => r.data),
    refetchInterval: poll, // si accorge del CV rigenerato da solo
  })
  const latest = status.data?.cv
  const report = (make.data?.data.report ?? {}) as {
    qualita?: Quality
    ats_pdf?: AtsPdf
  }
  return (
    <div className="flex flex-col gap-2">
      <CompletenessWarning profileId={profileId} purpose="cv" />
      <div className="flex flex-wrap gap-2">
        <label className="sr-only" htmlFor="cv-stile">
          Stile del CV
        </label>
        <select
          id="cv-stile"
          className="h-9 rounded-md border bg-background px-2 text-sm"
          value={style}
          onChange={(e) => setStyle(e.target.value as CvStyle)}
        >
          <option value="ats">Stile: ATS essenziale (consigliato)</option>
          <option value="moderno">Stile: Moderno</option>
          <option value="europass">
            Stile: Europass (meno adatto ai filtri online)
          </option>
        </select>
        <label className="sr-only" htmlFor="cv-lingua">
          Lingua del CV
        </label>
        <select
          id="cv-lingua"
          className="h-9 rounded-md border bg-background px-2 text-sm"
          value={lang}
          onChange={(e) => setLang(e.target.value as "it" | "en")}
        >
          <option value="it">Italiano</option>
          <option value="en">
            Inglese (usa l'AI: {englishCost || "a pagamento"})
          </option>
        </select>
        <Button
          onClick={() => make.mutate({ style, lang })}
          disabled={make.isPending}
        >
          {make.isPending ? "Genero il CV…" : "Genera CV"}
        </Button>
        {latest?.pdf_document_id && (
          <Button
            variant="outline"
            onClick={() =>
              window.dispatchEvent(
                new CustomEvent(OPEN_DOCUMENT, {
                  detail: {
                    id: latest.pdf_document_id,
                    name: `CV ${latest.style} v${latest.version}`,
                  },
                }),
              )
            }
          >
            <Eye className="size-4" /> Visualizza CV
          </Button>
        )}
      </div>
      {latest && status.data?.outdated && (
        <span className="text-xs text-warning" data-testid="cv-non-aggiornato">
          CV non aggiornato: ci sono dati nuovi nel profilo.
          {latest.lang === "it"
            ? " Si aggiorna da solo tra poco."
            : " La versione inglese si rigenera a mano."}
        </span>
      )}
      {style === "europass" && (
        <span className="text-xs text-warning">
          Europass ha due colonne: molti filtri online lo leggono male. Usalo
          solo se l'annuncio lo chiede.
        </span>
      )}
      <CvAtsCheck check={report.ats_pdf} />
      <CvQuality quality={report.qualita} />
    </div>
  )
}

function Profilo() {
  const { active, isLoading, isError } = useActiveProfile()
  if (isLoading) return <PageLoading />
  if (isError && !active) return <NoProfile error />
  if (!active) return <NewProfile />
  const id = active.id ?? ""
  return (
    <div data-testid="pagina-profilo" className="flex flex-col gap-6">
      <PageHeader
        className="mb-0"
        title={active.name}
        subtitle="Documenti, scheda personale e CV"
        actions={<GenerateCv profileId={id} />}
      />
      <DropZone profileId={id} />
      <ImportDialog profileId={id} />
      <Proposals profileId={id} />
      <RecentAdditions profileId={id} />
      <Improvements profileId={id} />
      <Gaps profileId={id} tipsOnly />
      <RelatedRoles profileId={id} />
      <Stories profileId={id} />
      <LinkedInReview profileId={id} />
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5 [&>*]:min-w-0">
        <div className="lg:col-span-3">
          <ProfileSheet profile={active} />
        </div>
        <div className="lg:col-span-2">
          <Archive profileId={id} />
        </div>
      </div>
      <ProfileLetter profileId={id} />
    </div>
  )
}
