"use client";

import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { api } from "@/lib/api";
import type { BenchmarkReport, BenchmarkRun } from "@/lib/types";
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
  PageHeader,
  Select,
} from "@/components/ui/primitives";

export default function ReportsPage() {
  const [runs, setRuns] = useState<BenchmarkRun[]>([]);
  const [reports, setReports] = useState<BenchmarkReport[]>([]);
  const [selectedRunId, setSelectedRunId] = useState("");
  const [generating, setGenerating] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    const [r, rep] = await Promise.all([api.listRuns(), api.listReports()]);
    setRuns(r);
    setReports(rep);
    if (!selectedRunId && r.length > 0) setSelectedRunId(r[0].id);
  };

  useEffect(() => {
    load();
  }, []);

  const handleGenerate = async (fmt: "csv" | "json" | "pdf") => {
    if (!selectedRunId) return;
    setGenerating(fmt);
    setError(null);
    try {
      await api.generateReport(selectedRunId, fmt);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate report.");
    } finally {
      setGenerating(null);
    }
  };

  return (
    <div>
      <PageHeader
        title="Reports & Exports"
        description="Export benchmark evaluation results as CSV, structured JSON, or formatted executive PDF reports."
      />

      {error && (
        <div className="mb-4 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-500">
          {error}
        </div>
      )}

      <Card className="mb-6">
        <CardHeader>
          <CardTitle>Generate New Export</CardTitle>
          <CardDescription>Select a benchmark run and export format.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center gap-3">
          <Select
            className="min-w-64"
            value={selectedRunId}
            onChange={(e) => setSelectedRunId(e.target.value)}
          >
            {runs.length === 0 && <option value="">No runs available</option>}
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name} ({r.status})
              </option>
            ))}
          </Select>
          <Button
            variant="primary"
            disabled={!selectedRunId || generating !== null}
            onClick={() => handleGenerate("pdf")}
          >
            <FileText className="h-4 w-4" />
            {generating === "pdf" ? "Generating PDF…" : "Export PDF Report"}
          </Button>
          <Button
            variant="outline"
            disabled={!selectedRunId || generating !== null}
            onClick={() => handleGenerate("csv")}
          >
            <FileSpreadsheet className="h-4 w-4" />
            {generating === "csv" ? "Generating CSV…" : "Export CSV"}
          </Button>
          <Button
            variant="outline"
            disabled={!selectedRunId || generating !== null}
            onClick={() => handleGenerate("json")}
          >
            {generating === "json" ? "Generating JSON…" : "Export JSON"}
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Generated Reports ({reports.length})</CardTitle>
        </CardHeader>
        <CardContent>
          {reports.length === 0 ? (
            <EmptyState
              title="No reports exported yet"
              description="Generate a PDF, CSV, or JSON report from any benchmark run above."
            />
          ) : (
            <div className="divide-y divide-zinc-200 dark:divide-zinc-800">
              {reports.map((rep) => (
                <div key={rep.id} className="flex items-center justify-between py-3 gap-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-medium text-sm">{rep.filename}</span>
                      <Badge tone="info" className="uppercase">{rep.report_format}</Badge>
                    </div>
                    <p className="mt-0.5 text-xs text-zinc-500">
                      Run {rep.run_id.slice(0, 8)} · {formatBytes(rep.file_size_bytes)} ·{" "}
                      {formatDate(rep.created_at)}
                    </p>
                  </div>
                  <a href={api.getReportDownloadUrl(rep.id)} download>
                    <Button variant="outline" size="sm">
                      <Download className="h-3.5 w-3.5" /> Download
                    </Button>
                  </a>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
