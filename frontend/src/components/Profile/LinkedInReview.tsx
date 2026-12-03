// Revisione di LinkedIn (T14, spec connettori e carriera §2.4): si incolla il profilo, l'AI propone versioni per i
// ruoli cercati usando solo i fatti della scheda; l'utente copia a mano. Nessun accesso a LinkedIn.
import { useMutation } from "@tanstack/react-query"
import { useState } from "react"

import { CareerService, type LinkedInProposal } from "@/client"
import AiCost from "@/components/Common/AiCost"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

const AREA = "min-h-28 rounded-md border bg-background p-3 text-sm"

/** Competenze incollate da LinkedIn: una per riga o separate da virgole o «·», senza doppioni. */
export function parseSkills(text: string): string[] {
  const seen = new Set<string>()
  return text
    .split(/[\n,;·•]+/)
    .map((s) => s.trim())
    .filter((s) => {
      const key = s.toLocaleLowerCase("it")
      if (!s || seen.has(key)) return false
      seen.add(key)
      return true
    })
}

/** Testo da copiare per una parte della proposta (le competenze una per riga). */
export function copyText(
  p: LinkedInProposal,
  part: "titolo" | "informazioni" | "competenze",
): string {
  return part === "competenze"
    ? (p.competenze ?? []).join("\n")
    : (p[part] ?? "")
}

/** Avviso sui nomi che non risultano dal profilo (aziende, luoghi, prodotti): vuoto se non ce ne sono. */
export function toCheckText(p: LinkedInProposal): string {
  const names = p.da_verificare ?? []
  if (!names.length) return ""
  const list = names.map((n) => `«${n}»`).join(", ")
  return `Da verificare prima di copiare: ${list} non ${names.length > 1 ? "risultano" : "risulta"} dal tuo profilo. Toglilo se non è vero.`
}

function Proposal({
  p,
  copy,
}: {
  p: LinkedInProposal
  copy: (text: string) => void
}) {
  const parts = [
    ["titolo", "Titolo"],
    ["informazioni", "Informazioni"],
    ["competenze", "Competenze"],
  ] as const
  return (
    <div className="rounded-md border p-3" data-testid="proposta-linkedin">
      <b>Per «{p.ruolo}»</b>
      {toCheckText(p) && (
        <p
          className="mt-1 rounded-md border border-warning p-2 text-warning"
          data-testid="linkedin-da-verificare"
        >
          {toCheckText(p)}
        </p>
      )}
      {parts.map(([part, label]) => {
        const text = copyText(p, part)
        if (!text) return null
        return (
          <div key={part} className="mt-2">
            <div className="flex items-center gap-2">
              <span className="flex-1 font-medium">{label}</span>
              <Button size="sm" variant="outline" onClick={() => copy(text)}>
                Copia
              </Button>
            </div>
            <p className="whitespace-pre-line">
              {part === "competenze" ? (p.competenze ?? []).join(", ") : text}
            </p>
          </div>
        )
      })}
    </div>
  )
}

export default function LinkedInReview({ profileId }: { profileId: string }) {
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const [title, setTitle] = useState("")
  const [about, setAbout] = useState("")
  const [skills, setSkills] = useState("")
  const review = useMutation({
    mutationFn: () =>
      CareerService.linkedinReview({
        path: { profile_id: profileId },
        body: {
          titolo: title.trim(),
          informazioni: about.trim(),
          competenze: parseSkills(skills),
        },
      }).then((r) => r.data),
    onError: handleError.bind(showErrorToast),
  })
  const copy = (text: string) =>
    navigator.clipboard
      ?.writeText(text)
      .then(() => showSuccessToast("Copiato: incollalo su LinkedIn"))
  const out = review.data
  return (
    <Card data-testid="revisione-linkedin">
      <CardHeader>
        <CardTitle>Revisione del profilo LinkedIn</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3 text-sm">
        <p className="text-muted-foreground">
          Incolla le parti del tuo profilo LinkedIn (anche nessuna): l'AI
          propone versioni per le mansioni che cerchi, solo con i fatti del tuo
          profilo. SearchJob non entra in LinkedIn: copi tu le proposte.
        </p>
        <Input
          aria-label="Titolo attuale"
          placeholder="Titolo attuale (es. Magazziniere presso…)"
          maxLength={300}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
        <textarea
          aria-label="Informazioni attuali"
          className={AREA}
          placeholder="Sezione «Informazioni»"
          maxLength={3000}
          value={about}
          onChange={(e) => setAbout(e.target.value)}
        />
        <textarea
          aria-label="Competenze attuali"
          className={AREA}
          placeholder="Competenze, una per riga"
          value={skills}
          onChange={(e) => setSkills(e.target.value)}
        />
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            disabled={review.isPending}
            onClick={() => review.mutate()}
          >
            {review.isPending ? "Sto scrivendo…" : "Proponi versioni"}
          </Button>
          <AiCost aiRole="revisore_linkedin" />
        </div>
        {out && !out.proposte.length && (
          <p>
            Nessuna proposta fedele al profilo: riprova o completa la scheda.
          </p>
        )}
        {out?.proposte.map((p) => (
          <Proposal key={p.ruolo} p={p} copy={copy} />
        ))}
        {!!out?.tolti?.length && (
          <div data-testid="linkedin-tolti">
            <p className="font-medium">
              Tolto perché non risulta dal tuo profilo:
            </p>
            <ul className="ml-4 list-disc text-muted-foreground">
              {out.tolti.map((t) => (
                <li key={t}>{t}</li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
