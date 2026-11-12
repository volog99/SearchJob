// Rigenera src/routeTree.gen.ts prima di tsc (errori 54, 207, 285): `bun run build` non fallisce più
// per una rotta nuova. Stessa configurazione del plugin in vite.config.ts.
import { Generator, getConfig } from "@tanstack/router-generator"

const config = getConfig({ target: "react", autoCodeSplitting: true })
await new Generator({ config, root: process.cwd() }).run()
