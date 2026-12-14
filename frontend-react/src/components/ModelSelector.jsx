import { useState } from "react";
import { api } from "../api";
import { toast } from "../toast";
import { Refresh } from "./icons";

export default function ModelSelector({ providers, value, onChange, onOpenSettings }) {
  const [live, setLive] = useState({});
  const current = providers.find((p) => p.id === value.provider);
  if (!current) return null;
  const models = live[current.id] || current.models;
  const list = models.includes(value.model) ? models : [value.model, ...models].filter(Boolean);

  function pickProvider(id) {
    const p = providers.find((x) => x.id === id);
    onChange({ provider: id, model: p.default_model });
  }
  async function refresh() {
    try {
      const r = await api.liveModels(current.id);
      setLive({ ...live, [current.id]: r.models });
      toast(r.warning ? r.warning : `Loaded ${r.models.length} models from ${current.label}.`, r.warning ? "error" : "ok");
    } catch (e) { toast(e.message); }
  }
  return (
    <div className="model-select" title="Choose the AI provider and model">
      <select aria-label="AI provider" value={value.provider} onChange={(e) => pickProvider(e.target.value)}>
        {providers.map((p) => (
          <option key={p.id} value={p.id}>{p.label}{p.configured ? "" : " (key needed)"}</option>
        ))}
      </select>
      <select aria-label="Model" value={value.model} onChange={(e) => onChange({ ...value, model: e.target.value })}>
        {list.map((m) => <option key={m} value={m}>{m}</option>)}
      </select>
      <button className="icon-btn" onClick={refresh} aria-label="Refresh model list from provider"><Refresh size={15} /></button>
      {!current.configured && (
        <button className="chip warn" onClick={onOpenSettings}>Add {current.label} key</button>
      )}
    </div>
  );
}
