// Impostazioni › Registro delle modifiche (F51): ogni voce cambiata, con Annulla; esporta e importa le impostazioni.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { useState } from "react"
import { toast } from "sonner"

import { SettingsChangesService } from "@/client"
import EmptyState from "@/components/Common/EmptyState"
import FilePicker from "@/components/Common/FilePicker"
import QueryState from "@/components/Common/QueryState"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { formatDateTime } from "@/lib/dates"
import { saveBlob } from "@/lib/download"
import { errorText } from "@/lib/errorText"
import { K } from "@/lib/queryKeys"
import { SECTIONS } from "./settingsFields"
import {
  CHANGES_KEY,
  type ChangeRow,
  fetchChanges,
  fetchLevels,
  formatValue,
  LEVELS_KEY,
  labelOfKey,
  undoChange,
} from "./settingsLog"

type Preview = {
  changes: { key: string; section: string; before: unknown; after: unknown }[]
  skipped: { key: string; reason: string }[]
  applied: number
}

const ALL = "tutte" // Radix non accetta un valore vuoto per una voce

const STATUS_TEXT = {
  annullabile: null,
  annullata: "Annullata",
  bloccata: "Bloccata",
} as const

/** Una riga del registro (prototipo): ora in mono, sezione come link, prima in grigio e dopo in evidenza. */
export function ChangeRowView({
  row,
  admin,
  label,
  before,
  after,
  onUndo,
}: {
  row: ChangeRow
  admin: boolean
  label: string
  before: string
  after: string
  onUndo: () => void
}) {
  const section = SECTIONS.find((s) => s.id === row.section)
  return (
    <TableRow data-status={row.status}>
      <TableCell className="text-muted-foreground font-mono text-sm whitespace-nowrap">
        {formatDateTime(row.at)}
      </TableCell>
      <TableCell>
        <div className="truncate font-medium">{label}</div>
        <Link
          to="/settings/$section"
          params={{ section: row.section }}
          className="text-muted-foreground text-xs hover:underline"
        >
          {section?.title ?? row.section}
        </Link>
      </TableCell>
      <TableCell className="text-sm tabular-nums">
        <span className="text-muted-foreground">{before}</span>
        {" → "}
        <span className="font-medium">{after}</span>
      </TableCell>
      <TableCell className="text-muted-foreground text-sm">
        {row.who || "SearchJob"}
      </TableCell>
      <TableCell className="text-right">
        {row.status === "annullabile" ? (
          <Button
            size="sm"
            variant="outline"
            disabled={!admin}
            onClick={onUndo}
          >
            Annulla
          </Button>
        ) : (
          <span
            className="text-muted-foreground text-sm"
            title={
              row.status === "bloccata"
                ? "Il valore è cambiato di nuovo dopo questa modifica: annulla prima quella più recente."
                : undefined
            }
          >
            {STATUS_TEXT[row.status]}
          </span>
        )}
      </TableCell>
    </TableRow>
  )
}

function Row({ row, admin }: { row: ChangeRow; admin: boolean }) {
  const queryClient = useQueryClient()
  const levels = useQuery({ queryKey: LEVELS_KEY, queryFn: fetchLevels })
  return (
    <ChangeRowView
      row={row}
      admin={admin}
      label={labelOfKey(row.key, row.sub, levels.data)}
      before={formatValue(row.key, row.sub, row.before)}
      after={formatValue(row.key, row.sub, row.after)}
      onUndo={() => undoChange(row.id, queryClient)}
    />
  )
}

function Log({ admin }: { admin: boolean }) {
  const [section, setSection] = useState("")
  const q = useQuery({
    queryKey: [...CHANGES_KEY, section],
    queryFn: () => fetchChanges(section || undefined),
  })
  const rows = q.data ?? []
  return (
    <Card
      title="Modifiche"
      data-group="Registro"
      action={
        <div className="flex items-center gap-3">
          <span className="text-muted-foreground text-sm">
            ultimi 30 giorni
          </span>
          <Select
            value={section || ALL}
            onValueChange={(v) => setSection(v === ALL ? "" : v)}
          >
            <SelectTrigger
              id="registro-sezione"
              aria-label="Sezione"
              size="sm"
              className="w-52"
            >
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>Tutte le sezioni</SelectItem>
              {SECTIONS.filter((s) => s.id !== "registro").map((s) => (
                <SelectItem key={s.id} value={s.id}>
                  {s.title}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      }
    >
      <span id="campo-registro" />
      <QueryState
        what="il registro"
        loading={q.isLoading}
        error={q.error}
        onRetry={() => q.refetch()}
        empty={rows.length === 0}
        emptyTitle={
          section
            ? "Nessuna modifica in questa sezione"
            : "Nessuna modifica ancora"
        }
        emptyDescription={
          section
            ? "Nessuna modifica in questa sezione negli ultimi 30 giorni."
            : "Quando cambi un'impostazione la trovi qui, con Annulla."
        }
        emptyAction={
          section ? (
            <Button variant="outline" onClick={() => setSection("")}>
              Mostra tutte le sezioni
            </Button>
          ) : undefined
        }
      >
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Quando</TableHead>
              <TableHead>Voce</TableHead>
              <TableHead>Prima → dopo</TableHead>
              <TableHead>Chi</TableHead>
              <TableHead className="text-right">
                <span className="sr-only">Azioni</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((r) => (
              <Row key={r.id} row={r} admin={admin} />
            ))}
          </TableBody>
        </Table>
      </QueryState>
    </Card>
  )
}

function ExportImport({ admin }: { admin: boolean }) {
  const queryClient = useQueryClient()
  const [preview, setPreview] = useState<{
    values: Record<string, unknown>
    data: Preview
  } | null>(null)
  const levels = useQuery({ queryKey: LEVELS_KEY, queryFn: fetchLevels })
  const exportAll = useMutation({
    mutationFn: () =>
      SettingsChangesService.exportSettings().then((r) => r.data),
    onSuccess: (data) =>
      saveBlob(
        new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
        "searchjob-impostazioni.json",
      ),
    onError: (e) => toast.error(errorText(e, "Esportazione non riuscita")),
  })
  const check = async (file: File) => {
    try {
      const values = JSON.parse(await file.text())
      if (
        typeof values !== "object" ||
        values === null ||
        Array.isArray(values)
      )
        throw new Error("formato")
      const data = (await SettingsChangesService.importSettings({
        body: { values, apply: false },
      }).then((r) => r.data)) as Preview
      setPreview({ values, data })
    } catch (e) {
      toast.error(
        e instanceof SyntaxError ||
          (e instanceof Error && e.message === "formato")
          ? "Il file non è un'esportazione delle impostazioni di SearchJob."
          : errorText(e, "Importazione non riuscita"),
      )
    }
  }
  const apply = useMutation({
    mutationFn: (values: Record<string, unknown>) =>
      SettingsChangesService.importSettings({ body: { values, apply: true } }),
    onSuccess: (r) => {
      const n = (r.data as Preview).applied
      toast.success(n === 1 ? "Applicato 1 cambio" : `Applicati ${n} cambi`)
      setPreview(null)
      queryClient.invalidateQueries({ queryKey: [K.appSettings] })
    },
    onError: (e) => toast.error(errorText(e, "Importazione non riuscita")),
  })
  const n = preview?.data.changes.length ?? 0
  return (
    <Card title="Esporta e importa" data-group="Esporta e importa">
      <span id="campo-esporta_impostazioni" />
      <p className="text-foreground-secondary px-5 text-sm">
        Un file con le impostazioni, senza chiavi né dati personali. Importando
        vedi prima voce per voce cosa cambia.
      </p>
      <div className="flex flex-wrap items-center gap-3 px-5">
        <Button
          variant="outline"
          disabled={exportAll.isPending}
          onClick={() => exportAll.mutate()}
        >
          Esporta le impostazioni
        </Button>
        <FilePicker
          label="Importa le impostazioni"
          accept="application/json,.json"
          disabled={!admin}
          onFile={check}
        />
      </div>
      {preview && (
        <div
          className="flex flex-col gap-2 px-5"
          data-testid="anteprima-importazione"
        >
          {n === 0 ? (
            <EmptyState
              title="Nessun cambio"
              description="Le impostazioni del file sono già quelle di adesso."
            />
          ) : (
            <ul className="divide-y rounded-md border text-sm">
              {preview.data.changes.map((c) => (
                <li
                  key={c.key}
                  className="flex flex-wrap justify-between gap-2 p-2"
                >
                  <span className="font-medium">
                    {labelOfKey(c.key, null, levels.data)}
                  </span>
                  <span className="tabular-nums">
                    {formatValue(c.key, null, c.before)} →{" "}
                    {formatValue(c.key, null, c.after)}
                  </span>
                </li>
              ))}
            </ul>
          )}
          {preview.data.skipped.length > 0 && (
            <p className="text-muted-foreground text-xs">
              Saltate: {preview.data.skipped.length} voci che non conosco o non
              valide.
            </p>
          )}
          <div className="flex gap-2">
            <Button
              disabled={n === 0 || apply.isPending}
              onClick={() => apply.mutate(preview.values)}
            >
              {n === 1 ? "Applica il cambio" : `Applica i ${n} cambi`}
            </Button>
            <Button variant="outline" onClick={() => setPreview(null)}>
              Lascia stare
            </Button>
          </div>
        </div>
      )}
    </Card>
  )
}

export default function RegistroSection({ admin }: { admin: boolean }) {
  return (
    <>
      <Log admin={admin} />
      <ExportImport admin={admin} />
    </>
  )
}
