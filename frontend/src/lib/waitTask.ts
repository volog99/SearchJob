import { TasksService } from "@/client"

/** Attende la fine di un'operazione in background (polling ogni 1,5 s). */
export async function waitTask(
  id: string,
  { tries = 90, label = "L'operazione" } = {},
): Promise<void> {
  for (let i = 0; i < tries; i++) {
    const { data } = await TasksService.getTask({ path: { task_id: id } })
    if (data.status === "done") return
    if (data.status === "error")
      throw new Error((data.error ?? `${label} non è riuscita`).split("\n")[0])
    await new Promise((r) => setTimeout(r, 1500))
  }
  throw new Error(`${label} sta impiegando troppo: riprova più tardi`)
}
