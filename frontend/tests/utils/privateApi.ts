// Note: the `PrivateService` is only available when generating the client
// for local environments
import { PrivateService } from "../../src/client"
import { client } from "../../src/client/client.gen"

client.setConfig({
  baseURL: `${process.env.VITE_API_URL}`,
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
