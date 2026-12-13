import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

interface Props {
  content: string;
}

export function MarkdownMessage({ content }: Props) {
  return (
    <div className="space-y-2 text-sm leading-relaxed text-slate-200 break-words">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h1: ({ children }) => (
            <h3 className="text-base font-bold text-slate-100 mt-3 mb-1">{children}</h3>
          ),
          h2: ({ children }) => (
            <h4 className="text-sm font-bold text-slate-100 mt-3 mb-1">{children}</h4>
          ),
          h3: ({ children }) => (
            <h5 className="text-sm font-semibold text-sky-300 mt-2.5 mb-1">{children}</h5>
          ),
          p: ({ children }) => <p className="leading-relaxed">{children}</p>,
          ul: ({ children }) => <ul className="list-disc pl-5 space-y-1">{children}</ul>,
          ol: ({ children }) => <ol className="list-decimal pl-5 space-y-1">{children}</ol>,
          li: ({ children }) => <li className="leading-relaxed">{children}</li>,
          strong: ({ children }) => <strong className="font-semibold text-slate-100">{children}</strong>,
          em: ({ children }) => <em className="italic text-slate-300">{children}</em>,
          blockquote: ({ children }) => (
            <blockquote className="border-l-2 border-sky-500/60 pl-3 py-0.5 text-slate-300 bg-slate-900/40 rounded-r">
              {children}
            </blockquote>
          ),
          a: ({ href, children }) => (
            <a
              href={href}
              target="_blank"
              rel="noopener noreferrer"
              className="text-sky-400 hover:text-sky-300 underline"
            >
              {children}
            </a>
          ),
          code: ({ className, children, ...props }) => {
            const isBlock = Boolean(className) || String(children).includes('\n');
            if (isBlock) {
              return (
                <pre className="p-3 rounded-lg bg-slate-950 border border-slate-800 overflow-x-auto text-xs font-mono text-emerald-300 my-2">
                  <code className={className} {...props}>
                    {children}
                  </code>
                </pre>
              );
            }
            return (
              <code
                className="px-1.5 py-0.5 rounded bg-slate-950/90 border border-slate-700/80 text-xs font-mono text-sky-300"
                {...props}
              >
                {children}
              </code>
            );
          },
          pre: ({ children }) => <>{children}</>,
          table: ({ children }) => (
            <div className="overflow-x-auto my-2">
              <table className="w-full text-left text-xs border-collapse border border-slate-700">
                {children}
              </table>
            </div>
          ),
          thead: ({ children }) => <thead className="bg-slate-900 text-slate-200">{children}</thead>,
          th: ({ children }) => (
            <th scope="col" className="px-2.5 py-1.5 border border-slate-700 font-semibold">
              {children}
            </th>
          ),
          td: ({ children }) => (
            <td className="px-2.5 py-1.5 border border-slate-800 text-slate-300">{children}</td>
          ),
          hr: () => <hr className="border-slate-700 my-2" />,
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
