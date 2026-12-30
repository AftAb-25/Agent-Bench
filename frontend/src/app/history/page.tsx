"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Play, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import type { BenchmarkRun } from "@/lib/types";
import { formatDate } from "@/lib/utils";
import {
  Button,
  Card,
  CardContent,
  EmptyState,
  PageHeader,
  StatusBadge,
} from "@/components/ui/primitives";

export default function HistoryPage() {
  const [runs, setRuns] = useState<BenchmarkRun[]>([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      setRuns(await api.listRuns());
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div>
      <PageHeader
        title="Benchmark History"
        description="Complete persisted history of benchmark runs stored in PostgreSQL."
        actions={
          <>
            <Button variant="outline" onClick={load} disabled={loading}>
              <RefreshCw className="h-4 w-4" /> Refresh
            </Button>
            <Link href="/runs/new">
              <Button>
                <Play className="h-4 w-4" /> New Run
              </Button>
            </Link>
          </>
        }
      />

      <Card>
        <CardContent className="pt-5">
          {runs.length === 0 ? (
            <EmptyState
              title="No benchmark history yet"
              description="Start a benchmark run to record executions, trajectories, and model comparisons."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-xs text-zinc-500">
                    <th className="pb-2">Run Name</th>
                    <th className="pb-2">Status</th>
                    <th className="pb-2">Mode</th>
                    <th className="pb-2">Models / Tasks</th>
                    <th className="pb-2">Progress</th>
                    <th className="pb-2">Created</th>
                    <th className="pb-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
                  {runs.map((run) => (
                    <tr key={run.id}>
                      <td className="py-3 font-medium">
                        <div>{run.name}</div>
                        <div className="text-[11px] font-mono text-zinc-400">{run.id.slice(0, 8)}</div>
                      </td>
                      <td className="py-3"><StatusBadge status={run.status} /></td>
                      <td className="py-3 capitalize text-zinc-500">{run.execution_mode}</td>
                      <td className="py-3 text-xs text-zinc-500">
                        {run.selected_model_ids.length} model(s) · {run.selected_task_ids.length} task(s)
                      </td>
                      <td className="py-3 text-xs text-zinc-500">
                        {run.completed_executions}/{run.total_executions} ok
                        {run.failed_executions > 0 ? `, ${run.failed_executions} failed` : ""}
                      </td>
                      <td className="py-3 text-xs text-zinc-500">{formatDate(run.created_at)}</td>
                      <td className="py-3 text-right space-x-2">
                        <Link href={`/monitor?runId=${run.id}`}>
                          <Button variant="outline" size="sm">Monitor</Button>
                        </Link>
                        <Link href={`/compare`}>
                          <Button variant="ghost" size="sm">Compare</Button>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
