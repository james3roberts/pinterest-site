import { useEditor, EditorContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Link from "@tiptap/extension-link";

// Read-only display of an article saved by the admin editor.
// Uses the same Tiptap extensions so everything the editor can
// write can also be shown.
const contentClass =
  "text-lg leading-relaxed text-stone-800 outline-none " +
  "[&_p]:mb-5 [&_h2]:mb-3 [&_h2]:mt-10 [&_h2]:text-3xl " +
  "[&_h2]:font-bold [&_h3]:mb-2 [&_h3]:mt-8 [&_h3]:text-2xl " +
  "[&_h3]:font-bold [&_ul]:mb-5 [&_ul]:list-disc [&_ul]:pl-6 " +
  "[&_ol]:mb-5 [&_ol]:list-decimal [&_ol]:pl-6 " +
  "[&_li]:mb-1 [&_blockquote]:my-6 [&_blockquote]:border-l-4 " +
  "[&_blockquote]:border-orange-400 [&_blockquote]:pl-4 " +
  "[&_blockquote]:italic [&_a]:text-orange-600 [&_a]:underline";

export default function ArticleContent({ content }) {
  const editor = useEditor({
    editable: false,
    extensions: [
      StarterKit.configure({ link: false }),
      Link.configure({
        openOnClick: true,
        HTMLAttributes: {
          target: "_blank",
          rel: "noopener noreferrer",
        },
      }),
    ],
    content,
    editorProps: {
      attributes: { class: contentClass },
    },
  });

  return <EditorContent editor={editor} />;
}
