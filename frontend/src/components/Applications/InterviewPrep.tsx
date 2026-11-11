import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { ApplicationsService } from "@/client"
import InterviewSimulation from "@/components/Assistant/InterviewSimulation"
import AiCost from "@/components/Common/AiCost"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { waitTask } from "@/lib/waitTask"

type Prep = {
  azienda?: { cosa_fa?: string | null }
  domande?: {
    domanda: string
    perche: string
    traccia?: string | null
    storia?: string | null
  }[]
  punti_forti?: string[]
  lacune?: string[]
  stipendio?: { domande: string[]; nota: string }
}

export default function InterviewPrep({ appId }: { appId: string }) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const prep = useQuery({
    queryKey: [K.prep, appId],
    queryFn: () =>
      ApplicationsService.readInterviewPrep({
        path: { application_id: appId },
      }).then((r) => r.data),
  })
  const make = useMutation({
    mutationFn: async () => {
      const res = await ApplicationsService.requestInterviewPrep({
        path: { application_id: appId },
      })
      await waitTask(res.data.id ?? "", { label: "La preparazione" })
    },
    onError: (e: Error) => showErrorToast(e.message),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.prep, appId] }),
  })
  const data = (prep.data?.data ?? null) as Prep | null
  return (
    <div className="flex flex-col gap-2 text-sm">
      <div className="flex items-center gap-2">
        <b>Preparazione al colloquio</b>
        <Button
          size="sm"
          variant="outline"
          onClick={() => make.mutate()}
          disabled={make.isPending}
        >
          {make.isPending ? "Preparo…" : data ? "Rigenera" : "Prepara"}
        </Button>
        <AiCost aiRole="coach_colloquio" />
        <InterviewSimulation appId={appId} />
      </div>
      {data && (
        <>
          {data.azienda?.cosa_fa && <p>Azienda: {data.azienda.cosa_fa}</p>}
          {!!data.lacune?.length && (
            <p className="text-warning">
              Da preparare: {data.lacune.join(", ")}
            </p>
          )}
          {data.stipendio && (
            <div data-testid="parlare-stipendio">
              <b>Parlare di stipendio</b>
              <p className="text-muted-foreground">{data.stipendio.nota}</p>
              <ul className="list-disc pl-5">
                {data.stipendio.domande.map((q) => (
                  <li key={q}>{q}</li>
                ))}
              </ul>
            </div>
          )}
          {!!data.punti_forti?.length && (
            <p className="text-success">
              Punti forti: {data.punti_forti.join(", ")}
            </p>
          )}
          <ol className="ml-5 list-decimal">
            {(data.domande ?? []).map((d) => (
              <li key={d.domanda}>
                <b>{d.domanda}</b>{" "}
                <span className="text-muted-foreground">({d.perche})</span>
                {d.traccia && <div>Spunto: {d.traccia}</div>}
                {d.storia && <div>Storia da raccontare: {d.storia}</div>}
              </li>
            ))}
          </ol>
        </>
      )}
    </div>
  )
}
