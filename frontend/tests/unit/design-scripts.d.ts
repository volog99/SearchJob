// Tipi dei script di scripts/design/*.mjs importati dai test unitari.
declare module "*/design/contrasti.mjs" {
  export type Riga = {
    label: string
    a: string
    b: string
    r: number
    min: number
    ok: boolean
  }
  export const PAIRS: [string, string, string, number][]
  export function readTokens(css: string): Record<string, string>
  export function misura(
    tokens: Record<string, string>,
    pairs?: [string, string, string, number][],
  ): { missing: string[]; rows: Riga[]; bad: number }
}
declare module "*/design/colori.mjs" {
  export function scan(srcDir: string): {
    violations: { file: string; line: number; regola: string; testo: string }[]
    exceptions: { file: string; line: number; motivo: string }[]
  }
}
declare module "*/design/confronta.mjs" {
  export function confronta(
    a: Uint8Array,
    b: Uint8Array,
    width: number,
    height: number,
  ): { diversi: number; percentuale: number; differenza: Uint8Array }
  export function riga(
    pagina: string,
    riferimento: string | null,
    percentuale: number | null,
  ): string
}
