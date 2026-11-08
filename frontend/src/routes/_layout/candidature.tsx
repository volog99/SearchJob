import { createFileRoute } from "@tanstack/react-router"

export const Route = createFileRoute("/_layout/candidature")({
  component: Page,
  head: () => ({ meta: [{ title: "Candidature - SearchJob" }] }),
})

function Page() {
  return (
    <div>
      <h1 className="text-2xl">Candidature</h1>
      <p className="text-muted-foreground">
        In arrivo nelle prossime milestone.
      </p>
    </div>
  )
}
