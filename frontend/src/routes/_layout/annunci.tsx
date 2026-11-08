import { createFileRoute } from "@tanstack/react-router"

export const Route = createFileRoute("/_layout/annunci")({
  component: Page,
  head: () => ({ meta: [{ title: "Annunci - SearchJob" }] }),
})

function Page() {
  return (
    <div>
      <h1 className="text-2xl">Annunci</h1>
      <p className="text-muted-foreground">
        In arrivo nelle prossime milestone.
      </p>
    </div>
  )
}
