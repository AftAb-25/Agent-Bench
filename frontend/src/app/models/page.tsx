"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, KeyRound, Plus, ShieldAlert, Trash2, Zap } from "lucide-react";
import { api } from "@/lib/api";
import type { ModelConfig, ModelValidationResult } from "@/lib/types";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Input,
  PageHeader,
  Select,
  StatusBadge,
} from "@/components/ui/primitives";

export default function ModelsPage() {
  const [models, setModels] = useState<ModelConfig[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [validatingId, setValidatingId] = useState<string | null>(null);
  const [validationMap, setValidationMap] = useState<Record<string, ModelValidationResult>>({});
  const [keyDrafts, setKeyDrafts] = useState<Record<string, string>>({});

  // New model form
  const [showAdd, setShowAdd] = useState(false);
  const [newName, setNewName] = useState("");
  const [newProvider, setNewProvider] = useState<"openai" | "anthropic" | "google">("openai");
  const [newModelId, setNewModelId] = useState("");
  const [newApiKey, setNewApiKey] = useState("");
  const [newInCost, setNewInCost] = useState("0.0025");
  const [newOutCost, setNewOutCost] = useState("0.01");

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setModels(await api.listModels());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load models.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSaveKey = async (modelId: string) => {
    const key = keyDrafts[modelId] ?? "";
    try {
      await api.updateModel(modelId, { api_key: key });
      setKeyDrafts((prev) => ({ ...prev, [modelId]: "" }));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update API key.");
    }
  };

  const handleToggleEnabled = async (model: ModelConfig) => {
    try {
      await api.updateModel(model.id, { is_enabled: !model.is_enabled });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to toggle model.");
    }
  };

  const handleValidate = async (modelId: string) => {
    setValidatingId(modelId);
    setError(null);
    try {
      const res = await api.validateModel(modelId);
      setValidationMap((prev) => ({ ...prev, [modelId]: res }));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Validation request failed.");
    } finally {
      setValidatingId(null);
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.createModel({
        name: newName,
        provider: newProvider,
        model_identifier: newModelId,
        api_key: newApiKey || undefined,
        input_cost_per_1k: parseFloat(newInCost) || 0,
        output_cost_per_1k: parseFloat(newOutCost) || 0,
      });
      setShowAdd(false);
      setNewName("");
      setNewModelId("");
      setNewApiKey("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create model.");
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await api.deleteModel(id);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete model.");
    }
  };

  return (
    <div>
      <PageHeader
        title="Model Management"
        description="Configure OpenAI GPT, Anthropic Claude, and Google Gemini adapters, encrypt API keys, and validate live connectivity."
        actions={
          <Button onClick={() => setShowAdd((v) => !v)}>
            <Plus className="h-4 w-4" /> Add Model
          </Button>
        }
      />

      {error && (
        <div className="mb-4 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-500">
          {error}
        </div>
      )}

      {showAdd && (
        <Card className="mb-6">
          <CardHeader>
            <CardTitle>Register New Model Configuration</CardTitle>
            <CardDescription>
              API keys are encrypted at rest with Fernet and never returned in plaintext.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreate} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-zinc-500">Display Name</label>
                <Input
                  required
                  placeholder="e.g. OpenAI GPT-4o Mini"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-zinc-500">Provider</label>
                <Select
                  className="w-full"
                  value={newProvider}
                  onChange={(e) => setNewProvider(e.target.value as "openai" | "anthropic" | "google")}
                >
                  <option value="openai">OpenAI (GPT)</option>
                  <option value="anthropic">Anthropic (Claude)</option>
                  <option value="google">Google (Gemini)</option>
                </Select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-zinc-500">Model Identifier</label>
                <Input
                  required
                  placeholder="e.g. gpt-4o-mini"
                  value={newModelId}
                  onChange={(e) => setNewModelId(e.target.value)}
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-zinc-500">API Key (Optional)</label>
                <Input
                  type="password"
                  placeholder="Leave blank to use .env variable"
                  value={newApiKey}
                  onChange={(e) => setNewApiKey(e.target.value)}
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-zinc-500">Input Cost / 1k tokens ($)</label>
                <Input
                  type="number"
                  step="0.0001"
                  value={newInCost}
                  onChange={(e) => setNewInCost(e.target.value)}
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-zinc-500">Output Cost / 1k tokens ($)</label>
                <Input
                  type="number"
                  step="0.0001"
                  value={newOutCost}
                  onChange={(e) => setNewOutCost(e.target.value)}
                />
              </div>
              <div className="sm:col-span-2 lg:col-span-3 flex justify-end gap-2">
                <Button type="button" variant="outline" onClick={() => setShowAdd(false)}>
                  Cancel
                </Button>
                <Button type="submit">Save Model</Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {loading ? (
          <Card><CardContent className="py-10 text-center text-sm text-zinc-500">Loading models…</CardContent></Card>
        ) : (
          models.map((m) => {
            const valResult = validationMap[m.id];
            return (
              <Card key={m.id}>
                <CardHeader className="flex flex-row items-start justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <CardTitle className="text-base">{m.name}</CardTitle>
                      <Badge tone="neutral" className="uppercase text-[10px]">
                        {m.provider}
                      </Badge>
                    </div>
                    <CardDescription className="mt-1 font-mono text-xs">
                      {m.model_identifier} · env: {m.env_var_name || "none"}
                    </CardDescription>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={m.connection_status} />
                    <button
                      onClick={() => handleDelete(m.id)}
                      className="rounded p-1 text-zinc-400 hover:bg-red-500/10 hover:text-red-500 cursor-pointer"
                      title="Delete model"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-zinc-500">
                    <span>
                      Pricing: ${m.input_cost_per_1k}/1k in · ${m.output_cost_per_1k}/1k out
                    </span>
                    <span>
                      Key: {m.api_key_masked ? <code className="text-zinc-900 dark:text-zinc-200">{m.api_key_masked}</code> : "Not configured"}
                    </span>
                  </div>

                  {!m.is_configured && (
                    <div className="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 p-2.5 text-xs text-amber-700 dark:text-amber-300">
                      <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" />
                      <span>
                        Provider unconfigured. Set <code>{m.env_var_name}</code> in <code>.env</code> or enter an API key below.
                      </span>
                    </div>
                  )}

                  <div className="flex gap-2">
                    <Input
                      type="password"
                      placeholder="Enter or replace API key…"
                      value={keyDrafts[m.id] ?? ""}
                      onChange={(e) =>
                        setKeyDrafts((prev) => ({ ...prev, [m.id]: e.target.value }))
                      }
                    />
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleSaveKey(m.id)}
                      disabled={!keyDrafts[m.id]}
                    >
                      <KeyRound className="h-3.5 w-3.5" /> Save Key
                    </Button>
                  </div>

                  {valResult && (
                    <div
                      className={`rounded-lg border p-2.5 text-xs ${
                        valResult.valid
                          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                          : "border-red-500/30 bg-red-500/10 text-red-600 dark:text-red-400"
                      }`}
                    >
                      {valResult.message}
                      {valResult.latency_ms ? ` (${valResult.latency_ms}ms)` : ""}
                    </div>
                  )}

                  {m.last_error && !valResult && (
                    <div className="rounded-lg border border-red-500/20 bg-red-500/5 p-2 text-xs text-red-500">
                      Last error: {m.last_error}
                    </div>
                  )}

                  <div className="flex items-center justify-between pt-2 border-t border-zinc-200 dark:border-zinc-800">
                    <label className="flex items-center gap-2 text-xs font-medium cursor-pointer">
                      <input
                        type="checkbox"
                        checked={m.is_enabled}
                        onChange={() => handleToggleEnabled(m)}
                        className="rounded border-zinc-300"
                      />
                      Enabled for benchmarking
                    </label>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => handleValidate(m.id)}
                      disabled={validatingId === m.id}
                    >
                      {validatingId === m.id ? (
                        "Testing…"
                      ) : (
                        <>
                          <Zap className="h-3.5 w-3.5" /> Validate Connection
                        </>
                      )}
                    </Button>
                  </div>
                </CardContent>
              </Card>
            );
          })
        )}
      </div>
    </div>
  );
}
