// Componenti base del rifacimento grafico (spec 2026-11-10 §3, piano M2): varianti, stati e misure.
import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"
import { renderToStaticMarkup } from "react-dom/server"

import { DataTable } from "../../src/components/Common/DataTable"
import EmptyState from "../../src/components/Common/EmptyState"
import StatusBadge from "../../src/components/Common/StatusBadge"
import {
  Alert,
  AlertDescription,
  AlertTitle,
} from "../../src/components/ui/alert"
import { Badge } from "../../src/components/ui/badge"
import { Button } from "../../src/components/ui/button"
import { Card, CardContent } from "../../src/components/ui/card"
import { Input } from "../../src/components/ui/input"
import { LoadingButton } from "../../src/components/ui/loading-button"
import { Progress, Ring } from "../../src/components/ui/progress"
import { Skeleton } from "../../src/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger } from "../../src/components/ui/tabs"
import { fakeClock, mount, registerDom, unregisterDom } from "./dom"

const UI = join(import.meta.dir, "../../src/components/ui")
const src = (name: string) =>
  readFileSync(join(UI, name), "utf8").replace(/\s+/g, " ")

describe("pulsanti", () => {
  test("in attesa: spinner, testo al gerundio, aria-busy e spento", () => {
    const html = renderToStaticMarkup(
      <Button pending pendingLabel="Salvo…">
        Salva
      </Button>,
    )
    expect(html).toContain("Salvo…")
    expect(html).not.toContain(">Salva<")
    expect(html).toContain('aria-busy="true"')
    expect(html).toMatch(/<button[^>]* disabled=""/)
    expect(html).toContain("animate-spin")
  })

  test("non in attesa: nessun aria-busy e testo normale", () => {
    const html = renderToStaticMarkup(
      <Button pending={false} pendingLabel="Salvo…">
        Salva
      </Button>,
    )
    expect(html).toContain(">Salva<")
    expect(html).not.toContain("aria-busy")
    expect(html).not.toMatch(/<button[^>]* disabled=""/)
  })

  test("varianti: secondario con bordo forte, distruttivo tenue, anello di focus e pressione", () => {
    const outline = renderToStaticMarkup(<Button variant="outline">A</Button>)
    expect(outline).toContain("border-border-strong")
    expect(outline).toContain("bg-surface-2")
    const danger = renderToStaticMarkup(
      <Button variant="destructive">Elimina</Button>,
    )
    expect(danger).toContain("bg-destructive-soft")
    expect(danger).toContain("text-destructive")
    const primary = renderToStaticMarkup(<Button>Salva</Button>)
    expect(primary).toContain("bg-primary")
    expect(primary).toContain("focus-visible:ring-2")
    expect(primary).toContain("active:scale-98")
  })

  test("LoadingButton usa lo stato in attesa del pulsante", () => {
    const html = renderToStaticMarkup(
      <LoadingButton loading>Invio</LoadingButton>,
    )
    expect(html).toContain('aria-busy="true"')
    expect(html).toContain("animate-spin")
  })
})

describe("campi", () => {
  test("Input: area di lavoro, bordo forte, 32 px (40 sul telefono), focus primario", () => {
    const html = renderToStaticMarkup(<Input aria-label="Nome" />)
    expect(html).toContain("bg-background")
    expect(html).toContain("border-border-strong")
    expect(html).toMatch(/\bh-8\b/)
    expect(html).toContain("touch:h-10")
    expect(html).toContain("focus-visible:border-primary")
  })
})

describe("badge", () => {
  test("tono AI: scintilla e colore AI tenue", () => {
    const html = renderToStaticMarkup(<Badge tone="ai">Consigliato</Badge>)
    expect(html).toContain("lucide-sparkles")
    expect(html).toContain("bg-ai-soft")
    expect(html).toContain("text-ai")
  })

  test("toni di stato e conteggio in mono", () => {
    expect(renderToStaticMarkup(<Badge tone="success">Ok</Badge>)).toContain(
      "bg-success-soft",
    )
    expect(renderToStaticMarkup(<Badge tone="neutral">Ok</Badge>)).toContain(
      "bg-surface-3",
    )
    const count = renderToStaticMarkup(<Badge variant="count">12</Badge>)
    expect(count).toContain("font-mono")
    expect(count).toContain("tabular-nums")
  })

  test("le varianti vecchie restano e hanno raggio 4 px", () => {
    for (const v of [
      "default",
      "secondary",
      "destructive",
      "outline",
    ] as const) {
      const html = renderToStaticMarkup(<Badge variant={v}>x</Badge>)
      expect(html).toContain("rounded-sm")
      expect(html).not.toContain("rounded-full")
    }
  })
})

describe("badge di stato delle candidature", () => {
  test("colloquio = primario con «Colloquio»", () => {
    const html = renderToStaticMarkup(<StatusBadge status="colloquio" />)
    expect(html).toContain("bg-primary-soft")
    expect(html).toContain("Colloquio")
  })

  test("mappa fissa: inviata info, offerta successo, rifiutata neutro barrato, serve intervento attenzione", () => {
    expect(renderToStaticMarkup(<StatusBadge status="inviata" />)).toContain(
      "bg-info-soft",
    )
    expect(renderToStaticMarkup(<StatusBadge status="offerta" />)).toContain(
      "bg-success-soft",
    )
    const closed = renderToStaticMarkup(<StatusBadge status="rifiutata" />)
    expect(closed).toContain("bg-surface-3")
    expect(closed).toContain("line-through")
    expect(
      renderToStaticMarkup(<StatusBadge status="serve_intervento" />),
    ).toContain("bg-warning-soft")
    expect(
      renderToStaticMarkup(<StatusBadge status="preparazione" />),
    ).toContain("In preparazione")
  })

  test("stato vuoto o sconosciuto: neutro, senza errori", () => {
    const empty = renderToStaticMarkup(<StatusBadge status="" />)
    expect(empty).toContain("bg-surface-3")
    expect(empty).toContain("Senza stato")
    expect(renderToStaticMarkup(<StatusBadge status="boh" />)).toContain("boh")
  })
})

describe("schede", () => {
  test("titolo h2 e azione sulla stessa riga, contenuto subito sotto", () => {
    const html = renderToStaticMarkup(
      <Card title="Prossimi passi" action={<Button size="sm">Apri</Button>}>
        <p>corpo</p>
      </Card>,
    )
    expect(html).toMatch(/<h2[^>]*>Prossimi passi<\/h2><button/)
    expect(html).toContain("rounded-lg")
    expect(html).not.toContain("shadow-sm")
  })

  test("senza titolo resta la scheda classica con CardContent", () => {
    const html = renderToStaticMarkup(
      <Card>
        <CardContent>corpo</CardContent>
      </Card>,
    )
    expect(html).not.toContain("<h2")
    expect(html).toContain("corpo")
  })
})

describe("tabelle", () => {
  const rows = [
    { name: "Alfa", n: 1 },
    { name: "Beta", n: 2 },
    { name: "Gamma", n: 3 },
  ]
  const columns = [
    { accessorKey: "name", header: "Nome" },
    { accessorKey: "n", header: "Numero" },
  ]

  test("intestazioni mute in minuscolo e righe da 40 px", () => {
    const html = renderToStaticMarkup(
      <DataTable columns={columns} data={rows} />,
    )
    expect(
      html.match(/<tbody[^>]*>([\s\S]*)<\/tbody>/)?.[1].match(/<tr/g),
    ).toHaveLength(3)
    expect(html).not.toMatch(/<th[^>]*class="[^"]*\buppercase\b/)
    expect(html).toMatch(/<th[^>]*class="[^"]*text-muted-foreground/)
    expect(html).toMatch(/<tr[^>]*class="[^"]*\bh-10\b/)
  })

  test("senza righe: un testo concreto, nessun errore", () => {
    const html = renderToStaticMarkup(<DataTable columns={columns} data={[]} />)
    expect(html).toContain("Nessuna riga")
  })
})

describe("linguette", () => {
  test("sottolineate: indicatore primario che scorre", () => {
    const html = renderToStaticMarkup(
      <Tabs defaultValue="a" variant="underline">
        <TabsList>
          <TabsTrigger value="a">Tutti</TabsTrigger>
          <TabsTrigger value="b">Scartati</TabsTrigger>
        </TabsList>
      </Tabs>,
    )
    expect(html).toContain("transition-transform")
    expect(html).toContain("bg-primary")
    expect(html).not.toContain("bg-surface-3")
  })

  test("segmentate (predefinite): pillola su superficie 3", () => {
    const html = renderToStaticMarkup(
      <Tabs defaultValue="a">
        <TabsList>
          <TabsTrigger value="a">Tutti</TabsTrigger>
        </TabsList>
      </Tabs>,
    )
    expect(html).toContain("data-[state=active]:bg-surface-3")
    expect(html).not.toContain("transition-transform")
  })
})

describe("stati vuoti", () => {
  test("titolo, una riga e una sola azione", () => {
    const html = renderToStaticMarkup(
      <EmptyState
        title="Nessun annuncio ancora"
        description="Avvia la prima ricerca: ci vogliono 2–3 minuti."
        action={<Button>Avvia la ricerca</Button>}
      />,
    )
    expect(html).toContain("Nessun annuncio ancora")
    expect(html).toContain("ci vogliono 2–3 minuti")
    expect(html.match(/<button/g)).toHaveLength(1)
  })
})

describe("avvisi", () => {
  test("inline: bordo sinistro 3 px del colore di stato, icona, titolo e testo", () => {
    const html = renderToStaticMarkup(
      <Alert variant="destructive">
        <AlertTitle>Ricerca non riuscita</AlertTitle>
        <AlertDescription>Il server non ha risposto.</AlertDescription>
      </Alert>,
    )
    expect(html).toContain("border-l-[3px]")
    expect(html).toContain("border-l-destructive")
    expect(html).toContain("<svg")
    expect(html).toContain('role="alert"')
  })
})

describe("avanzamento", () => {
  test("indeterminato con testo: progressbar senza valore", () => {
    const html = renderToStaticMarkup(
      <Progress indeterminate label="Cerco nuove fonti…" />,
    )
    expect(html).toContain('role="progressbar"')
    expect(html).not.toContain("aria-valuenow")
    expect(html).toContain("Cerco nuove fonti…")
  })

  test("noto: percentuale in mono e barra da 4 px", () => {
    const html = renderToStaticMarkup(<Progress value={40} label="Analizzo" />)
    expect(html).toContain('aria-valuenow="40"')
    expect(html).toMatch(/font-mono[^>]*>40%</)
    expect(html).toMatch(/\bh-1\b/)
  })

  test("anello 16/20 px", () => {
    expect(renderToStaticMarkup(<Ring />)).toContain('width="16"')
    expect(renderToStaticMarkup(<Ring size={20} value={50} />)).toContain(
      'width="20"',
    )
  })
})

describe("finestre e pannelli (sorgenti)", () => {
  test("Dialog max 560 px, Sheet 480 px, ombra solo sui livelli sovrapposti", () => {
    expect(src("dialog.tsx")).toContain("sm:max-w-[560px]")
    expect(src("dialog.tsx")).toContain("shadow-overlay")
    expect(src("sheet.tsx")).toContain("lg:max-w-[480px]")
    expect(src("alert-dialog.tsx")).toContain("sm:max-w-[560px]")
    for (const f of ["button.tsx", "card.tsx", "input.tsx", "badge.tsx"])
      expect(src(f)).not.toMatch(/\bshadow-(xs|sm|md|lg)\b/)
  })
})

describe("skeleton", () => {
  beforeAll(registerDom)
  afterAll(unregisterDom)

  test("compare dopo 200 ms e resta almeno 400 ms (spec 2026-11-11 §4)", () => {
    const clock = fakeClock()
    try {
      const view = mount(<Skeleton className="h-4 w-20" />)
      const count = () =>
        view.container.querySelectorAll("[data-slot=skeleton]").length
      expect(count()).toBe(0)
      clock.advance(199)
      expect(count()).toBe(0)
      clock.advance(1)
      expect(count()).toBe(1)
      view.rerender(<Skeleton className="h-4 w-20" loading={false} />)
      clock.advance(300)
      expect(count()).toBe(1)
      clock.advance(100)
      expect(count()).toBe(0)
      view.unmount()
    } finally {
      clock.restore()
    }
  })

  test("delay 0: subito nel DOM", () => {
    const view = mount(<Skeleton delay={0} />)
    expect(
      view.container.querySelectorAll("[data-slot=skeleton]"),
    ).toHaveLength(1)
    expect(view.container.innerHTML).toContain("animate-shimmer")
    view.unmount()
  })
})
