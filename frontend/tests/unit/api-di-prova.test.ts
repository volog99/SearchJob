import { afterAll, expect, test } from "bun:test"
import { createServer } from "node:http"
import type { AddressInfo, Socket } from "node:net"
import { client } from "../../src/client/client.gen"

// Un backend che chiude la connessione proprio mentre il client la riusa (limite di keep-alive scaduto):
// la seconda richiesta sullo stesso socket cade, come in CI (`socket hang up`, `read ECONNRESET`).
const seen = new WeakSet<Socket>()
const server = createServer((req, res) => {
  if (seen.has(req.socket)) {
    req.socket.destroy()
    return
  }
  seen.add(req.socket)
  res.setHeader("content-type", "application/json")
  res.end("{}")
})

const before = client.getConfig()
const apiUrl = process.env.VITE_API_URL

afterAll(() => {
  server.close()
  client.setConfig({
    baseURL: before.baseURL,
    httpAgent: undefined,
    adapter: before.adapter ?? ["xhr", "http", "fetch"],
  })
  // assegnare `undefined` salverebbe la stringa "undefined" per i test dopo
  if (apiUrl === undefined) delete process.env.VITE_API_URL
  else process.env.VITE_API_URL = apiUrl
})

test("l'API delle prove E2E non riusa una connessione che il backend può chiudere", async () => {
  await new Promise<void>((done) => server.listen(0, "127.0.0.1", done))
  const { port } = server.address() as AddressInfo
  process.env.VITE_API_URL = `http://127.0.0.1:${port}`
  const { createUser } = await import("../utils/privateApi")
  // l'adattatore di Node, quello che usa Playwright (nei test unitari c'è il DOM finto)
  client.setConfig({ adapter: "http" })

  const user = { email: "finto@example.com", password: "password-finta" }
  await createUser(user)
  // il socket torna prima nel gruppo di quelli riusabili
  await new Promise((done) => setTimeout(done, 20))
  await expect(createUser(user)).resolves.toBeDefined()
})
