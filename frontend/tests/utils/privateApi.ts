// Note: the `PrivateService` is only available when generating the client
// for local environments
import { Agent } from "node:http"
import { PrivateService } from "../../src/client"
import { client } from "../../src/client/client.gen"

client.setConfig({
  baseURL: `${process.env.VITE_API_URL}`,
  // una connessione per richiesta: Node la terrebbe aperta 5 s, quanti il backend, e una riusata mentre il
  // backend la chiude cade con `socket hang up` (docs/ottimizzazione/instabili.md, user-settings)
  httpAgent: new Agent({ keepAlive: false }),
})

export const createUser = async ({
  email,
  password,
}: {
  email: string
  password: string
}) => {
  const response = await PrivateService.createUser({
    body: {
      email,
      password,
      is_verified: true,
      full_name: "Test User",
    },
  })
  return response.data
}

/** Eventi finti del monitor, pubblicati dal bus vero (rotta solo di sviluppo). */
export const monitorDemo = async (
  scenario: "base" | "errore" | "azzera",
  label?: string,
) => {
  await PrivateService.monitorDemo({ body: { scenario, label } })
}
