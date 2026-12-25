import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export const MarkdownMessage: React.FC<{ content: string }> = ({ content }) => {
  return (
    <div className="space-y-2.5 text-[14px] leading-relaxed text-stone-700">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          p: ({ children }) => <p className="leading-relaxed last:mb-0">{children}</p>,
          strong: ({ children }) => <strong className="font-semibold text-stone-900">{children}</strong>,
          em: ({ children }) => <em className="italic text-stone-600">{children}</em>,
          h1: ({ children }) => <h3 className="text-base font-bold text-stone-900 pt-1">{children}</h3>,
          h2: ({ children }) => <h3 className="text-sm font-bold text-stone-900 pt-1">{children}</h3>,
          h3: ({ children }) => <h4 className="text-sm font-semibold text-stone-900 pt-1">{children}</h4>,
          ul: ({ children }) => (
            <ul className="my-1.5 ml-4 list-disc space-y-1 text-stone-700 marker:text-[#FF5200]">{children}</ul>
          ),
          ol: ({ children }) => (
            <ol className="my-1.5 ml-4 list-decimal space-y-1 text-stone-700 marker:text-[#FF5200]">{children}</ol>
          ),
          li: ({ children }) => <li className="pl-1">{children}</li>,
          code: ({ children }) => (
            <code className="rounded-md bg-orange-50 px-1.5 py-0.5 font-mono text-xs font-medium text-[#D94400] border border-orange-200/70">
              {children}
            </code>
          ),
          table: ({ children }) => (
            <div className="my-2.5 overflow-x-auto rounded-xl border border-stone-200 bg-white shadow-xs">
              <table className="w-full border-collapse text-left text-xs">{children}</table>
            </div>
          ),
          thead: ({ children }) => (
            <thead className="bg-stone-100/90 text-[11px] font-semibold uppercase tracking-wider text-stone-600">
              {children}
            </thead>
          ),
          tbody: ({ children }) => <tbody className="divide-y divide-stone-100">{children}</tbody>,
          tr: ({ children }) => <tr className="hover:bg-orange-50/40 transition-colors">{children}</tr>,
          th: ({ children }) => <th className="px-3 py-2 font-semibold">{children}</th>,
          td: ({ children }) => <td className="px-3 py-2 text-stone-800">{children}</td>,
          blockquote: ({ children }) => (
            <blockquote className="border-l-2 border-[#FF5200] pl-3 text-stone-600 italic">{children}</blockquote>
          ),
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
};
