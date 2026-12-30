"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, Clock, Wrench, XCircle } from "lucide-react";
import { api } from "@/lib/api";
import type { TaskExecution, TrajectoryDetail } from "@/lib/types";
import { formatCurrency, formatDate, formatDuration, formatTokens } from "@/lib/utils";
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
  StatusBadge,
} from "@/components/ui/primitives";

function TrajectoryExplorerInner() {
  const searchParams = useSearchParams();
  const initialId = searchParams.get("executionId") || "";

  const [executions, setExecutions] = useState<TaskExecution[]>([]);
  const [selectedId, setSelectedId] = useState<string>(initialId);
  const [trajectory, setTrajectory] = useState<TrajectoryDetail | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.listExecutions().then((list) => {
      setExecutions(list);
      if (!selectedId && list.length > 0) setSelectedId(list[0].id);
    });
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    setLoading(true);
    api
      .getTrajectory(selectedId)
      .then(setTrajectory)
      .finally(() => setLoading(false));
  }, [selectedId]);

  return (
    <div>
      <PageHeader
        title="Trajectory Explorer"
        description="Inspect step-by-step observable execution events, tool arguments, tool outputs, token usage, and automated grading."
        actions={
          <Select
            className="max-w-md"
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
          >
            {executions.map((ex) => (
              <option key={ex.id} value={ex.id}>
                {ex.model_name || ex.model_id} — {ex.task_name || ex.task_id} ({ex.status})
              </option>
            ))}
          </Select>
        }
      />

      {!trajectory ? (
        <EmptyState
          title={loading ? "Loading trajectory…" : "No execution trajectories yet"}
          description="Run a benchmark to inspect every model call, tool invocation, retry, and evaluation score."
        />
      ) : (
        <div className="space-y-6">
          {/* Summary Strip */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <Card>
              <CardContent className="pt-4">
                <div className="text-xs text-zinc-500">Status</div>
                <div className="mt-1"><StatusBadge status={trajectory.execution.status} /></div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-4">
                <div className="text-xs text-zinc-500">Overall Score</div>
                <div className="mt-1 text-xl font-bold">
                  {trajectory.execution.evaluation
                    ? `${trajectory.execution.evaluation.overall_score.toFixed(1)} / 100`
                    : "—"}
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-4">
                <div className="text-xs text-zinc-500">Tool Calls / Retries</div>
                <div className="mt-1 text-xl font-bold">
                  {trajectory.execution.tool_call_count} / {trajectory.execution.retry_count}
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-4">
                <div className="text-xs text-zinc-500">Tokens / Cost</div>
                <div className="mt-1 text-sm font-semibold">
                  {formatTokens(trajectory.execution.total_tokens)} ·{" "}
                  {formatCurrency(trajectory.execution.estimated_cost_usd)}
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-4">
                <div className="text-xs text-zinc-500">Duration</div>
                <div className="mt-1 text-xl font-bold">
                  {formatDuration(trajectory.execution.duration_seconds)}
                </div>
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            {/* Step-by-Step Timeline */}
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>Execution Timeline ({trajectory.events.length} events)</CardTitle>
                <CardDescription>
                  Observable execution events without hidden chain-of-thought.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ol className="relative border-l border-zinc-200 dark:border-zinc-800 ml-3 space-y-5">
                  {trajectory.events.map((ev) => (
                    <li key={ev.id} className="ml-6">
                      <span className="absolute -left-2.5 flex h-5 w-5 items-center justify-center rounded-full bg-zinc-100 ring-4 ring-white dark:bg-zinc-900 dark:ring-zinc-950">
                        {ev.status === "error" || ev.status === "timeout" ? (
                          <XCircle className="h-3.5 w-3.5 text-red-500" />
                        ) : ev.event_type.startsWith("TOOL_") ? (
                          <Wrench className="h-3 w-3 text-blue-500" />
                        ) : (
                          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                        )}
                      </span>
                      <div className="rounded-lg border border-zinc-200 p-3 dark:border-zinc-800">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="text-xs font-mono text-zinc-400">#{ev.sequence_number}</span>
                            <Badge tone="info" className="font-mono text-[11px]">{ev.event_type}</Badge>
                            <StatusBadge status={ev.status} />
                          </div>
                          <div className="flex items-center gap-2 text-[11px] text-zinc-500">
                            {ev.duration_ms !== null && ev.duration_ms !== undefined && (
                              <span className="inline-flex items-center gap-1">
                                <Clock className="h-3 w-3" /> {ev.duration_ms}ms
                              </span>
                            )}
                            <span>{formatDate(ev.created_at)}</span>
                          </div>
                        </div>
                        <p className="mt-2 text-xs text-zinc-700 dark:text-zinc-300">{ev.summary}</p>
                        {ev.error_details && (
                          <pre className="mt-2 overflow-x-auto rounded bg-red-500/10 p-2 text-[11px] text-red-500">
                            {ev.error_details}
                          </pre>
                        )}
                        {(Object.keys(ev.input_metadata || {}).length > 0 ||
                          Object.keys(ev.output_metadata || {}).length > 0) && (
                          <details className="mt-2">
                            <summary className="cursor-pointer text-[11px] font-medium text-blue-600 dark:text-blue-400">
                              Inspect metadata
                            </summary>
                            <pre className="mt-1.5 max-h-60 overflow-auto rounded bg-zinc-100 p-2 text-[11px] dark:bg-zinc-900">
                              {JSON.stringify(
                                {
                                  input: ev.input_metadata,
                                  output: ev.output_metadata,
                                },
                                null,
                                2
                              )}
                            </pre>
                          </details>
                        )}
                      </div>
                    </li>
                  ))}
                </ol>
              </CardContent>
            </Card>

            {/* Grading Breakdown + Final Output */}
            <div className="space-y-6">
              {trajectory.execution.evaluation && (
                <Card>
                  <CardHeader>
                    <CardTitle>Automated Grading Breakdown</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2.5 text-xs">
                    {[
                      ["Accuracy", trajectory.execution.evaluation.accuracy_score],
                      ["Calculation", trajectory.execution.evaluation.calculation_score],
                      ["Tool Use", trajectory.execution.evaluation.tool_use_score],
                      ["Citation Accuracy", trajectory.execution.evaluation.citation_score],
                      ["Completeness", trajectory.execution.evaluation.completeness_score],
                      ["Format Compliance", trajectory.execution.evaluation.format_compliance_score],
                      ["Reliability", trajectory.execution.evaluation.reliability_score],
                      ["Efficiency", trajectory.execution.evaluation.efficiency_score],
                    ].map(([label, val]) => (
                      <div key={String(label)}>
                        <div className="flex justify-between mb-1">
                          <span className="text-zinc-500">{label}</span>
                          <span className="font-semibold">{Number(val).toFixed(1)}%</span>
                        </div>
                        <div className="h-1.5 w-full rounded-full bg-zinc-200 dark:bg-zinc-800">
                          <div
                            className="h-1.5 rounded-full bg-blue-600"
                            style={{ width: `${Math.min(100, Number(val))}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </CardContent>
                </Card>
              )}

              <Card>
                <CardHeader>
                  <CardTitle>Final Output</CardTitle>
                </CardHeader>
                <CardContent>
                  <pre className="max-h-80 overflow-auto rounded-lg bg-zinc-100 p-3 text-xs dark:bg-zinc-900">
                    {trajectory.execution.final_output_json
                      ? JSON.stringify(trajectory.execution.final_output_json, null, 2)
                      : trajectory.execution.final_output_text ||
                        trajectory.execution.error_message ||
                        "No output captured."}
                  </pre>
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function TrajectoriesPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-zinc-500">Loading trajectories…</div>}>
      <TrajectoryExplorerInner />
    </Suspense>
  );
}
