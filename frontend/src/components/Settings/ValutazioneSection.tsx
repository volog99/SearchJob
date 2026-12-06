// Impostazioni › Valutazione degli annunci (spec variante F, R9b): soglia, criteri a 4 livelli, affidabilità, prefiltro.
// Adattato da `P['impostazioni-valutazione']` del prototipo; i punti sotto ogni livello li dà il server (`jobs/levels.py`).
import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { ShieldCheck } from "lucide-react"
import { Fragment, type ReactNode } from "react"
import { DashboardService } from "@/client"
import QueryState from "@/components/Common/QueryState"
import LevelPicker from "@/components/Levels/LevelPicker"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import VoteThresholdPicker from "@/components/Vote/VoteThresholdPicker"
import useActiveProfile from "@/hooks/useActiveProfile"
import { K } from "@/lib/queryKeys"
import AffinityModelCard from "./AffinityModelCard"
import { FieldRow, SettingsGroup } from "./SettingsGroup"
import { ResetDefaults } from "./SettingsUi"
import { fieldsOf } from "./settingsFields"
import { fetchLevels, LEVELS_KEY, type LevelRow } from "./settingsLog"
import { useAppSettings } from "./useAppSettings"

type Levels = Record<string, number>

function Reach() {
  const { active } = useActiveProfile()
  const id = active?.id ?? ""
  const q = useQuery({
    queryKey: [K.jobs, id, "menu"],
    queryFn: () =>
      DashboardService.readMenuCounts({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
    meta: { errorToast: false },
  })
  if (q.data === undefined) return null
  const n = q.data.annunci
  return (
    <span data-testid="soglia-raggiunta">
      Tra i nuovi di oggi lo {n === 1 ? "raggiunge" : "raggiungono"} {n}.
    </span>
  )
}

function Row({
  row,
  value,
  disabled,
  onPick,
}: {
  row: LevelRow
  value: number
  disabled: boolean
  onPick: (level: number) => void
}) {
  return (
    <div
      data-criterion={row.key}
      className="grid items-center gap-x-6 gap-y-2 border-t px-5 py-3 md:grid-cols-[minmax(0,1fr)_360px]"
    >
      <div className="min-w-0">
        <div className="font-medium">{row.label}</div>
        <div className="text-muted-foreground text-sm">{row.hint}</div>
      </div>
      <LevelPicker
        label={`Quanto conta: ${row.label}`}
        points={row.points}
        value={value}
        sign={row.sign}
        disabled={disabled}
        onChange={onPick}
      />
    </div>
  )
}

export function LevelsTable({
  rows,
  levels,
  disabled,
  onPick,
  head = ["Criterio", "Quanto conta per te"],
}: {
  head?: [string, string]
  rows: LevelRow[]
  levels: Levels
  disabled: boolean
  onPick: (key: string, level: number) => void
}) {
  const groups = [...new Set(rows.map((r) => r.group))]
  return (
    <>
      <div
        data-testid="intestazione-livelli"
        className="text-muted-foreground hidden border-t px-5 py-2 text-xs font-medium md:grid md:grid-cols-[minmax(0,1fr)_360px] md:gap-x-6"
      >
        <span>{head[0]}</span>
        <span>{head[1]}</span>
      </div>
      {groups.map((g) => (
        <Fragment key={g}>
          <div className="bg-surface-2 text-foreground-secondary border-t px-5 py-2 text-sm font-medium">
            {g}
          </div>
          {rows
            .filter((r) => r.group === g)
            .map((r) => (
              <Row
                key={r.key}
                row={r}
                value={levels[r.key] ?? r.default}
                disabled={disabled}
                onPick={(level) => onPick(r.key, level)}
              />
            ))}
        </Fragment>
      ))}
    </>
  )
}

function Intro({ children }: { children: ReactNode }) {
  return <p className="text-foreground-secondary px-5 text-sm">{children}</p>
}

export default function ValutazioneSection({ admin }: { admin: boolean }) {
  const { data, save } = useAppSettings()
  const catalog = useQuery({ queryKey: LEVELS_KEY, queryFn: fetchLevels })
  const rows = catalog.data ?? []
  const disabled = !admin || !data
  const pick =
    (field: "criteria_levels" | "reliability_levels") =>
    (key: string, level: number) =>
      save({ [field]: { [key]: level } })
  const group = (name: string) => ({
    section: "valutazione" as const,
    group: name,
    admin,
    data,
    save,
  })
  const threshold = data?.score_threshold
  return (
    <>
      <Card
        title="Soglia"
        data-group="Soglia"
        className="border-t-2 border-t-success"
      >
        <span id="campo-score_threshold" />
        <div className="grid gap-3 px-5">
          <div className="text-sm font-medium">
            Avvisami per gli annunci con voto da
          </div>
          <VoteThresholdPicker
            value={threshold}
            disabled={disabled}
            onChange={(v) => v !== threshold && save({ score_threshold: v })}
          />
          <p className="text-foreground-secondary text-sm">
            Da voto {threshold ?? 7} in su l'annuncio è tra i migliori e ti
            avviso; sotto resta in elenco, senza avviso. <Reach /> Il voto è il
            punteggio da 0 a 100 diviso per 10 e arrotondato.
          </p>
          <p className="text-muted-foreground text-sm">
            È un valore solo, lo stesso di Preferenze: se lo cambi qui cambia
            anche lì.
          </p>
          <Link
            to="/annunci"
            className="text-sm font-medium underline-offset-4 hover:underline md:justify-self-end"
          >
            Vedi gli annunci sopra la soglia
          </Link>
        </div>
      </Card>
      <Card title="Criteri e pesi" data-group="Criteri e pesi">
        <span id="campo-criteria_levels" />
        <Intro>
          Il punteggio parte dall'affinità con la tua scheda, poi ogni criterio
          aggiunge o toglie punti. Tu scegli solo quanto conta: i punti li
          calcola SearchJob e li vedi sotto ogni livello.
        </Intro>
        <QueryState
          what="i criteri"
          loading={catalog.isLoading}
          error={catalog.error}
          onRetry={() => catalog.refetch()}
          empty={false}
        >
          <div>
            <div className="flex items-center justify-between gap-6 border-t px-5 py-3">
              <div className="min-w-0">
                <div className="font-medium">Affinità con la tua scheda</div>
                <div className="text-muted-foreground text-sm">
                  La base del punteggio, da 0 a 100: quanto l'annuncio somiglia
                  alla tua esperienza. La calcola l'AI.
                </div>
              </div>
              <Button variant="outline" size="sm" asChild>
                <Link to="/settings/$section" params={{ section: "ai" }}>
                  Chi la calcola
                </Link>
              </Button>
            </div>
            <LevelsTable
              rows={rows.filter((r) => r.key.startsWith("w."))}
              levels={(data?.criteria_levels ?? {}) as Levels}
              disabled={disabled}
              onPick={pick("criteria_levels")}
            />
          </div>
        </QueryState>
        <div className="flex items-center gap-3 border-t px-5 pt-3 text-sm">
          <span className="text-foreground-secondary">
            Impara dagli scarti: quando scarti un annuncio e dici il motivo, i
            pesi si adattano. Ogni adattamento si annulla nel Registro delle
            modifiche.
          </span>
        </div>
      </Card>
      <Card
        title="Annunci poco affidabili"
        data-group="Annunci poco affidabili"
      >
        <span id="campo-reliability_levels" />
        <Intro>
          Segni che un annuncio è fermo, vecchio o fatto male. Tolgono punti: tu
          scegli quanto, i punti li calcola SearchJob.
        </Intro>
        <QueryState
          what="i segnali"
          loading={catalog.isLoading}
          error={catalog.error}
          onRetry={() => catalog.refetch()}
          empty={false}
        >
          <div>
            <LevelsTable
              head={["Segnale", "Quanto conta per te"]}
              rows={rows.filter((r) => r.key.startsWith("a."))}
              levels={(data?.reliability_levels ?? {}) as Levels}
              disabled={disabled}
              onPick={pick("reliability_levels")}
            />
          </div>
        </QueryState>
        <div className="flex items-start gap-3 border-t px-5 pt-3">
          <ShieldCheck className="text-foreground-secondary mt-0.5 size-5 shrink-0" />
          <div className="min-w-0 flex-1">
            <div className="font-medium">Filtro anti-truffa</div>
            <div className="text-muted-foreground text-sm">
              Azienda non indicata, richiesta di denaro, documenti chiesti
              subito. Il contatto solo su WhatsApp o Telegram da solo non basta:
              conta insieme a un altro segno. Sugli annunci segnalati la
              candidatura veloce è spenta.
            </div>
          </div>
          <Badge variant="secondary">Sempre attivo</Badge>
        </div>
        <details className="mx-5 rounded-md border p-2">
          <summary className="cursor-pointer text-sm font-medium">
            Avanzate: valori di serie e soglie
          </summary>
          <div className="mt-2 flex flex-col gap-3">
            {fieldsOf("valutazione", "Annunci poco affidabili")
              .filter((f) => f.kind !== "custom")
              .map((f) => (
                <FieldRow
                  key={f.key}
                  field={f}
                  value={(data as Record<string, unknown> | undefined)?.[f.key]}
                  save={save}
                  disabled={disabled}
                />
              ))}
          </div>
        </details>
      </Card>
      <SettingsGroup {...group("Prefiltro sul tuo PC")}>
        <AffinityModelCard />
      </SettingsGroup>
      {admin && <ResetDefaults section="valutazione" />}
    </>
  )
}
