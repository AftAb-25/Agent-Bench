"use client";

import React, { useEffect, useState } from "react";
import { Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { AlertTriangle, Wrench } from "lucide-react";
import { api } from "@/lib/api";
import type { BenchmarkRun, FailureAnalysisData, ModelConfig } from "@/lib/types";
import { formatCategoryLabel } from "@/lib/utils";
import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  PageHeader,
  Select,
} from "@/components/ui/primitives";

const PIE_COLORS = [
  "#ef4444",
  "#f59e0b",
  "#8b5cf6",
  "#3b82f6",
  "#ec4899",
  "#14b8a6",
  "#64748b",
];

export default function FailureAnalysisPage() {
  const [data, setData] = useState<FailureAnalysisData | null>(null);
  const [models, setModels] = useState<ModelConfig[]>([]);
  const [runs, setRuns] = useState<BenchmarkRun[]>([]);
  const [modelId, setModelId] = useState("");
  const [runId, setRunId] = useState("");

  useEffect(() => {
    Promise.all([api.listModels(), api.listRuns()]).then(([m, r]) => {
      setModels(m);
      setRuns(r);
    });
  }, []);

  useEffect(() => {
    api.getFailures({ model_id: modelId, run_id: runId }).then(setData);
  }, [modelId, runId]);

  const nonZero = (data?.distribution || []).filter((d) => d.count > 0);

  return (
    <div>
      <PageHeader
        title="Failure Mode Analysis"
        description="Automatically categorized agent failure taxonomy, percentages, representative evidence, and engineering remediations."
        actions={
          <div className="flex gap-2">
            <Select value={runId} onChange={(e) => setRunId(e.target.value)}>
              <option value="">All Runs</option>
              {runs.map((r) => (
                <option key={r.id} value={r.id}>{r.name}</option>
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

      {!data ? (
        <EmptyState title="Loading failure analysis…" description="Aggregating failure records from PostgreSQL." />
      ) : (
        <div className="space-y-6">
          {/* Summary Banner */}
          <Card>
            <CardContent className="pt-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="flex items-start gap-3">
                <AlertTriangle className="h-5 w-5 text-amber-500 shrink-0 mt-0.5" />
                <div>
                  <div className="text-sm font-semibold">Diagnostic Summary</div>
                  <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-300">
                    {data.summary_statement}
                  </p>
                </div>
              </div>
              <div className="flex gap-6 text-right shrink-0">
                <div>
                  <div className="text-xs text-zinc-500">Executions</div>
                  <div className="text-lg font-bold">{data.total_executions}</div>
                </div>
                <div>
                  <div className="text-xs text-zinc-500">Completed</div>
                  <div className="text-lg font-bold text-emerald-500">{data.successful_executions}</div>
                </div>
                <div>
                  <div className="text-xs text-zinc-500">Defects Logged</div>
                  <div className="text-lg font-bold text-red-500">{data.total_failure_records}</div>
                </div>
              </div>
            </CardContent>
          </Card>

          {nonZero.length === 0 ? (
            <EmptyState
              title="No failure modes recorded"
              description="Once benchmark runs produce defects (such as unit mismatches, citation drift, or calculation errors), their real distribution and examples will appear here."
            />
          ) : (
            <div className="grid gap-6 lg:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>Failure Category Distribution</CardTitle>
                  <CardDescription>Share of recorded failure modes across the 7 canonical categories</CardDescription>
                </CardHeader>
                <CardContent className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={nonZero.map((d) => ({
                          name: formatCategoryLabel(d.category),
                          value: d.count,
                        }))}
                        dataKey="value"
                        nameKey="name"
                        cx="50%"
                        cy="50%"
                        outerRadius={90}
                        label
                      >
                        {nonZero.map((_, idx) => (
                          <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip />
                      <Legend />
                    </PieChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Category Breakdown & Remediations</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4 max-h-96 overflow-y-auto">
                  {nonZero.map((item) => (
                    <div key={item.category} className="rounded-lg border border-zinc-200 p-3 dark:border-zinc-800">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-sm">{formatCategoryLabel(item.category)}</span>
                        <Badge tone="danger">
                          {item.count} ({item.percentage}%)
                        </Badge>
                      </div>
                      <p className="mt-2 flex items-start gap-1.5 text-xs text-zinc-600 dark:text-zinc-300">
                        <Wrench className="h-3.5 w-3.5 text-blue-500 shrink-0 mt-0.5" />
                        <span>{item.suggested_fix}</span>
                      </p>
                      {item.examples.length > 0 && (
                        <div className="mt-2 space-y-1 border-t border-zinc-200 pt-2 dark:border-zinc-800">
                          {item.examples.map((ex) => (
                            <p key={ex.id} className="text-[11px] text-zinc-500">
                              • {ex.description}
                            </p>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
