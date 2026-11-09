import { Plugin, PluginKey } from "@tiptap/pm/state"
import { Decoration, DecorationSet } from "@tiptap/pm/view"
import { Extension } from "@tiptap/react"

export const highlightKey = new PluginKey<string[]>("noteLinks")

/** Evidenzia i pezzi collegati senza cambiare il contenuto (decorazione, non marcatura). */
export const LinkedHighlight = Extension.create({
  name: "linkedHighlight",
  addProseMirrorPlugins() {
    return [
      new Plugin<string[]>({
        key: highlightKey,
        state: {
          init: () => [],
          apply: (tr, value) => tr.getMeta(highlightKey) ?? value,
        },
        props: {
          decorations(state) {
            const snippets = highlightKey.getState(state) ?? []
            const marks: Decoration[] = []
            state.doc.descendants((node, pos) => {
              if (!node.isText || !node.text) return
              for (const s of snippets) {
                let i = node.text.indexOf(s)
                while (s && i >= 0) {
                  marks.push(
                    Decoration.inline(pos + i, pos + i + s.length, {
                      class: "rounded bg-yellow-100 dark:bg-yellow-900/40",
                    }),
                  )
                  i = node.text.indexOf(s, i + s.length)
                }
              }
            })
            return DecorationSet.create(state.doc, marks)
          },
        },
      }),
    ]
  },
})
