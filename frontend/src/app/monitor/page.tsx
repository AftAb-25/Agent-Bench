"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Activity, RefreshCw, Square } from "lucide-react";
import { api } from "@/lib/api";
import type { BenchmarkRun } from "@/lib/types";
import { formatCurrency, formatDuration, formatTokens } from "@/lib/utils";
import {
  Button,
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

interface LiveStreamEvent {
  event_type: string;
  summary?: string;
  status?: string;
  timestamp?: string;
  execution_id?: string;
}

function LiveMonitorInner() {
  const searchParams = useSearchParams();
  const initialRunId = searchParams.get("runId") || "";

  const [runs, setRuns] = useState<BenchmarkRun[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string>(initialRunId);
  const [runDetail, setRunDetail] = useState<BenchmarkRun | null>(null);
  const [streamEvents, setStreamEvents] = useState<LiveStreamEvent[]>([]);
  const [connected, setConnected] = useState(false);

  const loadRuns = async () => {
    const list = await api.listRuns();
    setRuns(list);
    if (!selectedRunId && list.length > 0) {
      setSelectedRunId(list[0].id);
    }
  };

  const loadDetail = async (id: string) => {
    if (!id) return;
    try {
      setRunDetail(await api.getRun(id));
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadRuns();
  }, []);

  useEffect(() => {
    if (!selectedRunId) return;
    loadDetail(selectedRunId);
    setStreamEvents([]);

    const es = new EventSource(api.getStreamUrl(selectedRunId));
    es.onopen = () => setConnected(true);
    es.onmessage = (msg) => {
      try {
        const parsed: LiveStreamEvent = JSON.parse(msg.data);
        if (parsed.event_type !== "HEARTBEAT") {
          setStreamEvents((prev) => [parsed, ...prev].slice(0, 100));
          loadDetail(selectedRunId);
        }
      } catch {
        // ignore parse error
      }
    };
    es.onerror = () => setConnected(false);

    return () => {
      es.close();
      setConnected(false);
    };
  }, [selectedRunId]);

  const handleStop = async () => {
    if (!selectedRunId) return;
    await api.stopRun(selectedRunId);
    await loadDetail(selectedRunId);
  };

  const pct =
    runDetail && runDetail.total_executions > 0
      ? Math.round(
          ((runDetail.completed_executions + runDetail.failed_executions) /
            runDetail.total_executions) *
            100
        )
      : 0;

  return (
    <div>
      <PageHeader
        title="Live Execution Monitor"
        description="Stream real-time agent tool calls, retries, and grading results over Server-Sent Events (SSE)."
        actions={
          <div className="flex items-center gap-2">
            <Select
              value={selectedRunId}
              onChange={(e) => setSelectedRunId(e.target.value)}
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name} ({r.status})
                </option>
              ))}
            </Select>
            <Button variant="outline" onClick={() => loadDetail(selectedRunId)}>
              <RefreshCw className="h-4 w-4" />
            </Button>
            {runDetail && ["pending", "running"].includes(runDetail.status) && (
              <Button variant="danger" onClick={handleStop}>
                <Square className="h-4 w-4" /> Stop Run
              </Button>
            )}
          </div>
        }
      />

      {!runDetail ? (
        <EmptyState
          title="No benchmark run selected"
          description="Start a new benchmark run to watch live multi-step tool execution and grading."
          action={
            <Link href="/runs/new">
              <Button size="sm">New Benchmark Run</Button>
            </Link>
          }
        />
      ) : (
        <div className="space-y-6">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <div className="flex items-center gap-2">
                  <CardTitle className="text-base">{runDetail.name}</CardTitle>
                  <StatusBadge status={runDetail.status} />
                </div>
                <CardDescription>
                  Mode: {runDetail.execution_mode} · {runDetail.completed_executions} completed,{" "}
                  {runDetail.failed_executions} failed of {runDetail.total_executions} total
                </CardDescription>
              </div>
              <div className="flex items-center gap-2 text-xs text-zinc-500">
                <span
                  className={`h-2 w-2 rounded-full ${
                    connected ? "bg-emerald-500 animate-pulse" : "bg-zinc-400"
                  }`}
                />
                {connected ? "SSE Connected" : "Stream Idle"}
              </div>
            </CardHeader>
            <CardContent>
              <div className="h-2.5 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                <div
                  className="h-full bg-blue-600 transition-all duration-300"
                  style={{ width: `${pct}%` }}
                />
              </div>
            </CardContent>
          </Card>

          <div className="grid gap-6 lg:grid-cols-3">
            {/* Executions Table */}
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>Task Executions</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b text-left text-xs text-zinc-500">
                        <th className="pb-2">Model</th>
                        <th className="pb-2">Task</th>
                        <th className="pb-2">Status</th>
                        <th className="pb-2 text-right">Score</th>
                        <th className="pb-2 text-right">Tools</th>
                        <th className="pb-2 text-right">Tokens / Cost</th>
                        <th className="pb-2 text-right">Time</th>
                        <th className="pb-2 text-right">Trace</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
                      {(runDetail.executions || []).map((ex) => (
                        <tr key={ex.id}>
                          <td className="py-3 font-medium">{ex.model_name || ex.model_id}</td>
                          <td className="py-3 text-xs text-zinc-500">{ex.task_name || ex.task_id}</td>
                          <td className="py-3"><StatusBadge status={ex.status} /></td>
                          <td className="py-3 text-right font-semibold">
                            {ex.evaluation ? `${ex.evaluation.overall_score.toFixed(1)}` : "—"}
                          </td>
                          <td className="py-3 text-right text-zinc-500">{ex.tool_call_count}</td>
                          <td className="py-3 text-right text-xs text-zinc-500">
                            {formatTokens(ex.total_tokens)} · {formatCurrency(ex.estimated_cost_usd)}
                          </td>
                          <td className="py-3 text-right text-xs text-zinc-500">
                            {formatDuration(ex.duration_seconds)}
                          </td>
                          <td className="py-3 text-right">
                            <Link href={`/trajectories?executionId=${ex.id}`}>
                              <Button variant="ghost" size="sm">Inspect</Button>
                            </Link>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>

            {/* Live Event Feed */}
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Activity className="h-4 w-4 text-blue-500" /> Live Event Stream
                </CardTitle>
              </CardHeader>
              <CardContent>
                {streamEvents.length === 0 ? (
                  <p className="text-xs text-zinc-500 py-8 text-center">
                    Waiting for live events… Completed runs can be inspected in Trajectory Explorer.
                  </p>
                ) : (
                  <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                    {streamEvents.map((ev, idx) => (
                      <div
                        key={idx}
                        className="rounded-lg border border-zinc-200 p-2.5 text-xs dark:border-zinc-800"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono font-semibold text-blue-600 dark:text-blue-400">
                            {ev.event_type}
                          </span>
                          {ev.status && <StatusBadge status={ev.status} />}
                        </div>
                        {ev.summary && (
                          <p className="mt-1 text-zinc-600 dark:text-zinc-300">{ev.summary}</p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}

export default function LiveMonitorPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-zinc-500">Loading monitor…</div>}>
      <LiveMonitorInner />
    </Suspense>
  );
}
