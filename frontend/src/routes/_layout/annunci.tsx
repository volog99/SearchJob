import { useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"

import { ApplicationsService, JobsService } from "@/client"
import AddJobDialog from "@/components/Jobs/AddJobDialog"
import JobCard from "@/components/Jobs/JobCard"
import useActiveProfile from "@/hooks/useActiveProfile"

export const Route = createFileRoute("/_layout/annunci")({
  component: Annunci,
  head: () => ({ meta: [{ title: "Annunci - SearchJob" }] }),
})

function Annunci() {
  const { active } = useActiveProfile()
  const id = active?.id ?? ""
  const jobs = useQuery({
    queryKey: ["jobs", id],
    queryFn: () =>
      JobsService.listJobs({ path: { profile_id: id } }).then((r) => r.data),
    enabled: Boolean(id),
  })
  const apps = useQuery({
    queryKey: ["applications", id],
    queryFn: () =>
      ApplicationsService.listApplications({ path: { profile_id: id } }).then(
        (r) => r.data,
      ),
    enabled: Boolean(id),
  })
  if (!active) return <p>Crea prima un profilo.</p>
  const sent = new Map(
    (apps.data ?? [])
      .filter((a) => a.status !== "serve_intervento")
      .map((a) => [a.job_id, a.status]),
  )
  const visible = (jobs.data ?? []).filter(
    (j) =>
      j.match?.status !== "scartato" &&
      !(j.match?.excluded_reasons ?? []).length,
  )
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold">Annunci</h1>
        <p className="text-muted-foreground">
          Incolla un annuncio: lo analizziamo e ti diciamo quanto è adatto a te.
        </p>
      </div>
      <AddJobDialog profileId={id} />
      <h2 className="text-xl font-semibold">Annunci proposti</h2>
      {visible.length === 0 && (
        <p className="text-sm text-muted-foreground">Nessun annuncio ancora.</p>
      )}
      {visible.map((item) => (
        <JobCard
          key={item.job.id}
          item={item}
          profileId={id}
          applied={sent.get(item.job.id ?? "")}
        />
      ))}
    </div>
  )
}
