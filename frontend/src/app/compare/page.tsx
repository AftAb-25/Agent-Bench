"use client";

import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Award } from "lucide-react";
import { api } from "@/lib/api";
import type { BenchmarkRun, BenchmarkTask, ComparisonData, ModelConfig } from "@/lib/types";
import { formatCurrency, formatDuration, formatTokens } from "@/lib/utils";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  PageHeader,
  Select,
} from "@/components/ui/primitives";

export default function CompareModelsPage() {
  const [data, setData] = useState<ComparisonData | null>(null);
  const [models, setModels] = useState<ModelConfig[]>([]);
  const [tasks, setTasks] = useState<BenchmarkTask[]>([]);
  const [runs, setRuns] = useState<BenchmarkRun[]>([]);

  const [modelId, setModelId] = useState("");
  const [taskId, setTaskId] = useState("");
  const [runId, setRunId] = useState("");

  useEffect(() => {
    Promise.all([api.listModels(), api.listTasks(), api.listRuns()]).then(([m, t, r]) => {
      setModels(m);
      setTasks(t);
      setRuns(r);
    });
  }, []);

  useEffect(() => {
    api
      .getComparison({ model_id: modelId, task_id: taskId, run_id: runId })
      .then(setData);
  }, [modelId, taskId, runId]);

  const heatmapModelNames =
    data?.models.map((m) => m.model_name) || [];

  return (
    <div>
      <PageHeader
        title="Model Comparison Dashboard"
        description="Compare frontier LLMs on accuracy, citation fidelity, execution speed, token usage, and API cost using real evaluation data."
        actions={
          <div className="flex flex-wrap gap-2">
            <Select value={runId} onChange={(e) => setRunId(e.target.value)}>
              <option value="">All Runs</option>
              {runs.map((r) => (
                <option key={r.id} value={r.id}>{r.name}</option>
              ))}
            </Select>
            <Select value={taskId} onChange={(e) => setTaskId(e.target.value)}>
              <option value="">All Tasks</option>
              {tasks.map((t) => (
                <option key={t.id} value={t.id}>{t.name}</option>
              ))}
            </Select>
            <Select value={modelId} onChange={(e) => setModelId(e.target.value)}>
              <option value="">All Models</option>
              {models.map((m) => (
                <option key={m.id} value={m.id}>{m.name}</option>
              ))}
            </Select>
          </div>
        }
      />

      {!data || data.models.length === 0 ? (
        <EmptyState
          title="No model comparison data available"
          description="Execute a benchmark run across two or more models to populate comparison charts and the task-wise heatmap."
        />
      ) : (
        <div className="space-y-6">
          {data.best_model && (
            <div className="flex items-center justify-between rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4">
              <div className="flex items-center gap-3">
                <Award className="h-6 w-6 text-emerald-500" />
                <div>
                  <div className="text-xs font-semibold uppercase text-emerald-600 dark:text-emerald-400">
                    Best Performing Model
                  </div>
                  <div className="text-lg font-bold">{data.best_model.model_name}</div>
                </div>
              </div>
              <div className="text-right">
                <div className="text-2xl font-bold">{data.best_model.overall_score.toFixed(1)} / 100</div>
                <div className="text-xs text-zinc-500">
                  Citation accuracy {data.best_model.citation_accuracy.toFixed(1)}% · Failure rate{" "}
                  {data.best_model.failure_rate.toFixed(1)}%
                </div>
              </div>
            </div>
          )}

          {/* Charts Grid */}
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Overall Score & Accuracy Comparison</CardTitle>
                <CardDescription>Weighted score, extraction accuracy, and citation accuracy (0-100)</CardDescription>
              </CardHeader>
              <CardContent className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.models}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#27272a" opacity={0.3} />
                    <XAxis dataKey="model_name" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="overall_score" name="Overall Score" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="accuracy_score" name="Accuracy" fill="#10b981" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="citation_accuracy" name="Citations" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Execution Time Comparison (seconds)</CardTitle>
                <CardDescription>Average end-to-end latency per multi-step task</CardDescription>
              </CardHeader>
              <CardContent className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.models}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#27272a" opacity={0.3} />
                    <XAxis dataKey="model_name" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="avg_execution_time" name="Avg Latency (s)" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Token Consumption Comparison</CardTitle>
                <CardDescription>Total prompt + completion tokens consumed</CardDescription>
              </CardHeader>
              <CardContent className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.models}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#27272a" opacity={0.3} />
                    <XAxis dataKey="model_name" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="total_tokens" name="Total Tokens" fill="#6366f1" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Estimated API Cost Comparison (USD)</CardTitle>
                <CardDescription>Cumulative API spend across evaluated tasks</CardDescription>
              </CardHeader>
              <CardContent className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.models}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#27272a" opacity={0.3} />
                    <XAxis dataKey="model_name" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="estimated_cost_usd" name="Cost (USD)" fill="#ec4899" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </div>

          {/* Task-Wise Performance Heatmap */}
          {data.task_heatmap.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Task-Wise Performance Heatmap</CardTitle>
                <CardDescription>Average score (0–100) per model and benchmark task</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b text-left text-xs text-zinc-500">
                        <th className="pb-2">Task</th>
                        {heatmapModelNames.map((mName) => (
                          <th key={mName} className="pb-2 text-center">{mName}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
                      {data.task_heatmap.map((row) => (
                        <tr key={row.task_id}>
                          <td className="py-3 font-medium">{row.task_name}</td>
                          {heatmapModelNames.map((mName) => {
                            const score = row.scores[mName];
                            const bg =
                              score === undefined
                                ? "bg-zinc-100 dark:bg-zinc-900 text-zinc-400"
                                : score >= 85
                                ? "bg-emerald-500/20 text-emerald-700 dark:text-emerald-300"
                                : score >= 70
                                ? "bg-blue-500/20 text-blue-700 dark:text-blue-300"
                                : score >= 50
                                ? "bg-amber-500/20 text-amber-700 dark:text-amber-300"
                                : "bg-red-500/20 text-red-700 dark:text-red-300";
                            return (
                              <td key={mName} className="p-2 text-center">
                                <span className={`inline-block w-16 rounded-md py-1 text-xs font-semibold ${bg}`}>
                                  {score !== undefined ? score.toFixed(1) : "—"}
                                </span>
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          )}

          {/* Detailed Metrics Table */}
          <Card>
            <CardHeader>
              <CardTitle>Detailed Model Metrics</CardTitle>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-xs text-zinc-500">
                    <th className="pb-2">Model</th>
                    <th className="pb-2 text-right">Runs</th>
                    <th className="pb-2 text-right">Score</th>
                    <th className="pb-2 text-right">Accuracy</th>
                    <th className="pb-2 text-right">Citations</th>
                    <th className="pb-2 text-right">Avg Time</th>
                    <th className="pb-2 text-right">Tokens</th>
                    <th className="pb-2 text-right">Cost</th>
                    <th className="pb-2 text-right">Tools / Retries</th>
                    <th className="pb-2 text-right">Failure Rate</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
                  {data.models.map((m) => (
                    <tr key={m.model_id}>
                      <td className="py-3 font-medium">{m.model_name}</td>
                      <td className="py-3 text-right">{m.executions}</td>
                      <td className="py-3 text-right font-bold">{m.overall_score.toFixed(1)}</td>
                      <td className="py-3 text-right">{m.accuracy_score.toFixed(1)}%</td>
                      <td className="py-3 text-right">{m.citation_accuracy.toFixed(1)}%</td>
                      <td className="py-3 text-right">{formatDuration(m.avg_execution_time)}</td>
                      <td className="py-3 text-right">{formatTokens(m.total_tokens)}</td>
                      <td className="py-3 text-right">{formatCurrency(m.estimated_cost_usd)}</td>
                      <td className="py-3 text-right">{m.total_tool_calls} / {m.total_retries}</td>
                      <td className="py-3 text-right">{m.failure_rate.toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
