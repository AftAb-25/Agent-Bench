"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Play, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import type { BenchmarkTask, ModelConfig, UploadedDocument } from "@/lib/types";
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
  Textarea,
} from "@/components/ui/primitives";

export default function NewBenchmarkRunPage() {
  const router = useRouter();
  const [models, setModels] = useState<ModelConfig[]>([]);
  const [tasks, setTasks] = useState<BenchmarkTask[]>([]);
  const [docs, setDocs] = useState<UploadedDocument[]>([]);

  const [name, setName] = useState(`Financial Eval ${new Date().toISOString().slice(0, 10)}`);
  const [description, setDescription] = useState("");
  const [executionMode, setExecutionMode] = useState<"concurrent" | "sequential">("concurrent");
  const [selectedModels, setSelectedModels] = useState<string[]>([]);
  const [selectedTasks, setSelectedTasks] = useState<string[]>([]);
  const [selectedDocs, setSelectedDocs] = useState<string[]>([]);
  const [maxToolCalls, setMaxToolCalls] = useState(12);
  const [timeoutSec, setTimeoutSec] = useState(180);
  const [maxRetries, setMaxRetries] = useState(2);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const [m, t, d] = await Promise.all([
        api.listModels(),
        api.listTasks(),
        api.listDocuments(),
      ]);
      setModels(m);
      setTasks(t);
      setDocs(d);
      setSelectedModels(m.filter((x) => x.is_enabled && x.is_configured).map((x) => x.id));
      setSelectedTasks(t.slice(0, 2).map((x) => x.id));
      setSelectedDocs(d.map((x) => x.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load benchmark setup data.");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const toggle = (list: string[], setList: (v: string[]) => void, id: string) => {
    setList(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  };

  const handleLoadSamples = async () => {
    try {
      const loaded = await api.loadSampleDocuments();
      const allDocs = await api.listDocuments();
      setDocs(allDocs);
      setSelectedDocs((prev) => Array.from(new Set([...prev, ...loaded.map((d) => d.id)])));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load sample PDFs.");
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedModels.length === 0 || selectedTasks.length === 0) {
      setError("Select at least one model and one benchmark task.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const run = await api.createRun({
        name,
        description: description || undefined,
        execution_mode: executionMode,
        model_ids: selectedModels,
        task_ids: selectedTasks,
        document_ids: selectedDocs,
        max_tool_calls: maxToolCalls,
        execution_timeout_seconds: timeoutSec,
        max_retries: maxRetries,
      });
      router.push(`/monitor?runId=${run.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start benchmark run.");
      setSubmitting(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="New Benchmark Run"
        description="Select frontier models, multi-step tasks, and financial PDF datasets to launch an instrumented evaluation."
      />

      {error && (
        <div className="mb-4 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-500">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Run Configuration</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-medium text-zinc-500">Benchmark Run Name</label>
              <Input required value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-zinc-500">Execution Mode</label>
              <Select
                className="w-full"
                value={executionMode}
                onChange={(e) => setExecutionMode(e.target.value as "concurrent" | "sequential")}
              >
                <option value="concurrent">Concurrent (Parallel)</option>
                <option value="sequential">Sequential</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-zinc-500">Max Tool Calls</label>
              <Input
                type="number"
                min={1}
                max={50}
                value={maxToolCalls}
                onChange={(e) => setMaxToolCalls(Number(e.target.value))}
              />
            </div>
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-medium text-zinc-500">Description (Optional)</label>
              <Textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Notes on prompt version or dataset." />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-zinc-500">Timeout (seconds)</label>
              <Input
                type="number"
                min={15}
                max={900}
                value={timeoutSec}
                onChange={(e) => setTimeoutSec(Number(e.target.value))}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-zinc-500">Max Retries</label>
              <Input
                type="number"
                min={0}
                max={5}
                value={maxRetries}
                onChange={(e) => setMaxRetries(Number(e.target.value))}
              />
            </div>
          </CardContent>
        </Card>

        <div className="grid gap-6 lg:grid-cols-3">
          {/* Models */}
          <Card>
            <CardHeader>
              <CardTitle>1. Select Models ({selectedModels.length})</CardTitle>
              <CardDescription>Unconfigured models will fail honestly if selected.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {models.map((m) => (
                <label
                  key={m.id}
                  className="flex items-center justify-between gap-2 rounded-lg border border-zinc-200 p-3 text-sm cursor-pointer hover:bg-zinc-50 dark:border-zinc-800 dark:hover:bg-zinc-900"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <input
                      type="checkbox"
                      checked={selectedModels.includes(m.id)}
                      onChange={() => toggle(selectedModels, setSelectedModels, m.id)}
                    />
                    <div className="min-w-0">
                      <div className="font-medium truncate">{m.name}</div>
                      <div className="text-xs text-zinc-500 font-mono">{m.model_identifier}</div>
                    </div>
                  </div>
                  <StatusBadge status={m.connection_status} />
                </label>
              ))}
            </CardContent>
          </Card>

          {/* Tasks */}
          <Card>
            <CardHeader>
              <CardTitle>2. Select Tasks ({selectedTasks.length})</CardTitle>
              <CardDescription>Multi-step tasks to execute per model.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {tasks.map((t) => (
                <label
                  key={t.id}
                  className="flex items-start gap-2.5 rounded-lg border border-zinc-200 p-3 text-sm cursor-pointer hover:bg-zinc-50 dark:border-zinc-800 dark:hover:bg-zinc-900"
                >
                  <input
                    type="checkbox"
                    className="mt-1"
                    checked={selectedTasks.includes(t.id)}
                    onChange={() => toggle(selectedTasks, setSelectedTasks, t.id)}
                  />
                  <div className="min-w-0">
                    <div className="font-medium">{t.name}</div>
                    <div className="text-xs text-zinc-500 mt-0.5 line-clamp-2">{t.description}</div>
                  </div>
                </label>
              ))}
            </CardContent>
          </Card>

          {/* Documents */}
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle>3. PDF Datasets ({selectedDocs.length})</CardTitle>
                <CardDescription>Documents accessible to agents.</CardDescription>
              </div>
              {docs.length === 0 && (
                <Button type="button" size="sm" variant="outline" onClick={handleLoadSamples}>
                  <Sparkles className="h-3.5 w-3.5" /> Load Samples
                </Button>
              )}
            </CardHeader>
            <CardContent className="space-y-2">
              {docs.length === 0 ? (
                <p className="text-xs text-zinc-500 py-4 text-center">
                  No PDFs available yet. Click Load Samples or upload PDFs on the Tasks page.
                </p>
              ) : (
                docs.map((d) => (
                  <label
                    key={d.id}
                    className="flex items-center justify-between gap-2 rounded-lg border border-zinc-200 p-3 text-sm cursor-pointer hover:bg-zinc-50 dark:border-zinc-800 dark:hover:bg-zinc-900"
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <input
                        type="checkbox"
                        checked={selectedDocs.includes(d.id)}
                        onChange={() => toggle(selectedDocs, setSelectedDocs, d.id)}
                      />
                      <span className="truncate font-medium">{d.original_filename}</span>
                    </div>
                    <Badge tone="neutral">{d.page_count}p</Badge>
                  </label>
                ))
              )}
            </CardContent>
          </Card>
        </div>

        <div className="flex items-center justify-between rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
          <div className="text-sm text-zinc-500">
            Total planned executions:{" "}
            <strong className="text-zinc-900 dark:text-zinc-100">
              {selectedModels.length * selectedTasks.length}
            </strong>{" "}
            ({selectedModels.length} model(s) × {selectedTasks.length} task(s))
          </div>
          <Button type="submit" disabled={submitting}>
            <Play className="h-4 w-4" />
            {submitting ? "Starting Benchmark…" : "Start Benchmark Run"}
          </Button>
        </div>
      </form>
    </div>
  );
}
