import ReactMarkdown, { type Components } from "react-markdown";
import remarkBreaks from "remark-breaks";
import { cn } from "@/lib/utils";

/**
 * Model-written Markdown (the law summaries) in the site's type. Raw HTML in the text is
 * not rendered, and links keep only safe protocols (react-markdown's defaults). Headings
 * become small titles: the page already has its own heading levels. A single line break
 * stays a line break: the models put a bold title alone on the line above its paragraph.
 */
const COMPONENTS: Components = {
  h1: ({ children }) => <p className="mt-2 font-bold text-ink">{children}</p>,
  h2: ({ children }) => <p className="mt-2 font-bold text-ink">{children}</p>,
  h3: ({ children }) => <p className="mt-2 font-bold text-ink">{children}</p>,
  h4: ({ children }) => <p className="mt-2 font-bold text-ink">{children}</p>,
  h5: ({ children }) => <p className="mt-2 font-bold text-ink">{children}</p>,
  h6: ({ children }) => <p className="mt-2 font-bold text-ink">{children}</p>,
  p: ({ children }) => <p>{children}</p>,
  strong: ({ children }) => <strong className="font-bold text-ink">{children}</strong>,
  ul: ({ children }) => <ul className="flex list-disc flex-col gap-1.5 pl-5">{children}</ul>,
  ol: ({ children }) => <ol className="flex list-decimal flex-col gap-1.5 pl-5">{children}</ol>,
  li: ({ children }) => <li className="[&>ol]:mt-1.5 [&>ul]:mt-1.5">{children}</li>,
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noreferrer">
      {children}
    </a>
  ),
  img: () => null,
};

export function Markdown({ text, className }: { text: string; className?: string }) {
  return (
    <div className={cn("flex flex-col gap-3", className)}>
      <ReactMarkdown components={COMPONENTS} remarkPlugins={[remarkBreaks]} skipHtml>
        {text}
      </ReactMarkdown>
    </div>
  );
}

/** The text without its Markdown marks, for a page description. */
export function plainText(markdown: string): string {
  return markdown
    .replace(/^\s{0,3}#{1,6}\s+/gm, "")
    .replace(/^\s*(?:[-*+]|\d+\.)\s+/gm, "")
    .replace(/(\*\*|__|\*|_)(.+?)\1/g, "$2")
    .replace(/\s+/g, " ")
    .trim();
}
