// Lettura e comandi dell'indagine di un annuncio: si rilegge ogni 2 s mentre il lavoro gira.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { type InquiryOut, InquiryService, type InquiryStartIn } from "@/client"
import { K } from "@/lib/queryKeys"
import { TASK_STARTED } from "@/lib/waitTask"

export default function useInquiry(jobId: string) {
  const queryClient = useQueryClient()
  const queryKey = [K.inquiry, jobId]
  // la risposta di una scrittura sostituisce una lettura ancora in volo (errore 317)
  const put = async (data: InquiryOut | null) => {
    await queryClient.cancelQueries({ queryKey })
    queryClient.setQueryData(queryKey, data)
  }
  const query = useQuery({
    queryKey,
    queryFn: () =>
      InquiryService.readInquiry({ path: { job_id: jobId } }).then(
        (r) => (r.data?.status ? r.data : null), // «nessuna indagine» arriva come {}
      ),
    enabled: Boolean(jobId),
    refetchInterval: (q) =>
      q.state.data?.status === "in_corso" ? 2000 : false,
    meta: { errorToast: false },
  })
  const start = useMutation({
    mutationFn: (body: InquiryStartIn) =>
      InquiryService.startInquiry({ path: { job_id: jobId }, body }).then(
        (r) => r.data,
      ),
    onSuccess: (data) => {
      // la barra di stato rilegge subito le attività: da lì parte l'avviso del CAPTCHA
      window.dispatchEvent(new Event(TASK_STARTED))
      return put(data)
    },
    meta: { errorToast: false },
  })
  const remove = useMutation({
    mutationFn: () => InquiryService.deleteInquiry({ path: { job_id: jobId } }),
    onSuccess: async () => {
      start.reset()
      await put(null)
    },
    meta: { errorToast: false },
  })
  // senza un soggetto il server non salva nulla: la rilettura dà `null` e il messaggio resta nella risposta
  const data = query.data ?? start.data ?? null
  return { query, data, start, remove, put }
}
