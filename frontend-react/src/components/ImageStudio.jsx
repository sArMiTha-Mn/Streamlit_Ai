import { useEffect, useState } from "react";
import { api } from "../api";
import { toast } from "../toast";
import { Download, Menu, Trash } from "./icons";

function Img({ id, alt }) {
  const [src, setSrc] = useState("");
  useEffect(() => {
    let url;
    api.imageBlob(id).then((b) => { url = URL.createObjectURL(b); setSrc(url); }).catch(() => {});
    return () => url && URL.revokeObjectURL(url);
  }, [id]);
  return src ? <img src={src} alt={alt} /> : <div className="img-skeleton" />;
}

export default function ImageStudio({ providers, onOpenSettings, onMenu }) {
  const [models, setModels] = useState({});
  const [provider, setProvider] = useState("openai");
  const [model, setModel] = useState("");
  const [prompt, setPrompt] = useState("");
  const [items, setItems] = useState([]);
  const [busy, setBusy] = useState(false);
  const info = providers.find((p) => p.id === provider);

  useEffect(() => {
    api.imageModels().then((m) => { setModels(m); setModel((m.openai || [])[0] || ""); }).catch(() => {});
    api.images().then(setItems).catch(() => {});
  }, []);

  async function generate() {
    setBusy(true);
    try {
      const img = await api.generateImage({ prompt, provider, model });
      setItems((x) => [img, ...x]);
      setPrompt("");
    } catch (e) { toast(e.message); }
    setBusy(false);
  }
  async function remove(id) {
    try { await api.deleteImage(id); setItems((x) => x.filter((i) => i.id !== id)); } catch (e) { toast(e.message); }
  }
  async function download(i) {
    const b = await api.imageBlob(i.id);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(b); a.download = `nova-${i.id}.png`; a.click();
  }
  return (
    <section className="chat">
      <header className="topbar">
        <button className="icon-btn only-mobile" onClick={onMenu} aria-label="Open menu"><Menu /></button>
        <h2 className="page-title">Image studio</h2>
      </header>
      <div className="scroll"><div className="studio">
        <p className="notice">Image generation uses a separate image service. It needs an OpenAI or Google Gemini key with image access, which is usually a paid plan.
          {info && !info.configured && <> <button className="chip warn" onClick={onOpenSettings}>Add {info.label} key</button></>}</p>
        <div className="row wrap">
          <select value={provider} onChange={(e) => { setProvider(e.target.value); setModel((models[e.target.value] || [])[0] || ""); }} aria-label="Image provider">
            {Object.keys(models).map((p) => <option key={p} value={p}>{providers.find((x) => x.id === p)?.label || p}</option>)}
          </select>
          <select value={model} onChange={(e) => setModel(e.target.value)} aria-label="Image model">
            {(models[provider] || []).map((m) => <option key={m}>{m}</option>)}
          </select>
        </div>
        <textarea rows={3} value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder="Describe the image: a lighthouse at dusk, painted in watercolour..." />
        <button className="btn primary" onClick={generate} disabled={busy || prompt.trim().length < 3}>{busy ? "Creating... this can take a minute" : "Create image"}</button>
        <div className="gallery">
          {items.map((i) => (
            <figure key={i.id}>
              <Img id={i.id} alt={i.prompt} />
              <figcaption>{i.prompt}
                <span><button className="icon-btn" onClick={() => download(i)} aria-label="Download image"><Download size={15} /></button>
                <button className="icon-btn" onClick={() => remove(i.id)} aria-label="Delete image"><Trash size={15} /></button></span>
              </figcaption>
            </figure>
          ))}
        </div>
      </div></div>
    </section>
  );
}
