import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeHighlight from "rehype-highlight";
import { Copy, Refresh, Speaker, Stop } from "./icons";
import { toast } from "../toast";

function textOf(node) {
  if (typeof node === "string") return node;
  if (Array.isArray(node)) return node.map(textOf).join("");
  return node?.props?.children ? textOf(node.props.children) : "";
}

function CodeBlock({ children }) {
  const code = textOf(children);
  const lang = (children?.props?.className || "").replace(/.*language-/, "").replace("hljs", "").trim();
  return (
    <div className="codeblock">
      <div className="codebar">
        <span>{lang || "code"}</span>
        <button onClick={() => navigator.clipboard.writeText(code).then(() => toast("Code copied", "ok"))}>Copy code</button>
      </div>
      <pre>{children}</pre>
    </div>
  );
}

export default function Message({ m, isLast, onRegenerate, onSpeak, speakingId }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    await navigator.clipboard.writeText(m.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };
  if (m.role === "user") {
    return <div className="msg user"><div className="bubble">{m.content}</div></div>;
  }
  const speaking = speakingId === m.id;
  return (
    <div className="msg assistant">
      <div className="avatar" aria-hidden="true">N</div>
      <div className="body">
        <div className="md">
          <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]}
                         components={{ pre: CodeBlock }}>{m.content}</ReactMarkdown>
        </div>
        <div className="msg-actions">
          <button onClick={copy} aria-label="Copy response"><Copy size={15} />{copied ? "Copied" : "Copy"}</button>
          <button onClick={() => onSpeak(m)} aria-label={speaking ? "Stop speaking" : "Read aloud"}>
            {speaking ? <Stop size={14} /> : <Speaker size={15} />}{speaking ? "Stop" : "Listen"}
          </button>
          {isLast && <button onClick={onRegenerate} aria-label="Regenerate response"><Refresh size={15} />Regenerate</button>}
          {m.model && <span className="meta">{m.provider} · {m.model}</span>}
        </div>
      </div>
    </div>
  );
}
