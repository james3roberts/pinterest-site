import { useEditor, EditorContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Link from "@tiptap/extension-link";

const EMPTY_DOCUMENT = {
  type: "doc",
  content: [{ type: "paragraph" }],
};

function ToolButton({ editor, active, onClick, children, label }) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      onClick={onClick}
      disabled={!editor}
      className={`rounded-md px-3 py-2 text-sm font-semibold transition ${
        active
          ? "bg-orange-600 text-white"
          : "bg-white text-stone-700 hover:bg-stone-100"
      }`}
    >
      {children}
    </button>
  );
}

export default function RichTextEditor({ content, onChange }) {
  const editor = useEditor({
    extensions: [
      StarterKit,
      Link.configure({
        openOnClick: false,
        autolink: true,
        linkOnPaste: true,
        HTMLAttributes: {
          target: "_blank",
          rel: "noopener noreferrer",
        },
      }),
    ],
    content: content || EMPTY_DOCUMENT,
    onUpdate: ({ editor }) => {
      onChange(editor.getJSON());
    },
    editorProps: {
      attributes: {
        class:
          "min-h-[420px] px-4 py-4 text-stone-800 outline-none " +
          "[&_p]:mb-4 [&_h2]:mb-3 [&_h2]:mt-6 [&_h2]:text-2xl " +
          "[&_h2]:font-bold [&_h3]:mb-2 [&_h3]:mt-5 [&_h3]:text-xl " +
          "[&_h3]:font-bold [&_ul]:mb-4 [&_ul]:list-disc [&_ul]:pl-6 " +
          "[&_ol]:mb-4 [&_ol]:list-decimal [&_ol]:pl-6 " +
          "[&_li]:mb-1 [&_blockquote]:my-4 [&_blockquote]:border-l-4 " +
          "[&_blockquote]:border-orange-400 [&_blockquote]:pl-4 " +
          "[&_blockquote]:italic [&_a]:text-orange-600 [&_a]:underline",
      },
    },
  });

  if (!editor) {
    return <div className="min-h-80 p-4">Loading editor...</div>;
  }

  function addLink() {
    const previousUrl = editor.getAttributes("link").href || "";
    const url = window.prompt("Enter the link URL:", previousUrl);

    if (url === null) return;

    if (!url.trim()) {
      editor.chain().focus().unsetLink().run();
      return;
    }

    editor.chain().focus().setLink({ href: url.trim() }).run();
  }

  return (
    <div className="overflow-hidden rounded-lg border border-stone-300 bg-white focus-within:border-orange-500">
      <div
        role="toolbar"
        aria-label="Article formatting"
        className="flex flex-wrap gap-2 border-b border-stone-200 bg-stone-50 p-3"
      >
        <ToolButton
          editor={editor}
          label="Bold"
          active={editor.isActive("bold")}
          onClick={() => editor.chain().focus().toggleBold().run()}
        >
          B
        </ToolButton>

        <ToolButton
          editor={editor}
          label="Italic"
          active={editor.isActive("italic")}
          onClick={() => editor.chain().focus().toggleItalic().run()}
        >
          <span className="italic">I</span>
        </ToolButton>

        <ToolButton
          editor={editor}
          label="Heading 2"
          active={editor.isActive("heading", { level: 2 })}
          onClick={() =>
            editor.chain().focus().toggleHeading({ level: 2 }).run()
          }
        >
          H2
        </ToolButton>

        <ToolButton
          editor={editor}
          label="Heading 3"
          active={editor.isActive("heading", { level: 3 })}
          onClick={() =>
            editor.chain().focus().toggleHeading({ level: 3 }).run()
          }
        >
          H3
        </ToolButton>

        <ToolButton
          editor={editor}
          label="Bulleted list"
          active={editor.isActive("bulletList")}
          onClick={() => editor.chain().focus().toggleBulletList().run()}
        >
          • List
        </ToolButton>

        <ToolButton
          editor={editor}
          label="Numbered list"
          active={editor.isActive("orderedList")}
          onClick={() => editor.chain().focus().toggleOrderedList().run()}
        >
          1. List
        </ToolButton>

        <ToolButton
          editor={editor}
          label="Blockquote"
          active={editor.isActive("blockquote")}
          onClick={() => editor.chain().focus().toggleBlockquote().run()}
        >
          Quote
        </ToolButton>

        <ToolButton
          editor={editor}
          label="Add or edit link"
          active={editor.isActive("link")}
          onClick={addLink}
        >
          Link
        </ToolButton>

        <ToolButton
          editor={editor}
          label="Undo"
          onClick={() => editor.chain().focus().undo().run()}
        >
          ↶
        </ToolButton>

        <ToolButton
          editor={editor}
          label="Redo"
          onClick={() => editor.chain().focus().redo().run()}
        >
          ↷
        </ToolButton>
      </div>

      <EditorContent editor={editor} />
    </div>
  );
}
