// Stato della missione e dei passi: sempre forma e parola, mai solo il colore.
import {
  Ban,
  Check,
  CircleDashed,
  CircleDot,
  CircleHelp,
  CircleX,
  Minus,
  OctagonAlert,
  Pause,
  RotateCcw,
  SkipForward,
  Trash2,
  X,
} from "lucide-react"
import type { ComponentType } from "react"

import {
  type Mission,
  STATUS_LABEL,
  STEP_LABEL,
  type StepStatus,
} from "./missionModel"

type Icon = ComponentType<{ className?: string }>

// Ferma, Con difetti e Manca il verdetto sono la stessa famiglia (spec): stesso riquadro, colore «attenzione».
const STATUS: Record<Mission["stato"], [Icon, string]> = {
  da_riprovare: [RotateCcw, "wa"],
  fallita: [CircleX, "er"],
  con_difetti: [OctagonAlert, "wa"],
  riuscita: [Check, "ok"],
  manca_verdetto: [CircleHelp, "wa"],
  ferma: [Pause, "wa"],
  in_corso: [CircleDot, "info"],
  da_fare: [CircleDashed, "idle"],
}

const STEP: Record<StepStatus, [Icon, string]> = {
  ok: [Check, "ok"],
  difetto: [X, "er"],
  da_riprovare: [RotateCcw, "wa"],
  attesa: [Pause, "info"],
  bloccata: [Ban, "wa"],
  saltata: [SkipForward, "idle"],
  tolta: [Trash2, "idle"],
  vuoto: [CircleDashed, "idle"],
  non_presente: [Minus, "idle"],
}

export default function StatusBadge({ stato }: { stato: Mission["stato"] }) {
  const [Glyph, tone] = STATUS[stato]
  return (
    <span className={`mstate t-${tone}`} data-testid="collaudo-stato">
      <Glyph aria-hidden className="ic" />
      {STATUS_LABEL[stato]}
    </span>
  )
}

export function StepMark({
  stato,
  word = false,
}: {
  stato: StepStatus
  word?: boolean
}) {
  const [Glyph, tone] = STEP[stato]
  return (
    <span className={`smark t-${tone}`} title={STEP_LABEL[stato]}>
      <Glyph aria-hidden className="ic" />
      <span className={word ? undefined : "sr"}>{STEP_LABEL[stato]}</span>
    </span>
  )
}
