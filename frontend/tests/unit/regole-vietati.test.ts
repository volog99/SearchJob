// Forme vietate dal registro degli errori (docs/ottimizzazione/errori.md): il numero nel nome del test è quello
// della regola. Si leggono i testi, non i tipi: forme insolite sfuggono. Ogni controllo ha il caso dell'errore
// originale e uno lecito.
import { describe, expect, test } from "bun:test"
import { readdirSync, readFileSync } from "node:fs"
import { join } from "node:path"

const ROOT = join(import.meta.dir, "../..")
type Source = readonly [string, string]

const sources = (dir: string, skip: RegExp = /^$/): Source[] =>
  (readdirSync(join(ROOT, dir), { recursive: true }) as string[])
    .map((f) => f.replaceAll("\\", "/"))
    .filter((f) => /\.tsx?$/.test(f) && !skip.test(f))
    .map((f) => [f, readFileSync(join(ROOT, dir, f), "utf8")] as const)

const app = sources("src", /^client\/|^components\/ui\/|\.gen\.ts$/)
const e2e = sources("tests", /^unit\//)
// questo file contiene gli errori scritti apposta
const unit = sources("tests/unit", /^regole-vietati/)

const lineOf = (text: string, index: number) =>
  text.slice(0, index).split("\n").length

const matches = (text: string, pattern: RegExp): number[] =>
  [...text.matchAll(pattern)].map((m) => lineOf(text, m.index))

const bad = (files: Source[], check: (text: string) => number[]): string[] =>
  files.flatMap(([name, text]) => check(text).map((l) => `${name}:${l}`))

const cnFromCn = (t: string) => matches(t, /from ["']cn["']/g)
const capitalized = (t: string) => matches(t, /\bcapitalize\(/g)
const emptyRef = (t: string) => matches(t, /\buseRef<[^()]*>\(\s*\)/g)
const testGlobals = (t: string) =>
  matches(
    t,
    /export (?:default )?(?:async )?(?:function|const) (?:describe|test|it|expect)\b/g,
  )
const rawDate = (t: string) =>
  matches(t, /new Date\((?![`)])[^()]*\)\s*\.toLocale\w*String\(/g)
const bunInUnitTests = (t: string) => matches(t, /\bBun\./g)
const spreadClient = (t: string) => matches(t, /\.\.\.\s*\w+Service\b/g)

/** 123: `Number(e.target.value)` fuori da un `<select>` (un campo libero con testo non valido dà NaN). */
const typedNumberMissing = (text: string): number[] =>
  [...text.matchAll(/Number\((?:e|event)\.target\.value\)/g)]
    .filter((m) => {
      const before = text.slice(0, m.index)
      const free = Math.max(
        ...["<input", "<Input", "<textarea", "<Textarea"].map((t) =>
          before.lastIndexOf(t),
        ),
      )
      const select = before.lastIndexOf("<select")
      return select < 0 || free > select
    })
    .map((m) => lineOf(text, m.index))

/** 247: nei file di rotta niente `z.object()` (resterebbe nel pezzo d'ingresso). */
const schemaInRoute = (t: string) => matches(t, /\bz\.object\(/g)

/** Il testo della chiamata che comincia alla parentesi in `from`. */
function call(source: string, from: number): string {
  let depth = 0
  for (let i = from; i < source.length; i++) {
    if (source[i] === "(") depth++
    if (source[i] === ")" && --depth === 0) return source.slice(from, i + 1)
  }
  return source.slice(from)
}

/** 321: la mutazione di cui si legge `isSuccess` non restituisce `invalidateQueries` da `onSettled`. */
function settledDelaysSuccess(text: string): number[] {
  return [...text.matchAll(/const (\w+) = useMutation\(/g)]
    .filter((m) => {
      const body = call(text, m.index + m[0].length - 1)
      return (
        !body.includes("regole: ok") &&
        new RegExp(`\\b${m[1]}\\.isSuccess\\b`).test(text) &&
        /onSettled:\s*(?:async\s*)?\(\)\s*=>\s*(?!\{|void\b)[\w.]*invalidateQueries/.test(
          body,
        )
      )
    })
    .map((m) => lineOf(text, m.index))
}

/** 533: un componente nostro non ha prop `role` o `aria-*` (biome le tratta come attributi HTML e le toglie). */
function ariaPropOnOwnComponent(text: string): number[] {
  const own = new Set(
    [
      ...text.matchAll(
        /import\s*\{([^}]*)\}\s*from\s*"(?:\.\.?\/|@\/components\/(?!ui\/))[^"]*"/g,
      ),
    ].flatMap((m) => m[1].split(",").map((n) => n.trim())),
  )
  return [...text.matchAll(/<([A-Z]\w*)\b[^<>]*?\s(?:role|aria-[a-z]+)=/g)]
    .filter((m) => own.has(m[1]))
    .map((m) => lineOf(text, m.index))
}

/** 226: ogni indirizzo simulato in un E2E è una rotta che l'API ha davvero. */
const API = [
  ...readFileSync(join(ROOT, "src/client/sdk.gen.ts"), "utf8").matchAll(
    /url: '([^']+)'/g,
  ),
].map((m) => m[1])

/** Pezzo per pezzo: `*` e i parametri `{…}` valgono un pezzo; `**` e `${…}` tutto il resto. */
function sameRoute(mock: string, url: string): boolean {
  const a = mock.split("/")
  const b = url.split("/")
  for (let i = 0; i < a.length; i++) {
    if (a[i] === "**" || a[i].startsWith("${path")) return b.length > i
    if (i >= b.length) return false
    const wild = a[i] === "*" || a[i].startsWith("${") || b[i].startsWith("{")
    // `search*` e `cleanup**`: l'ultimo pezzo seguito dalla query o da altro
    const open = a[i].endsWith("*") && a[i].replace(/\*+$/, "") === b[i]
    if (!wild && !open && a[i] !== b[i]) return false
  }
  return a.length === b.length
}

function unknownRoutes(text: string, api: string[] = API): number[] {
  return [...text.matchAll(/\.route\(\s*(["'`])\*\*(\/api\/[^"'`]*)\1/g)]
    .filter((m) => {
      const path = m[2].replace(/\?.*$/, "")
      return !api.some((url) => sameRoute(path, url))
    })
    .map((m) => lineOf(text, m.index))
}

/** 191: un valore sentinella scelto nei test (`__manage__`) esiste ancora nell'interfaccia. */
const goneSentinels = (text: string, ui: string): number[] =>
  [...text.matchAll(/selectOption\(\s*["'](__\w+__)["']/g)]
    .filter((m) => !ui.includes(m[1]))
    .map((m) => lineOf(text, m.index))

const scripts: Record<string, string> = JSON.parse(
  readFileSync(join(ROOT, "package.json"), "utf8"),
).scripts

describe("forme vietate nell'interfaccia", () => {
  test("i controlli trovano i file", () => {
    expect(app.length).toBeGreaterThan(100)
    expect(e2e.length).toBeGreaterThan(40)
    expect(unit.length).toBeGreaterThan(30)
    expect(API.length).toBeGreaterThan(100)
  })

  test("54 e 207: la build rigenera le rotte prima di tsc", () => {
    expect(scripts.build).toMatch(/routes\.mjs && .*tsc /)
  })

  test("222 e 243: nessuno script lancia biome con --unsafe", () => {
    expect(
      Object.entries(scripts).filter(([, s]) => s.includes("--unsafe")),
    ).toEqual([])
    expect(scripts.lint).not.toContain("--write")
  })

  test("87: cn si importa da @/lib/utils", () => {
    expect(cnFromCn('import { cn } from "cn"')).toEqual([1])
    expect(cnFromCn('import { cn } from "@/lib/utils"')).toEqual([])
    expect(bad(sources("src"), cnFromCn)).toEqual([])
  })

  test("123: i numeri scritti a mano passano da typedNumber", () => {
    expect(
      typedNumberMissing(
        "<Input onChange={(e) => set(Number(e.target.value))}",
      ),
    ).toEqual([1])
    expect(
      typedNumberMissing(
        "<select onChange={(e) => set(Number(e.target.value))}",
      ),
    ).toEqual([])
    expect(bad(app, typedNumberMissing)).toEqual([])
  })

  test("134: i nomi da mostrare non si ricavano dall'id con la maiuscola", () => {
    expect(capitalized("label={capitalize(provider.id)}")).toEqual([1])
    expect(capitalized('className="capitalize"')).toEqual([])
    expect(bad(app, capitalized)).toEqual([])
  })

  test("164: le date del server si mostrano con lib/dates", () => {
    expect(
      rawDate('new Date(c.expires_at).toLocaleDateString("it-IT")'),
    ).toEqual([1])
    // biome-ignore lint/suspicious/noTemplateCurlyInString: testo di prova per la regola
    expect(rawDate("new Date(`${day}T12:00:00`).toLocaleDateString()")).toEqual(
      [],
    )
    expect(rawDate("formatDate(c.expires_at)")).toEqual([])
    expect(bad(app, rawDate)).toEqual([])
  })

  test("206: useRef ha sempre un valore iniziale", () => {
    expect(emptyRef("const r = React.useRef<number>()")).toEqual([1])
    expect(emptyRef("useRef<number | undefined>(undefined)")).toEqual([])
    expect(bad(app, emptyRef)).toEqual([])
  })

  test("247: nessuno schema nei file di rotta", () => {
    expect(schemaInRoute("const s = z.object({})")).toEqual([1])
    const routes = app.filter(([n]) => n.startsWith("routes/"))
    expect(routes.length).toBeGreaterThan(10)
    expect(bad(routes, schemaInRoute)).toEqual([])
  })

  test("321: onSettled non ritarda l'isSuccess che l'interfaccia legge", () => {
    const wrong = `const send = useMutation({
  onSettled: () => qc.invalidateQueries({ queryKey: k }),
})
if (send.isSuccess) {}`
    const right = `const send = useMutation({
  onSettled: () => {
    void qc.invalidateQueries({ queryKey: k })
  },
})
if (send.isSuccess) {}`
    expect(settledDelaysSuccess(wrong)).toEqual([1])
    expect(settledDelaysSuccess(right)).toEqual([])
    expect(bad(app, settledDelaysSuccess)).toEqual([])
  })

  test("393: nessuna esportazione con il nome di un globale di test", () => {
    expect(testGlobals("export function describe() {}")).toEqual([1])
    expect(testGlobals("export function describeRole() {}")).toEqual([])
    expect(bad(app, testGlobals)).toEqual([])
  })

  test("533: niente prop role o aria-* sui componenti nostri", () => {
    const wrong = `import { AiCost } from "@/components/Common/AiCost"
const x = <AiCost role="copywriter" />`
    const right = `import { Check } from "lucide-react"
const x = <Check aria-label="Scelto" />`
    expect(ariaPropOnOwnComponent(wrong)).toEqual([2])
    expect(ariaPropOnOwnComponent(right)).toEqual([])
    expect(bad(app, ariaPropOnOwnComponent)).toEqual([])
  })

  test("568: nei test unitari i file si leggono con node:fs", () => {
    expect(bunInUnitTests("await Bun.file(path).text()")).toEqual([1])
    expect(bad(unit, bunInUnitTests)).toEqual([])
  })

  test("610: i metodi del client non si salvano con lo spread", () => {
    expect(spreadClient("const o = { ...JobAttachmentsService }")).toEqual([1])
    expect(spreadClient("const o = { list: JobService.list }")).toEqual([])
    expect(bad([...unit, ...e2e], spreadClient)).toEqual([])
  })

  test("226: gli indirizzi simulati negli E2E esistono nell'API", () => {
    const api = ["/api/v1/profiles/x/address-book"]
    expect(
      unknownRoutes('page.route("**/api/v1/profiles/*/contacts", f)', api),
    ).toEqual([1])
    expect(
      unknownRoutes('page.route("**/api/v1/profiles/*/address-book", f)', api),
    ).toEqual([])
    expect(bad(e2e, unknownRoutes)).toEqual([])
  })

  test("191: le opzioni sentinella scelte nei test ci sono ancora", () => {
    const choose = 'await select.selectOption("__new__")'
    expect(goneSentinels(choose, 'value="__manage__"')).toEqual([1])
    expect(goneSentinels(choose, 'value="__new__"')).toEqual([])
    const ui = app.map(([, t]) => t).join("\n")
    expect(bad(e2e, (t) => goneSentinels(t, ui))).toEqual([])
  })
})
