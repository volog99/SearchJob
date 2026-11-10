// Errore di una pagina intera (route che non riesce a renderizzare): riquadro con causa, «Riprova» e il ritorno al Pannello.
import { Link, useRouter } from "@tanstack/react-router"

import { PageError } from "@/components/Common/PageState"
import { Button } from "@/components/ui/button"

export default function ErrorComponent({
  error,
  reset,
}: {
  error?: unknown
  reset?: () => void
}) {
  const router = useRouter()
  return (
    <div
      className="mx-auto flex w-full max-w-2xl flex-col gap-4 p-6"
      data-testid="error-component"
    >
      <PageError
        what="la pagina"
        error={error}
        onRetry={() => {
          reset?.()
          router.invalidate()
        }}
      />
      <Button asChild variant="ghost" className="self-start">
        <Link to="/">Torna al Pannello</Link>
      </Button>
    </div>
  )
}
