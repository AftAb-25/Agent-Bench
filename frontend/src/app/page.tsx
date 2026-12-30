"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  Award,
  Coins,
  Cpu,
  FileText,
  ListChecks,
  Play,
  RefreshCw,
} from "lucide-react";
import { api } from "@/lib/api";
import type { OverviewData } from "@/lib/types";
import { formatCurrency, formatDate, formatTokens } from "@/lib/utils";
import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  PageHeader,
  StatusBadge,
} from "@/components/ui/primitives";

export default function OverviewPage() {
  const [data, setData] = useState<OverviewData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await api.getOverview());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load overview metrics.");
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
        title="Overview Dashboard"
        description="Real-time operational overview of configured frontier LLMs, benchmark runs, and evaluation metrics."
        actions={
          <>
            <Button variant="outline" onClick={load} disabled={loading}>
              <RefreshCw className="h-4 w-4" /> Refresh
            </Button>
            <Link href="/runs/new">
              <Button>
                <Play className="h-4 w-4" /> New Benchmark Run
              </Button>
            </Link>
          </>
        }
      />

      {error && (
        <div className="mb-6 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-600 dark:text-red-400">
          {error}
        </div>
      )}

      {/* KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 mb-6">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-xs font-medium text-zinc-500">Configured Models</CardTitle>
            <Cpu className="h-4 w-4 text-blue-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {loading ? "—" : `${data?.counts.configured_models ?? 0} / ${data?.counts.models ?? 0}`}
            </div>
            <p className="mt-1 text-xs text-zinc-500">
              {data?.counts.tasks ?? 0} benchmark tasks · {data?.counts.documents ?? 0} PDFs
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-xs font-medium text-zinc-500">Average Benchmark Score</CardTitle>
            <Award className="h-4 w-4 text-emerald-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {loading
                ? "—"
                : data?.metrics.average_score !== null && data?.metrics.average_score !== undefined
                ? `${data.metrics.average_score.toFixed(1)} / 100`
                : "No runs yet"}
            </div>
            <p className="mt-1 text-xs text-zinc-500">
              {data?.metrics.success_rate !== null && data?.metrics.success_rate !== undefined
                ? `${data.metrics.success_rate}% execution completion rate`
                : "Run a benchmark to compute scores"}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-xs font-medium text-zinc-500">Total Token Usage</CardTitle>
            <Activity className="h-4 w-4 text-purple-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {loading ? "—" : formatTokens(data?.metrics.total_tokens ?? 0)}
            </div>
            <p className="mt-1 text-xs text-zinc-500">
              Across {data?.counts.executions ?? 0} task executions
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-xs font-medium text-zinc-500">Estimated API Spend</CardTitle>
            <Coins className="h-4 w-4 text-amber-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {loading ? "—" : formatCurrency(data?.metrics.total_cost_usd ?? 0)}
            </div>
            <p className="mt-1 text-xs text-zinc-500">
              {data?.counts.active_runs ?? 0} active run(s)
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Best Performing Model + Quick Actions */}
      <div className="grid gap-6 lg:grid-cols-3 mb-6">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Top Performing Model (Actual Evaluation Data)</CardTitle>
            <CardDescription>
              Dynamically computed from persisted automated grading scores across completed executions.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {data?.best_performing_model ? (
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4">
                <div>
                  <div className="text-xs uppercase tracking-wider text-emerald-600 dark:text-emerald-400 font-semibold">
                    Highest Weighted Score
                  </div>
                  <div className="mt-1 text-xl font-bold">
                    {data.best_performing_model.model_name}
                  </div>
                  <div className="mt-1 text-xs text-zinc-500">
                    Evaluated across {data.best_performing_model.executions} task execution(s)
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-3xl font-bold text-emerald-600 dark:text-emerald-400">
                    {data.best_performing_model.average_score.toFixed(1)}
                  </div>
                  <div className="text-xs text-zinc-500">out of 100</div>
                </div>
              </div>
            ) : (
              <EmptyState
                title="No evaluated executions yet"
                description="Configure at least one model API key, upload or load sample financial PDFs, and launch a benchmark run to see real model rankings."
                action={
                  <Link href="/runs/new">
                    <Button size="sm">Launch First Benchmark</Button>
                  </Link>
                }
              />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Quick Setup Checklist</CardTitle>
            <CardDescription>Steps to run an end-to-end evaluation</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <Link
              href="/models"
              className="flex items-center justify-between rounded-lg border border-zinc-200 p-3 text-sm hover:bg-zinc-50 dark:border-zinc-800 dark:hover:bg-zinc-900"
            >
              <span className="flex items-center gap-2 font-medium">
                <Cpu className="h-4 w-4 text-blue-500" /> Configure Provider Keys
              </span>
              <span className="text-xs text-zinc-500">
                {data?.counts.configured_models ?? 0} ready
              </span>
            </Link>
            <Link
              href="/tasks"
              className="flex items-center justify-between rounded-lg border border-zinc-200 p-3 text-sm hover:bg-zinc-50 dark:border-zinc-800 dark:hover:bg-zinc-900"
            >
              <span className="flex items-center gap-2 font-medium">
                <FileText className="h-4 w-4 text-purple-500" /> Upload Financial PDFs
              </span>
              <span className="text-xs text-zinc-500">
                {data?.counts.documents ?? 0} docs
              </span>
            </Link>
            <Link
              href="/tasks"
              className="flex items-center justify-between rounded-lg border border-zinc-200 p-3 text-sm hover:bg-zinc-50 dark:border-zinc-800 dark:hover:bg-zinc-900"
            >
              <span className="flex items-center gap-2 font-medium">
                <ListChecks className="h-4 w-4 text-emerald-500" /> Review Benchmark Tasks
              </span>
              <span className="text-xs text-zinc-500">
                {data?.counts.tasks ?? 0} tasks
              </span>
            </Link>
          </CardContent>
        </Card>
      </div>

      {/* Recent Runs */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle>Recent Benchmark Runs</CardTitle>
            <CardDescription>Latest evaluation runs stored in the database</CardDescription>
          </div>
          <Link href="/history">
            <Button variant="ghost" size="sm">View All</Button>
          </Link>
        </CardHeader>
        <CardContent>
          {data?.recent_runs && data.recent_runs.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-xs text-zinc-500">
                    <th className="pb-2 font-medium">Run Name</th>
                    <th className="pb-2 font-medium">Status</th>
                    <th className="pb-2 font-medium">Mode</th>
                    <th className="pb-2 font-medium">Progress</th>
                    <th className="pb-2 font-medium">Created</th>
                    <th className="pb-2 text-right font-medium">Inspect</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
                  {data.recent_runs.map((run) => (
                    <tr key={run.id} className="hover:bg-zinc-50/50 dark:hover:bg-zinc-900/50">
                      <td className="py-3 font-medium">{run.name}</td>
                      <td className="py-3">
                        <StatusBadge status={run.status} />
                      </td>
                      <td className="py-3 capitalize text-zinc-500">{run.execution_mode}</td>
                      <td className="py-3 text-zinc-500">
                        {run.completed_executions}/{run.total_executions} done
                        {run.failed_executions > 0 && ` (${run.failed_executions} failed)`}
                      </td>
                      <td className="py-3 text-xs text-zinc-500">{formatDate(run.created_at)}</td>
                      <td className="py-3 text-right">
                        <Link href={`/monitor?runId=${run.id}`}>
                          <Button variant="outline" size="sm">Open</Button>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState
              title="No benchmark runs recorded"
              description="Create a benchmark run to evaluate GPT, Claude, and Gemini on multi-step financial tasks."
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
