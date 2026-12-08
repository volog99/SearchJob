// Adattato da oven-sh/bun/packages/bun-types (MIT): solo le API di `bun:test` usate dai test del progetto,
// così `tsc -p .` controlla anche `tests/` senza aggiungere la dipendenza `@types/bun`. Un'API nuova va aggiunta qui.

interface ImportMeta {
  /** Cartella del file corrente (estensione di Bun). */
  readonly dir: string
}

declare module "bun:test" {
  type Fn = () => unknown

  interface Matchers<R = void> {
    not: Matchers<R>
    resolves: Matchers<Promise<R>>
    rejects: Matchers<Promise<R>>
    toBe(expected: unknown): R
    toEqual(expected: unknown): R
    toStrictEqual(expected: unknown): R
    toMatchObject(expected: object): R
    toContain(expected: unknown): R
    toMatch(expected: string | RegExp): R
    toHaveLength(length: number): R
    toHaveProperty(path: string | string[], value?: unknown): R
    toBeDefined(): R
    toBeUndefined(): R
    toBeNull(): R
    toHaveBeenCalled(): R
    toBeTruthy(): R
    toBeFalsy(): R
    toBeInstanceOf(type: abstract new (...args: never[]) => unknown): R
    toBeGreaterThan(expected: number | bigint): R
    toBeGreaterThanOrEqual(expected: number | bigint): R
    toBeLessThan(expected: number | bigint): R
    toBeLessThanOrEqual(expected: number | bigint): R
    toBeCloseTo(expected: number, numDigits?: number): R
    toThrow(expected?: string | RegExp | Error): R
  }

  interface Test {
    (name: string, fn: Fn, timeout?: number): void
    skip: Test
    only: Test
    todo: (name: string, fn?: Fn) => void
    each<T extends readonly [unknown, ...unknown[]]>(
      table: readonly T[],
    ): (name: string, fn: (...args: T) => unknown) => void
    each<T>(
      table: readonly T[],
    ): (name: string, fn: (arg: T) => unknown) => void
  }

  interface Spy {
    mock: { calls: unknown[][] }
    mockImplementation(fn: (...args: never[]) => unknown): Spy
    mockImplementationOnce(fn: (...args: never[]) => unknown): Spy
    mockRestore(): void
  }
  export function spyOn<T extends object>(object: T, method: keyof T): Spy

  export const test: Test
  export const it: Test
  export const describe: {
    (name: string, fn: () => void): void
    skip: (name: string, fn: () => void) => void
    only: (name: string, fn: () => void) => void
  }
  /** Il secondo argomento è il messaggio mostrato se l'asserzione fallisce. */
  export function expect(actual?: unknown, message?: string): Matchers
  export function beforeAll(fn: Fn): void
  export function afterAll(fn: Fn): void
  export function beforeEach(fn: Fn): void
  export function afterEach(fn: Fn): void
}
