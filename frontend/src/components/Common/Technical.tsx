// Mostra il contenuto solo con «Mostra dettagli tecnici» acceso (token, nomi tecnici, stato del sistema).
import type { ReactNode } from "react"

import useExpert from "@/hooks/useExpert"

export default function Technical({ children }: { children: ReactNode }) {
  return useExpert() ? children : null
}
