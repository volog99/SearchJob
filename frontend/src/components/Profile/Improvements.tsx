// Profilo › Suggerimenti (F34): cosa caricare, confermare o imparare per migliorare profilo e CV.
// Ogni voce ha il perché, quanto pesa, l'azione diretta e «Non mi interessa» (con Annulla). Non scrive mai nel profilo.
// Sostituisce i riquadri sparsi delle lacune (Gaps) e dei controlli del CV; i corsi si cercano solo al clic.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { CalendarDays, FileText, Lightbulb } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { CoursesService, type Improvement } from "@/client"
import Box from "@/components/Box/Box"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { errorText } from "@/lib/errorText"
import { profileKey } from "@/lib/queryKeys"
import FreeCourses from "./FreeCourses"

/** Voce della scheda da aprire per un controllo del CV: il «dove» è il nome dell'esperienza, quindi lavoro. */
export function sheetSection(
  item: Pick<Improvement, "kind" | "where">,
): string {
  return item.kind === "cv" ? "work" : "basics"
}

const KIND_ICON = { documento: FileText, lacuna: Lightbulb, cv: CalendarDays }

function openFilePicker() {
  document
    .querySelector<HTMLInputElement>('[data-testid="file-input"]')
    ?.click()
}

export default function Improvements({ profileId }: { profileId: string }) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const [open, setOpen] = useState<string | null>(null)
  const box = useRef<HTMLDivElement>(null)
  // dopo «Non mi interessa» il focus passa alla voce che prende il posto (o al riquadro, se era l'ultima)
  const [focusNext, setFocusNext] = useState<string | "box" | null>(null)
  const key = profileKey(profileId, "improvements")
  const list = useQuery({
    queryKey: key,
    queryFn: () =>
      CoursesService.listImprovements({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const send = useMutation({
    mutationFn: ({ id, undo }: { id: string; undo: boolean }) =>
      (undo
        ? CoursesService.restoreImprovement
        : CoursesService.dismissImprovement)({
        path: { profile_id: profileId },
        body: { id },
      }),
    onError: (e) => showErrorToast(errorText(e)),
    onSettled: () => queryClient.invalidateQueries({ queryKey: key }),
  })
  const dismiss = (item: Improvement, next: string | undefined) =>
    send.mutate(
      { id: item.id, undo: false },
      {
        onSuccess: () => {
          setFocusNext(next ?? "box")
          toast("Suggerimento nascosto", {
            action: {
              label: "Annulla",
              onClick: () => send.mutate({ id: item.id, undo: true }),
            },
          })
        },
      },
    )
  const items = list.data ?? []
  // biome-ignore lint/correctness/useExhaustiveDependencies: si riesegue quando l'elenco cambia, per trovare la voce
  useEffect(() => {
    if (!focusNext) return
    const target =
      focusNext === "box"
        ? box.current
        : box.current?.querySelector<HTMLElement>(
            `[data-sid="${CSS.escape(focusNext)}"] button, [data-sid="${CSS.escape(focusNext)}"] a`,
          )
    if (target) {
      target.focus()
      setFocusNext(null)
    }
  }, [focusNext, items])
  return (
    <Box
      id="profilo-suggerimenti"
      title="Suggerimenti"
      tint="none"
      actions={
        <span className="text-muted-foreground text-sm">
          {items.length} per migliorare profilo e CV
        </span>
      }
    >
      <div
        ref={box}
        data-testid="suggerimenti"
        tabIndex={-1}
        className="flex flex-col outline-none"
      >
        {items.length === 0 && (
          <p className="text-muted-foreground p-4 text-sm">
            {list.isLoading
              ? "Cerco i suggerimenti…"
              : "Niente da suggerire per ora: li ricalcolo a ogni ricerca."}
          </p>
        )}
        {items.map((s, i) => {
          const Icon = KIND_ICON[s.kind] ?? Lightbulb
          return (
            <div
              key={s.id}
              data-testid="suggerimento"
              data-sid={s.id}
              className="flex items-start gap-3 border-t p-4 text-sm first:border-t-0"
            >
              <Icon
                className="text-muted-foreground mt-0.5 size-4 shrink-0"
                aria-hidden="true"
              />
              <div className="flex min-w-0 flex-1 flex-col gap-1">
                <span className="font-medium">{s.title}</span>
                <span className="text-foreground-secondary">{s.why}</span>
                <span
                  className={
                    s.weight === "alto"
                      ? "text-foreground font-medium"
                      : "text-muted-foreground"
                  }
                >
                  {s.weight_text}
                </span>
                <div className="mt-1 flex flex-wrap gap-2">
                  {s.action === "carica" && (
                    <Button size="sm" onClick={openFilePicker}>
                      Ce l'ho: caricalo
                    </Button>
                  )}
                  {s.gap && (
                    <Button
                      size="sm"
                      variant="outline"
                      aria-expanded={open === s.id}
                      aria-controls={
                        open === s.id ? `corsi-${s.id}` : undefined
                      }
                      onClick={() => setOpen(open === s.id ? null : s.id)}
                    >
                      Corsi
                    </Button>
                  )}
                  {s.action === "scheda" && (
                    <Button size="sm" variant="outline" asChild>
                      <Link
                        to="/profilo"
                        search={{ modifica: sheetSection(s) }}
                        aria-label={`Apri nella scheda: ${s.title}`}
                      >
                        Apri nella scheda
                      </Link>
                    </Button>
                  )}
                  <Button
                    size="sm"
                    variant="ghost"
                    disabled={send.isPending}
                    onClick={() =>
                      dismiss(s, items[i + 1]?.id ?? items[i - 1]?.id)
                    }
                  >
                    Non mi interessa
                  </Button>
                </div>
                {open === s.id && s.gap && (
                  <div
                    id={`corsi-${s.id}`}
                    className="mt-2 flex flex-col gap-2"
                  >
                    <ul className="ml-4 list-disc">
                      {(s.courses ?? []).map((c) => (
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
                    <FreeCourses profileId={profileId} gap={s.gap} />
                  </div>
                )}
              </div>
            </div>
          )
        })}
        <p className="text-muted-foreground border-t p-4 text-xs">
          Nascono dagli annunci che salvi o scarti e dalle regole del CV. Non
          aggiungo niente al profilo da solo.
        </p>
      </div>
    </Box>
  )
}
