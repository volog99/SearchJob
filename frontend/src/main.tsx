import {
  MutationCache,
  QueryCache,
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query"
import { createRouter, RouterProvider } from "@tanstack/react-router"
import { StrictMode } from "react"
import ReactDOM from "react-dom/client"
import { client } from "./client/client.gen"
import AppToaster from "./components/Common/AppToaster"
import { ConfirmProvider } from "./components/Common/ConfirmProvider"
// caratteri nel bundle, mai da CDN (spec 2026-11-10 §2.2)
import "@fontsource-variable/ibm-plex-sans"
import "@fontsource/ibm-plex-mono/500.css"
import "./index.css"
import { configureOnline, reportSuccess } from "./hooks/useOnline"
import { installActionLog } from "./lib/actionLog"
import { onMutationError, onQueryError, shouldRetry } from "./lib/apiErrors"
import { onlyPageTransitions } from "./lib/pageTransition"
import { routeTree } from "./routeTree.gen"

client.setConfig({
  baseURL: import.meta.env.VITE_API_URL ?? "",
  auth: () => localStorage.getItem("access_token") || "",
})
installActionLog(client.instance) // ogni azione registra il suo esito (spec Fase 9 §M)

const queryClient = new QueryClient({
  queryCache: new QueryCache({
    onError: onQueryError,
    onSuccess: reportSuccess,
  }),
  mutationCache: new MutationCache({ onError: onMutationError }),
  // dati letti da meno di 30 s: al cambio di pagina nessuna nuova richiesta (P3)
  defaultOptions: { queries: { retry: shouldRetry, staleTime: 30_000 } },
})

// tornata la connessione, i dati si ricaricano da soli
configureOnline({ onRestored: () => queryClient.invalidateQueries() })

const router = createRouter({
  routeTree,
  defaultPreload: "intent",
  defaultViewTransition: true, // passaggio di pagina di 150 ms, spento con «riduci movimento» (index.css)
})
onlyPageTransitions(router)
declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router
  }
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <ConfirmProvider>
        <RouterProvider router={router} />
      </ConfirmProvider>
      <AppToaster router={router} />
    </QueryClientProvider>
  </StrictMode>,
)
