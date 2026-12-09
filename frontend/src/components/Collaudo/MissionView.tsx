// Una missione aperta: da 880 px due colonne (intestazione e passi a sinistra, passo scelto a destra); sotto,
// passi a fisarmonica. La disposizione segue la larghezza reale della finestra.
import { ChevronDown, ChevronLeft, ChevronRight } from "lucide-react"
import { useEffect, useRef, useState } from "react"

import { type CollaudoAttempt, CollaudoService } from "@/client"
import DefectPr from "./DefectPr"
import MissionHeader from "./MissionHeader"
import {
  composition,
  defaultSelection,
  type Mission,
  ownerLabel,
  tester,
} from "./missionModel"
import { COLUMN_LABEL, type Column, type Item } from "./model"
import { StepMark } from "./StatusBadge"
import StepPanel from "./StepPanel"
import VerdictBox from "./VerdictBox"

export const WIDE = "(min-width: 880px)"

function useWide() {
  const [wide, setWide] = useState(() => window.matchMedia(WIDE).matches)
  useEffect(() => {
    const media = window.matchMedia(WIDE)
    const onChange = () => setWide(media.matches)
    onChange()
    media.addEventListener("change", onChange)
    return () => media.removeEventListener("change", onChange)
  }, [])
  return wide
}

export default function MissionView({
  mission,
  position,
  total,
  items,
  own,
  readOnly,
  hidden,
  onBack,
  onMove,
  onSaved,
  onChanged,
  onOpenSheet,
}: {
  mission: Mission
  /** Posto della missione nell'elenco (da 1). */
  position: number
  total: number
  items: Item[]
  own: Column
  readOnly: boolean
  /** La scheda di una voce è aperta sopra. */
  hidden: boolean
  onBack: () => void
  onMove: (delta: -1 | 1) => void
  onSaved: (a: CollaudoAttempt) => void
  onChanged: () => void
  onOpenSheet: (voce: string) => void
}) {
  const wide = useWide()
  // a fisarmonica, con il titolo grande scorso via, lo ripete la barra (mai insieme: requisito 6)
  const [scrolled, setScrolled] = useState(false)
  // cambiando disposizione lo scorrimento riparte da capo
  const [scrolledWide, setScrolledWide] = useState(wide)
  if (scrolledWide !== wide) {
    setScrolledWide(wide)
    setScrolled(false)
  }
  // null: si segue il passo di turno, che avanza da solo dopo un esito
  const [picked, setPicked] = useState<number | "verdetto" | "chiuso" | null>(
    null,
  )
  const [start, setStart] = useState<{ voce: string; at: string } | null>(null)
  const auto = defaultSelection(mission, own)
  const selected = picked ?? auto
  const m = mission.missione
  // a fisarmonica ciò che si apre si porta in vista; il verdetto anche all'apertura (requisito 5)
  const narrow = useRef<HTMLDivElement>(null)
  const reveal = picked !== null || selected === "verdetto" ? selected : null
  useEffect(() => {
    if (wide || reveal === null) return
    narrow.current
      ?.querySelector("li.open")
      ?.scrollIntoView({ block: "nearest" })
  }, [wide, reveal])

  // l'inizio del passo di turno serve al Monitor; riaprire non lo sposta (`se_manca`)
  const turn = readOnly ? null : (tester(mission, own)?.di_turno ?? null)
  useEffect(() => {
    if (!turn) return
    let alive = true
    CollaudoService.collaudoBegin({
      body: { voce: turn, colonna: own, se_manca: true },
    })
      .then((r) => alive && setStart({ voce: turn, at: r.data.inizio }))
      .catch(() => {
        // senza inizio il server stima l'ora al salvataggio
      })
    return () => {
      alive = false
    }
  }, [turn, own])

  useEffect(() => {
    if (hidden) return
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement
      // un modulo aperto o un campo con del testo non si perdono con Esc
      if (e.key !== "Escape" || t.closest("form, input, textarea, select"))
        return
      onBack()
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [hidden, onBack])

  const saved = (a: CollaudoAttempt) => {
    // dopo una prima prova si passa al turno successivo; dopo una riprova o correzione si resta a vedere l'esito
    setPicked(
      a.motivo === "prova"
        ? null
        : mission.passi.findIndex((s) => s.voce === a.voce),
    )
    onSaved(a)
  }

  const panel = (index: number, compact: boolean) => (
    <StepPanel
      key={`${m.id}:${m.passi?.[index]?.voce}`}
      mission={mission}
      index={index}
      step={m.passi![index]}
      item={items.find((i) => i.id === m.passi?.[index]?.voce)}
      own={own}
      readOnly={readOnly}
      inizio={start && start.voce === m.passi?.[index]?.voce ? start.at : null}
      others={items.map((i) => i.id)}
      compact={compact}
      hidden={hidden}
      onSaved={saved}
      onOpenSheet={onOpenSheet}
    />
  )
  const verdict = (
    <VerdictBox
      key={m.id}
      mission={mission}
      own={own}
      readOnly={readOnly}
      onSaved={() => {
        setPicked("verdetto")
        onChanged()
      }}
    />
  )
  const toggle = (what: number | "verdetto") =>
    setPicked(!wide && selected === what ? "chiuso" : what)

  const steps = (
    <div className="steps">
      <div className="stepsh">
        <h2>Passi</h2>
        <span>{composition(mission.passi)}</span>
      </div>
      <ol>
        {(m.passi ?? []).map((step, i) => {
          const s = mission.passi[i]
          const open = selected === i
          return (
            <li key={step.voce} className={open ? "open" : undefined}>
              <button
                type="button"
                className="srow"
                data-testid="collaudo-riga-passo"
                data-voce={step.voce}
                aria-current={wide && open ? "step" : undefined}
                aria-expanded={wide ? undefined : open}
                onClick={() => toggle(i)}
              >
                <span className="num">{i + 1}</span>
                <span className="mono sv">{step.voce}</span>
                <span className="sel-name">
                  {items.find((x) => x.id === step.voce)?.elemento ?? ""}
                  {s.colonna !== own && (
                    <span className="whotag">{COLUMN_LABEL[s.colonna]}</span>
                  )}
                </span>
                <StepMark stato={s.stato} />
                {!wide && <ChevronDown aria-hidden className="ic chev" />}
              </button>
              {(s.stato === "difetto" || s.stato === "da_riprovare") &&
                (wide || !open) && (
                  <div className="sdef">
                    <DefectPr
                      gravita={s.gravita}
                      pr={s.pr}
                      owner={ownerLabel(mission, s.colonna, own)}
                    />
                  </div>
                )}
              {!wide && open && panel(i, true)}
            </li>
          )
        })}
        <li className={selected === "verdetto" ? "open" : undefined}>
          <button
            type="button"
            className="srow vrow"
            data-testid="collaudo-riga-verdetto"
            aria-current={wide && selected === "verdetto" ? "step" : undefined}
            aria-expanded={wide ? undefined : selected === "verdetto"}
            onClick={() => toggle("verdetto")}
          >
            <span className="sel-name">Verdetto finale</span>
            {!wide && <ChevronDown aria-hidden className="ic chev" />}
          </button>
          {!wide && selected === "verdetto" && verdict}
        </li>
      </ol>
    </div>
  )

  return (
    <div className="mission" data-testid="collaudo-aperta" hidden={hidden}>
      <div className="shead">
        <button type="button" className="btn g" onClick={onBack}>
          <ChevronLeft aria-hidden className="ic" />
          Missioni
        </button>
        <span className="where">
          <span className="mono">{m.id}</span>
          {!wide && scrolled && ` · ${m.titolo || m.id}`}
        </span>
        <span className="where pos">
          {position} di {total}
        </span>
        <button
          type="button"
          className="icob"
          aria-label="Missione precedente"
          disabled={position <= 1}
          onClick={() => onMove(-1)}
        >
          <ChevronLeft aria-hidden className="ic" />
        </button>
        <button
          type="button"
          className="icob"
          aria-label="Missione successiva"
          disabled={position >= total}
          onClick={() => onMove(1)}
        >
          <ChevronRight aria-hidden className="ic" />
        </button>
      </div>
      {wide ? (
        <div className="mcols">
          <div className="mleft" data-testid="collaudo-colonna-passi">
            <MissionHeader mission={mission} own={own} />
            {steps}
          </div>
          <div className="mright" data-testid="collaudo-colonna-passo">
            {typeof selected === "number" && m.passi?.[selected]
              ? panel(selected, false)
              : verdict}
          </div>
        </div>
      ) : (
        <div
          className="mnarrow"
          ref={narrow}
          onScroll={(e) => {
            const box = e.currentTarget
            const title = box.querySelector("h1")
            setScrolled(
              !!title &&
                title.getBoundingClientRect().bottom <=
                  box.getBoundingClientRect().top,
            )
          }}
        >
          <MissionHeader mission={mission} own={own} />
          {steps}
        </div>
      )}
    </div>
  )
}
