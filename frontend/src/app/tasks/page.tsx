"use client";

import React, { useEffect, useState } from "react";
import { FileUp, Plus, Sparkles, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import type { BenchmarkTask, UploadedDocument } from "@/lib/types";
import { formatBytes, formatDate } from "@/lib/utils";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  Input,
  PageHeader,
  Select,
  StatusBadge,
  Textarea,
} from "@/components/ui/primitives";

const ALL_TOOLS = [
  "pdf_extractor",
  "python_calculator",
  "file_search",
  "citation_verifier",
  "structured_output",
];

export default function TasksPage() {
  const [tasks, setTasks] = useState<BenchmarkTask[]>([]);
  const [docs, setDocs] = useState<UploadedDocument[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [loadingSamples, setLoadingSamples] = useState(false);

  // Create custom task state
  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState("");
  const [category, setCategory] = useState("custom");
  const [description, setDescription] = useState("");
  const [promptTemplate, setPromptTemplate] = useState("");
  const [selectedTools, setSelectedTools] = useState<string[]>([
    "pdf_extractor",
    "citation_verifier",
    "structured_output",
  ]);
  const [groundTruthJson, setGroundTruthJson] = useState(
    '{\n  "numeric_values": {},\n  "min_citations": 2\n}'
  );

  const load = async () => {
    setError(null);
    try {
      const [t, d] = await Promise.all([api.listTasks(), api.listDocuments()]);
      setTasks(t);
      setDocs(d);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load tasks and documents.");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      await api.uploadDocument(file);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "PDF upload failed.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleLoadSamples = async () => {
    setLoadingSamples(true);
    setError(null);
    try {
      await api.loadSampleDocuments();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate sample PDFs.");
    } finally {
      setLoadingSamples(false);
    }
  };

  const handleCreateTask = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    let parsedGT: Record<string, unknown> = {};
    try {
      parsedGT = JSON.parse(groundTruthJson || "{}");
    } catch {
      setError("Ground truth must be valid JSON.");
      return;
    }

    try {
      await api.createTask({
        name,
        category,
        description,
        prompt_template: promptTemplate,
        required_tools: selectedTools,
        ground_truth: parsedGT,
        expected_schema: { output_format: "json", required_keys: ["citations"] },
      });
      setShowCreate(false);
      setName("");
      setDescription("");
      setPromptTemplate("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create custom task.");
    }
  };

  const toggleTool = (tool: string) => {
    setSelectedTools((prev) =>
      prev.includes(tool) ? prev.filter((t) => t !== tool) : [...prev, tool]
    );
  };

  return (
    <div>
      <PageHeader
        title="Benchmark Tasks & PDF Datasets"
        description="Inspect predefined financial evaluation tasks, author custom tasks, and upload PDF documents."
        actions={
          <>
            <Button variant="outline" onClick={handleLoadSamples} disabled={loadingSamples}>
              <Sparkles className="h-4 w-4" />
              {loadingSamples ? "Generating…" : "Load Sample Financial PDFs"}
            </Button>
            <Button onClick={() => setShowCreate((v) => !v)}>
              <Plus className="h-4 w-4" /> Custom Task
            </Button>
          </>
        }
      />

      {error && (
        <div className="mb-4 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-500">
          {error}
        </div>
      )}

      {showCreate && (
        <Card className="mb-6">
          <CardHeader>
            <CardTitle>Create Custom Benchmark Task</CardTitle>
            <CardDescription>
              Define prompt instructions, required tools, and deterministic ground-truth values.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreateTask} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-zinc-500">Task Name</label>
                  <Input required value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. EBITDA Margin Audit" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-zinc-500">Category</label>
                  <Select className="w-full" value={category} onChange={(e) => setCategory(e.target.value)}>
                    <option value="extraction">Extraction</option>
                    <option value="calculation">Calculation</option>
                    <option value="comparison">Comparison</option>
                    <option value="memo">Memo</option>
                    <option value="custom">Custom</option>
                  </Select>
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-zinc-500">Description</label>
                <Input required value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Concise summary of what this task evaluates." />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-zinc-500">Prompt Instructions</label>
                <Textarea required rows={3} value={promptTemplate} onChange={(e) => setPromptTemplate(e.target.value)} placeholder="Detailed multi-step prompt sent to the evaluated agent." />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-zinc-500">Required Tools</label>
                <div className="flex flex-wrap gap-2">
                  {ALL_TOOLS.map((tool) => (
                    <button
                      type="button"
                      key={tool}
                      onClick={() => toggleTool(tool)}
                      className={`rounded-lg border px-3 py-1.5 text-xs font-medium cursor-pointer ${
                        selectedTools.includes(tool)
                          ? "border-blue-500 bg-blue-500/15 text-blue-600 dark:text-blue-400"
                          : "border-zinc-200 text-zinc-500 dark:border-zinc-800"
                      }`}
                    >
                      {tool}
                    </button>
                  ))}
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-zinc-500">Ground Truth (JSON)</label>
                <Textarea rows={4} className="font-mono text-xs" value={groundTruthJson} onChange={(e) => setGroundTruthJson(e.target.value)} />
              </div>
              <div className="flex justify-end gap-2">
                <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>Cancel</Button>
                <Button type="submit">Create Task</Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* PDF Documents Section */}
      <Card className="mb-6">
        <CardHeader className="flex flex-row items-center justify-between gap-4">
          <div>
            <CardTitle>Uploaded Financial PDFs</CardTitle>
            <CardDescription>
              Page-indexed PDFs available to agents via pdf_extractor, file_search, and citation_verifier.
            </CardDescription>
          </div>
          <label className="inline-flex items-center gap-2 rounded-lg bg-zinc-900 px-3 py-2 text-xs font-medium text-white hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900 cursor-pointer">
            <FileUp className="h-3.5 w-3.5" />
            {uploading ? "Uploading…" : "Upload PDF"}
            <input type="file" accept=".pdf,application/pdf" className="hidden" onChange={handleUpload} disabled={uploading} />
          </label>
        </CardHeader>
        <CardContent>
          {docs.length === 0 ? (
            <EmptyState
              title="No PDF documents uploaded"
              description="Upload your own financial PDFs or click 'Load Sample Financial PDFs' to generate realistic FY2023 & FY2024 financial reports."
            />
          ) : (
            <div className="divide-y divide-zinc-200 dark:divide-zinc-800">
              {docs.map((doc) => (
                <div key={doc.id} className="flex items-center justify-between py-3 gap-4">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-medium text-sm truncate">{doc.original_filename}</span>
                      <StatusBadge status={doc.extraction_status} />
                      {doc.is_scanned && <Badge tone="warning">Scanned / OCR Needed</Badge>}
                    </div>
                    <p className="mt-0.5 text-xs text-zinc-500">
                      {doc.page_count} page(s) · {formatBytes(doc.file_size_bytes)} · Uploaded {formatDate(doc.created_at)}
                    </p>
                    {doc.ocr_warning && (
                      <p className="mt-1 text-xs text-amber-500">{doc.ocr_warning}</p>
                    )}
                  </div>
                  <button
                    onClick={async () => {
                      await api.deleteDocument(doc.id);
                      await load();
                    }}
                    className="rounded p-1.5 text-zinc-400 hover:bg-red-500/10 hover:text-red-500 cursor-pointer"
                    title="Delete document"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Tasks List */}
      <div className="grid gap-4 md:grid-cols-2">
        {tasks.map((task) => (
          <Card key={task.id}>
            <CardHeader className="flex flex-row items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <CardTitle className="text-base">{task.name}</CardTitle>
                  {task.is_predefined && <Badge tone="info">Predefined</Badge>}
                </div>
                <CardDescription className="mt-1 capitalize">
                  Category: {task.category} · Tolerance: ±{(task.numeric_tolerance * 100).toFixed(1)}%
                </CardDescription>
              </div>
              {!task.is_predefined && (
                <button
                  onClick={async () => {
                    await api.deleteTask(task.id);
                    await load();
                  }}
                  className="rounded p-1 text-zinc-400 hover:bg-red-500/10 hover:text-red-500 cursor-pointer"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              )}
            </CardHeader>
            <CardContent className="space-y-3">
              <p className="text-xs text-zinc-600 dark:text-zinc-300 leading-relaxed">
                {task.description}
              </p>
              <div className="flex flex-wrap gap-1.5">
                {task.required_tools.map((t) => (
                  <Badge key={t} tone="neutral" className="font-mono text-[11px]">
                    {t}
                  </Badge>
                ))}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
