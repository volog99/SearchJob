import { type Task, TasksService } from "@/client"
import { sessionSignal } from "@/lib/cancel"

/** Avvisa il pannello «Attività» che è partito un lavoro. */
export const TASK_STARTED = "searchjob:task-started"

/** Attende la fine di un'operazione in background (polling ogni 1,5 s), passando l'avanzamento. */
export async function waitTask(
  id: string,
  {
    tries = 90,
    label = "L'operazione",
    onProgress,
    stopWhen,
  }: {
    tries?: number
    label?: string
    onProgress?: (t: Task) => void
    /** Esce senza errore quando il task non va più atteso (es. ricerca rimandata di un'ora). */
    stopWhen?: (t: Task) => boolean
  } = {},
): Promise<void> {
  window.dispatchEvent(new Event(TASK_STARTED))
  const signal = sessionSignal() // all'uscita l'attesa si ferma (F14)
  const stopped = () => new Error("Attesa annullata")
  for (let i = 0; i < tries; i++) {
    if (signal.aborted) throw stopped()
    const { data } = await TasksService.getTask({ path: { task_id: id } })
    onProgress?.(data)
    if (data.status === "done" || stopWhen?.(data)) return
    if (data.status === "error")
      throw new Error((data.error ?? `${label} non è riuscita`).split("\n")[0])
    await new Promise<void>((resolve, reject) => {
      const timer = setTimeout(resolve, 1500)
      signal.addEventListener(
        "abort",
        () => {
          clearTimeout(timer)
          reject(stopped())
        },
        { once: true },
      )
    })
  }
  throw new Error(`${label} sta impiegando troppo: riprova più tardi`)
}
