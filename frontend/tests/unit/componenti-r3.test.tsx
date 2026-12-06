// Componenti base R3: voto e quadrante, scelta della soglia, livelli dei criteri, riquadro con tinta.
// Ogni componente si prova anche vuoto (profilo e preferenze vuoti non rompono nulla) e da tastiera.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { act } from "react"
import { renderToStaticMarkup } from "react-dom/server"
import Box from "../../src/components/Box/Box"
import { nextRadioIndex } from "../../src/components/Common/radioKeys"
import LevelPicker, {
  levelCaption,
} from "../../src/components/Levels/LevelPicker"
import Quadrant, { tickColor } from "../../src/components/Vote/Quadrant"
import VoteThresholdPicker from "../../src/components/Vote/VoteThresholdPicker"
import {
  DEFAULT_VOTE_THRESHOLD,
  minScoreForVote,
  VOTE_LABELS,
  voteFromScore,
  voteLabel,
} from "../../src/lib/vote"
import { mount, registerDom, unregisterDom } from "./dom"

beforeAll(registerDom)
afterAll(unregisterDom)

function press(el: Element, key: string) {
  act(() => {
    el.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }))
  })
}

describe("voto: uguale al backend (backend/tests/jobs/test_vote_levels.py)", () => {
  test("metà in su, tra 1 e 10", () => {
    const cases: [number | null | undefined, number][] = [
      [65, 7],
      [64, 6],
      [0, 1],
      [4, 1],
      [5, 1],
      [6, 1],
      [15, 2],
      [100, 10],
      [95, 10],
      [94, 9],
      [70, 7],
      [null, 1],
      [undefined, 1],
      [-3, 1],
      [140, 10],
    ]
    for (const [score, vote] of cases) expect(voteFromScore(score)).toBe(vote)
  })

  test("il punteggio minimo di un voto ha proprio quel voto", () => {
    for (let vote = 1; vote <= 10; vote++) {
      const low = minScoreForVote(vote)
      expect(voteFromScore(low)).toBe(vote)
      if (low > 0) expect(voteFromScore(low - 1)).toBe(vote - 1)
    }
    expect(minScoreForVote(DEFAULT_VOTE_THRESHOLD)).toBe(65)
  })

  test("dieci parole, dalla più bassa alla più alta", () => {
    expect(VOTE_LABELS).toHaveLength(10)
    expect(voteLabel(1)).toBe("Da evitare")
    expect(voteLabel(10)).toBe("Eccellente")
    expect(voteLabel(0)).toBe("Da evitare") // fuori scala: si riporta nell'intervallo
    expect(voteLabel(99)).toBe("Eccellente")
  })
})

describe("Quadrant", () => {
  const html = (vote: number, decorative = false, size?: number) =>
    renderToStaticMarkup(
      <Quadrant vote={vote} decorative={decorative} size={size} />,
    )

  test("tacche accese: 1-4 spente di tono, 5-6 secondarie, 7-10 piene", () => {
    expect(tickColor(4)).toBe("var(--txd)")
    expect(tickColor(5)).toBe("var(--tx2)")
    expect(tickColor(6)).toBe("var(--tx2)")
    expect(tickColor(7)).toBe("var(--tx)")
    expect(tickColor(10)).toBe("var(--tx)")
    expect(html(6).match(/data-tick="on"/g)).toHaveLength(6)
    expect(html(6).match(/data-tick="off"/g)).toHaveLength(4)
  })

  test("la lancetta è l'unico arancio e c'è sempre", () => {
    for (const v of [1, 5, 10]) {
      const out = html(v)
      expect(out.match(/var\(--acc\)/g)?.length).toBe(2) // lancetta e perno
      expect(out).toContain("data-needle")
    }
  })

  test("il doppio anello c'è solo con il 10", () => {
    expect(html(10)).toContain('data-ring="double"')
    expect(html(9)).not.toContain('data-ring="double"')
  })

  test("misure: riga 20, dettaglio 64; voti fuori scala si riportano nell'intervallo", () => {
    expect(html(7)).toContain('width="20"')
    expect(html(7, false, 64)).toContain('width="64"')
    expect(html(0)).toContain('data-vote="1"')
    expect(html(11)).toContain('data-vote="10"')
    expect(html(Number.NaN)).toContain('data-vote="1"')
  })

  test("a parole per chi non vede; nel pulsante resta muto", () => {
    expect(html(7)).toContain('aria-label="Voto 7 su 10, Buono"')
    const muted = html(7, true)
    expect(muted).toContain('aria-hidden="true"')
    expect(muted).not.toContain("aria-label")
  })
})

describe("VoteThresholdPicker", () => {
  test("dieci pulsanti, uno scelto, il Tab entra nel scelto", () => {
    const out = renderToStaticMarkup(
      <VoteThresholdPicker value={7} onChange={() => {}} />,
    )
    expect(out.match(/role="radio"/g)).toHaveLength(10)
    expect(out.match(/aria-checked="true"/g)).toHaveLength(1)
    expect(out.match(/tabindex="0"/g)).toHaveLength(1)
    expect(out).toContain('aria-label="Voto 7, Buono"')
  })

  test("valore vuoto o fuori scala: nessuno scelto, il primo prende il Tab", () => {
    for (const value of [null, undefined, 0, 11]) {
      const out = renderToStaticMarkup(
        <VoteThresholdPicker value={value} onChange={() => {}} />,
      )
      expect(out).not.toContain('aria-checked="true"')
      expect(out.match(/tabindex="0"/g)).toHaveLength(1)
    }
  })

  test("clic e frecce scelgono; Fine va al 10, con il giro dal 10 al 1", () => {
    const picked: number[] = []
    const { container, unmount } = mount(
      <VoteThresholdPicker value={7} onChange={(v) => picked.push(v)} />,
    )
    const radios = container.querySelectorAll("[role=radio]")
    act(() => (radios[2] as HTMLElement).click())
    press(radios[6], "ArrowRight")
    press(radios[6], "ArrowLeft")
    press(radios[6], "End")
    press(radios[9], "ArrowRight")
    press(radios[0], "Home")
    press(radios[0], "x") // un tasto qualunque non sceglie nulla
    expect(picked).toEqual([3, 8, 6, 10, 1, 1])
    unmount()
  })

  test("spento: nessun pulsante si può usare", () => {
    const out = renderToStaticMarkup(
      <VoteThresholdPicker value={7} onChange={() => {}} disabled />,
    )
    expect(out.match(/disabled=""/g)).toHaveLength(10)
  })
})

describe("LevelPicker", () => {
  const POINTS = [0, 5, 10, 20] as const

  test("quattro livelli con i punti sotto e a parole per il lettore di schermo", () => {
    const out = renderToStaticMarkup(
      <LevelPicker
        label="Quanto conta lo stipendio"
        points={POINTS}
        value={2}
        sign="−"
        onChange={() => {}}
      />,
    )
    for (const name of ["Non conta", "Poco", "Conta", "Molto"])
      expect(out).toContain(name)
    expect(out).toContain("−5")
    expect(out).toContain("−20")
    expect(out).toContain('aria-label="Non conta, nessun effetto"')
    expect(out).toContain('aria-label="Molto, 20 punti"')
    expect(out.match(/aria-checked="true"/g)).toHaveLength(1)
  })

  test("tetto al punteggio: «—» senza tetto, «max 50» con", () => {
    expect(levelCaption(100, "tetto")).toBe("—")
    expect(levelCaption(50, "tetto")).toBe("max 50")
    expect(levelCaption(0, "+")).toBe("0")
    expect(levelCaption(3, "+")).toBe("+3")
    const out = renderToStaticMarkup(
      <LevelPicker
        label="Requisito mancante"
        points={[100, 70, 50, 30]}
        value={0}
        sign="tetto"
        onChange={() => {}}
      />,
    )
    expect(out).toContain('aria-label="Non conta, nessun tetto"')
    expect(out).toContain('aria-label="Poco, punteggio al massimo 70"')
  })

  test("livello vuoto o fuori scala: nessuno scelto, il primo prende il Tab", () => {
    for (const value of [null, undefined, -1, 4]) {
      const out = renderToStaticMarkup(
        <LevelPicker
          label="x"
          points={POINTS}
          value={value}
          onChange={() => {}}
        />,
      )
      expect(out).not.toContain('aria-checked="true"')
      expect(out.match(/tabindex="0"/g)).toHaveLength(1)
    }
  })

  test("frecce e clic scelgono il livello", () => {
    const picked: number[] = []
    const { container, unmount } = mount(
      <LevelPicker
        label="x"
        points={POINTS}
        value={1}
        onChange={(l) => picked.push(l)}
      />,
    )
    const radios = container.querySelectorAll("[role=radio]")
    act(() => (radios[3] as HTMLElement).click())
    press(radios[1], "ArrowRight")
    press(radios[0], "ArrowLeft")
    expect(picked).toEqual([3, 2, 3])
    unmount()
  })
})

describe("radioKeys", () => {
  test("spostamenti con giro, e nulla se non ci sono pulsanti", () => {
    expect(nextRadioIndex("ArrowRight", 3, 4)).toBe(0)
    expect(nextRadioIndex("ArrowUp", 0, 4)).toBe(3)
    expect(nextRadioIndex("Home", 2, 4)).toBe(0)
    expect(nextRadioIndex("End", 0, 4)).toBe(3)
    expect(nextRadioIndex("a", 0, 4)).toBeNull()
    expect(nextRadioIndex("ArrowRight", 0, 0)).toBeNull()
  })
})

describe("Box", () => {
  test("la tinta viene dal titolo del catalogo", () => {
    const out = renderToStaticMarkup(<Box title="Soglia">x</Box>)
    expect(out).toContain("f-sage")
    expect(out).toContain('data-tint="f-sage"')
    expect(renderToStaticMarkup(<Box title="Fonti">x</Box>)).toContain("f-sand")
    expect(
      renderToStaticMarkup(<Box title="Solleciti e scadenze">x</Box>),
    ).toContain("f-ice")
  })

  test("titolo fuori catalogo o `none`: grafite, nessuna tinta", () => {
    expect(renderToStaticMarkup(<Box title="Altro">x</Box>)).not.toContain(
      "data-tint",
    )
    expect(
      renderToStaticMarkup(
        <Box title="Soglia" tint="none">
          x
        </Box>,
      ),
    ).not.toContain("data-tint")
  })

  test("senza titolo né contenuto non si rompe; il titolo dà il nome alla regione", () => {
    expect(renderToStaticMarkup(<Box />)).toContain('data-slot="box"')
    const out = renderToStaticMarkup(
      <Box title="Soglia" actions={<button type="button">Cambia</button>} />,
    )
    expect(out).toContain("aria-labelledby")
    expect(out).toContain("Cambia")
  })
})
