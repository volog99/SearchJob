// Scheda della voce: passi, atteso, le due colonne con l'ultima prova, il modulo per segnare (solo la colonna di
// questo server), le righe del Monitor della prova scelta e la storia. Alt+freccia: voce vicina; Esc: elenco.
import { ChevronLeft, ChevronRight } from "lucide-react"
import { useEffect, useState } from "react"

import {
  type CollaudoAttempt,
  type CollaudoGroup,
  type CollaudoRound,
  CollaudoService,
} from "@/client"
import AttemptForm from "./AttemptForm"
import ColumnPanel from "./ColumnPanel"
import { PrTag } from "./DefectPr"
import History from "./History"
import { OutcomeMark } from "./ItemRow"
import MonitorRows from "./MonitorRows"
import {
  COLUMN_LABEL,
  COLUMNS,
  type Column,
  effective,
  type Item,
  type States,
} from "./model"
import ShotViewer, { type Shot } from "./ShotViewer"

type Writing = {
  motivo: NonNullable<CollaudoAttempt["motivo"]>
  dopoPr: number | null
  inizio: string | null
}

const LEAVES: Record<Item["esterno"], string> = {
  no: "no",
  AI: "AI sul PC",
  "AI-cloud": "AI cloud",
  rete: "rete",
  INVIO: "INVIO",
  CANC: "CANC",
}

export default function ItemSheet({
  item,
  group,
  neighbours,
  ids,
  nextTodo,
  states,
  own,
  viewing,
  rounds,
  readOnly,
  onBack,
  onNavigate,
  onSaved,
  missione,
  backLabel = "Elenco",
}: {
  item: Item
  group: CollaudoGroup | undefined
  neighbours: { prev: string | null; next: string | null }
  /** Id di tutte le voci del giro (per «Bloccata da quale voce»). */
  ids: string[]
  /** Prossima voce da fare nella colonna di questo server (dopo questa, nell'ordine dei filtri). */
  nextTodo: string | null
  states: States
  own: Column
  viewing: CollaudoRound
  rounds: CollaudoRound[]
  readOnly: boolean
  onBack: () => void
  onNavigate: (id: string) => void
  onSaved: (a: CollaudoAttempt) => void
  /** Aperta da un passo: ogni prova si collega alla missione e l'inizio già segnato resta. */
  missione?: string
  backLabel?: string
}) {
  const [writing, setWriting] = useState<Writing | null>(null)
  const [viewer, setViewer] = useState<{ shots: Shot[]; at: number } | null>(
    null,
  )
  const [chosen, setChosen] = useState<number | null>(null)
  // un'altra voce: il modulo e la prova scelta non valgono più
  // biome-ignore lint/correctness/useExhaustiveDependencies: si azzera al cambio di voce
  useEffect(() => {
    setWriting(null)
    setChosen(null)
    setViewer(null)
  }, [item.id])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      // con la vista grande o il modulo aperti i tasti non fanno nulla: una prova scritta a metà non si perde
      if (viewer || writing) return
      const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(
        (e.target as HTMLElement).tagName,
      )
      // J e K come Alt+frecce, ma senza il conflitto con «indietro» del browser
      const plain = !typing && !e.altKey && !e.ctrlKey && !e.metaKey
      if (e.key === "Escape") onBack()
      else if (plain && e.key === "j" && neighbours.next)
        onNavigate(neighbours.next)
      else if (plain && e.key === "k" && neighbours.prev)
        onNavigate(neighbours.prev)
      else if (e.altKey && e.key === "ArrowRight" && neighbours.next) {
        e.preventDefault()
        onNavigate(neighbours.next)
      } else if (e.altKey && e.key === "ArrowLeft" && neighbours.prev) {
        e.preventDefault() // senza, il browser torna alla pagina prima
        onNavigate(neighbours.prev)
      }
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [viewer, writing, neighbours, onBack, onNavigate])

  // aperta da un passo: l'inizio parte (o resta) subito, per le righe del Monitor
  useEffect(() => {
    if (!missione || readOnly) return
    CollaudoService.collaudoBegin({
      body: { voce: item.id, colonna: own, se_manca: true },
    }).catch(() => {
      // senza inizio il server stima l'ora al salvataggio
    })
  }, [missione, readOnly, item.id, own])

  const state = states[item.id]
  const all = COLUMNS.map((c) => state?.[c]).filter(
    (a): a is CollaudoAttempt => !!a,
  )
  const latest = [...all].sort((a, b) => b.prova - a.prova)[0]
  const shown = all.find((a) => a.prova === chosen) ?? latest
  const other: Column = own === "carlo" ? "capo" : "carlo"

  const start = async (motivo: Writing["motivo"], dopoPr: number | null) => {
    setWriting({ motivo, dopoPr, inizio: null })
    try {
      const { data } = await CollaudoService.collaudoBegin({
        body: { voce: item.id, colonna: own, se_manca: !!missione },
      })
      setWriting((w) => (w ? { ...w, inizio: data.inizio } : w))
    } catch {
      // senza inizio il server stima l'ora (salvataggio meno 2 minuti): il modulo resta aperto
    }
  }
  const motivoFor = (
    a: CollaudoAttempt | null | undefined,
  ): Writing["motivo"] =>
    !a ? "prova" : a.esito === "difetto" ? "riprova" : "correzione"

  const panel = (c: Column) => (
    <ColumnPanel
      key={c}
      column={c}
      attempt={state?.[c]}
      giro={viewing.numero}
      own={c === own}
      readOnly={readOnly}
      waiting={writing !== null}
      onStart={() => {
        const a = state?.[c]
        void start(
          motivoFor(a),
          a?.esito === "difetto" ? (a.difetto?.pr ?? null) : null,
        )
      }}
      onOpenShot={(shots, at) => setViewer({ shots, at })}
    />
  )

  return (
    <div className="body" data-testid="collaudo-scheda">
      <div className="shead">
        <button type="button" className="btn g" onClick={onBack}>
          <ChevronLeft aria-hidden className="ic" />
          {backLabel}
        </button>
        <span className="where">
          <span className="mono">{item.id}</span> · {item.g}
        </span>
        <button
          type="button"
          className="icob"
          aria-label="Voce precedente"
          disabled={!neighbours.prev}
          onClick={() => neighbours.prev && onNavigate(neighbours.prev)}
        >
          <ChevronLeft aria-hidden className="ic" />
        </button>
        <button
          type="button"
          className="icob"
          aria-label="Voce successiva"
          disabled={!neighbours.next}
          onClick={() => neighbours.next && onNavigate(neighbours.next)}
        >
          <ChevronRight aria-hidden className="ic" />
        </button>
      </div>
      <div className="sec">
        <h2>{item.elemento}</h2>
        <div className="meta">
          <span className="badge">{item.pagina}</span>
          <span className="badge">{item.tipo}</span>
          <span
            className={`badge${item.esterno === "INVIO" || item.esterno === "CANC" ? " b-difetto" : ""}`}
          >
            Esce dal PC: {LEAVES[item.esterno]}
          </span>
          {group && <span className="badge">{group.nome}</span>}
          {item.tolta && <span className="badge">Voce tolta</span>}
        </div>
        <div className="lab">Passi</div>
        <ol>
          {item.passi.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ol>
        <div className="lab">Atteso</div>
        <div className="atteso">{item.atteso}</div>
        {item.noti && <div className="known">Difetti noti: {item.noti}</div>}
      </div>
      {writing ? (
        <>
          <div className="sumline">
            <span className="colh">{COLUMN_LABEL[other]}</span>
            <OutcomeMark outcome={effective(item, states, other)} long />
            {state?.[other] && (
              <span className="mono">prova {state[other]?.prova}</span>
            )}
            <PrTag pr={state?.[other]?.difetto?.pr} />
          </div>
          <AttemptForm
            voce={item.id}
            colonna={own}
            motivo={writing.motivo}
            dopoPr={writing.dopoPr}
            inizio={writing.inizio}
            others={ids}
            missione={missione}
            onCancel={() => setWriting(null)}
            hasNext={nextTodo !== null}
            onSaved={(a, next) => {
              setWriting(null)
              setChosen(a.prova)
              onSaved(a)
              if (next && nextTodo) onNavigate(nextTodo)
            }}
          />
        </>
      ) : (
        <>
          <p className="sumline" data-testid="collaudo-sintesi">
            {COLUMNS.map((c) => (
              <span key={c}>
                {COLUMN_LABEL[c]}:{" "}
                <OutcomeMark outcome={effective(item, states, c)} />
              </span>
            ))}
          </p>
          <div className="cols">{COLUMNS.map(panel)}</div>
        </>
      )}
      {shown && (
        <MonitorRows
          giro={viewing.numero}
          voce={item.id}
          prova={shown.prova}
          colonna={shown.colonna}
        />
      )}
      <History
        voce={item.id}
        rounds={rounds}
        viewing={viewing.numero}
        count={all.reduce((n, a) => n + a.prova, 0)}
        selected={shown?.prova ?? null}
        onSelect={setChosen}
      />
      {viewer && (
        <ShotViewer
          shots={viewer.shots}
          start={viewer.at}
          onClose={() => setViewer(null)}
        />
      )}
    </div>
  )
}
