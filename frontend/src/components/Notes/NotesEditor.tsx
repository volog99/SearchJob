import TaskItem from "@tiptap/extension-task-item"
import TaskList from "@tiptap/extension-task-list"
import { EditorContent, useEditor } from "@tiptap/react"
import StarterKit from "@tiptap/starter-kit"
import { useEffect, useRef } from "react"
import { Markdown } from "tiptap-markdown"

import { Button } from "@/components/ui/button"
import { highlightKey, LinkedHighlight } from "./highlight"

type MarkdownStorage = { markdown: { getMarkdown: () => string } }

/** Editor del foglio: solo testo, grassetto e liste di controllo (spec Appunti §2). */
export default function NotesEditor({
  value,
  onChange,
  onSelect,
  highlights = [],
}: {
  value: string
  onChange: (markdown: string) => void
  onSelect?: (text: string, anchor: number) => void
  highlights?: string[]
}) {
  // ultimo testo noto: le normalizzazioni dell'editor (es. il paragrafo finale di TrailingNode dopo una lista)
  // non cambiano il markdown e non sono modifiche dell'utente (niente salvataggi né falsi conflitti, errore 284)
  const last = useRef(value)
  const editor = useEditor({
    extensions: [
      StarterKit.configure({
        heading: false,
        italic: false,
        strike: false,
        code: false,
        codeBlock: false,
        blockquote: false,
        horizontalRule: false,
        orderedList: false,
        bulletList: false,
        link: false,
        underline: false,
      }),
      TaskList,
      TaskItem.configure({ nested: false }),
      Markdown.configure({ html: false, transformPastedText: true }),
      LinkedHighlight,
    ],
    content: value,
    editorProps: {
      attributes: {
        class:
          "min-h-64 p-3 text-sm outline-none [&_ul[data-type=taskList]]:list-none [&_ul[data-type=taskList]_li]:flex [&_ul[data-type=taskList]_li]:gap-2",
        "aria-label": "Testo degli appunti",
      },
    },
    onUpdate: ({ editor: e }) => {
      const md = (
        e.storage as unknown as MarkdownStorage
      ).markdown.getMarkdown()
      if (md === last.current) return
      last.current = md
      onChange(md)
    },
    onSelectionUpdate: ({ editor: e }) => {
      const { from, to } = e.state.selection
      const text = e.state.doc.textBetween(from, to, "\n")
      const before = e.state.doc.textBetween(0, from, "\n")
      onSelect?.(text, before.length)
    },
  })
  useEffect(() => {
    if (!editor) return
    last.current = value
    const current = (
      editor.storage as unknown as MarkdownStorage
    ).markdown.getMarkdown()
    if (current !== value)
      editor.commands.setContent(value, { emitUpdate: false })
  }, [editor, value])
  const key = highlights.join("\u0000")
  // biome-ignore lint/correctness/useExhaustiveDependencies: la chiave riassume l'elenco dei pezzi
  useEffect(() => {
    if (editor && !editor.isDestroyed)
      editor.view.dispatch(
        editor.state.tr.setMeta(highlightKey, key ? key.split("\u0000") : []),
      )
  }, [editor, key])
  return (
    <div className="flex flex-col rounded-md border">
      <div className="flex gap-1 border-b p-1">
        <Button
          size="sm"
          variant={editor?.isActive("bold") ? "secondary" : "ghost"}
          aria-label="Grassetto"
          onClick={() => editor?.chain().focus().toggleBold().run()}
        >
          <strong>G</strong>
        </Button>
        <Button
          size="sm"
          variant={editor?.isActive("taskList") ? "secondary" : "ghost"}
          aria-label="Lista di controllo"
          onClick={() => editor?.chain().focus().toggleTaskList().run()}
        >
          ☑
        </Button>
      </div>
      <EditorContent editor={editor} />
    </div>
  )
}
