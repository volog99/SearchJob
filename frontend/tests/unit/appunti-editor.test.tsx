// Editor degli appunti: aprire un foglio che finisce con una lista di controllo non è una modifica (errore 284).
import { afterAll, beforeAll, expect, test } from "bun:test"
import { act } from "react"

import NotesEditor from "../../src/components/Notes/NotesEditor"
import { mount, registerDom, unregisterDom } from "./dom"

beforeAll(registerDom)
afterAll(unregisterDom)

test("un foglio che finisce con una lista non parte come modifica", async () => {
  const changes: string[] = []
  const view = mount(
    <NotesEditor
      value={"Nota\n\n- [x] chiamare Mario"}
      onChange={(md) => changes.push(md)}
    />,
  )
  await act(async () => {
    await new Promise((ok) => setTimeout(ok, 50))
  })
  expect(changes).toEqual([])
  view.unmount()
})

test("una modifica vera parte ancora", async () => {
  const changes: string[] = []
  const view = mount(
    <NotesEditor value="Nota" onChange={(md) => changes.push(md)} />,
  )
  const el = view.container.querySelector(".ProseMirror") as HTMLElement & {
    editor?: { commands: { insertContent: (t: string) => void } }
  }
  await act(async () => {
    el.editor?.commands.insertContent(" in più")
    await new Promise((ok) => setTimeout(ok, 50))
  })
  expect(changes.at(-1)).toContain("in più")
  view.unmount()
})
