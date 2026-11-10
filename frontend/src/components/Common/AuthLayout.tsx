// Pagine di accesso (grafica 2026-11-10 §6): una colonna da 400 px; da `lg` una fascia a sinistra con tre righe di stato.
import { Lock, ShieldCheck, Tag } from "lucide-react"
import type { ReactNode } from "react"

import { Logo } from "@/components/Common/Logo"

const VERSION = import.meta.env.VITE_APP_VERSION || "sviluppo"

const STATUS: [typeof Lock, string][] = [
  [Lock, "Tutto resta su questo computer"],
  [ShieldCheck, "Nessun dato va all'AI senza pseudonimi"],
  [Tag, `Versione ${VERSION}`],
]

export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-svh lg:grid-cols-2">
      <aside className="hidden flex-col justify-between border-r bg-card p-10 lg:flex">
        <Logo variant="full" className="text-xl" asLink={false} />
        <ul className="flex flex-col gap-3 text-sm text-foreground-secondary">
          {STATUS.map(([Icon, text]) => (
            <li key={text} className="flex items-center gap-3">
              <Icon className="size-4 shrink-0 text-muted-foreground" />
              {text}
            </li>
          ))}
        </ul>
      </aside>
      <div className="flex flex-col items-center justify-center p-6 md:p-10">
        <div className="flex w-full max-w-[400px] flex-col gap-8 animate-rise">
          <Logo
            variant="full"
            className="text-[32px] leading-none lg:hidden"
            asLink={false}
          />
          {children}
        </div>
      </div>
    </div>
  )
}

/** Titolo e riga di aiuto in testa al modulo. */
export function AuthHeading({ title, lead }: { title: string; lead?: string }) {
  return (
    <div className="flex flex-col gap-1">
      <h1 className="text-2xl leading-[30px] font-semibold tracking-[-0.02em]">
        {title}
      </h1>
      {lead && <p className="text-[13px] text-muted-foreground">{lead}</p>}
    </div>
  )
}
