import { ReactQueryDevtools } from "@tanstack/react-query-devtools"
import { createRootRoute, HeadContent, Outlet } from "@tanstack/react-router"
import { TanStackRouterDevtools } from "@tanstack/react-router-devtools"
import ErrorComponent from "@/components/Common/ErrorComponent"
import NotFound from "@/components/Common/NotFound"

// Strumenti di sviluppo solo per una persona: nei test automatici coprirebbero i pulsanti (es. l'assistente)
const devtools = import.meta.env.DEV && !navigator.webdriver

export const Route = createRootRoute({
  component: () => (
    <>
      <HeadContent />
      <Outlet />
      {devtools && <TanStackRouterDevtools position="bottom-left" />}
      {devtools && (
        <ReactQueryDevtools
          initialIsOpen={false}
          buttonPosition="bottom-left"
        />
      )}
    </>
  ),
  notFoundComponent: () => <NotFound />,
  errorComponent: () => <ErrorComponent />,
})
