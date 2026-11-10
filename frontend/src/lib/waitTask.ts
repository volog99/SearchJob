import { type Task, TasksService } from "@/client"

/** Avvisa il pannello «Attività» che è partito un lavoro. */
export const TASK_STARTED = "searchjob:task-started"

/** Attende la fine di un'operazione in background (polling ogni 1,5 s), passando l'avanzamento. */
export async function waitTask(
  id: string,
  {
    tries = 90,
    label = "L'operazione",
    onProgress,
  }: { tries?: number; label?: string; onProgress?: (t: Task) => void } = {},
): Promise<void> {
  window.dispatchEvent(new Event(TASK_STARTED))
  for (let i = 0; i < tries; i++) {
    const { data } = await TasksService.getTask({ path: { task_id: id } })
    onProgress?.(data)
    if (data.status === "done") return
    if (data.status === "error")
      throw new Error((data.error ?? `${label} non è riuscita`).split("\n")[0])
    await new Promise((r) => setTimeout(r, 1500))
  }
  throw new Error(`${label} sta impiegando troppo: riprova più tardi`)
}
