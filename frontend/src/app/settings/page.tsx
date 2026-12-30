"use client";

import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { RuntimeSettings } from "@/lib/types";
import { useTheme } from "@/components/layout/ThemeProvider";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  PageHeader,
} from "@/components/ui/primitives";

export default function SettingsPage() {
  const { theme, setTheme } = useTheme();
  const [settings, setSettings] = useState<RuntimeSettings | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getSettings()
      .then(setSettings)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to fetch settings."));
  }, []);

  return (
    <div>
      <PageHeader
        title="Settings"
        description="Inspect backend runtime limits, security configuration, sandboxed tool allowlist, and UI appearance."
      />

      {error && (
        <div className="mb-4 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-500">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Appearance</CardTitle>
            <CardDescription>Switch between clean dark and light dashboard themes.</CardDescription>
          </CardHeader>
          <CardContent className="flex gap-3">
            <Button variant={theme === "dark" ? "primary" : "outline"} onClick={() => setTheme("dark")}>
              Dark Theme
            </Button>
            <Button variant={theme === "light" ? "primary" : "outline"} onClick={() => setTheme("light")}>
              Light Theme
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Environment API Keys</CardTitle>
            <CardDescription>Status of provider keys detected from backend environment variables.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {settings
              ? Object.entries(settings.env_keys_present).map(([k, present]) => (
                  <div key={k} className="flex items-center justify-between text-sm">
                    <code className="text-xs">{k}</code>
                    <Badge tone={present ? "success" : "warning"}>
                      {present ? "Set in .env" : "Not set"}
                    </Badge>
                  </div>
                ))
              : "Loading…"}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Execution & Security Guardrails</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {settings ? (
              <>
                <div className="flex justify-between"><span className="text-zinc-500">Database Dialect</span><span className="font-mono">{settings.database_dialect}</span></div>
                <div className="flex justify-between"><span className="text-zinc-500">Max Upload Size</span><span>{settings.max_upload_size_mb} MB</span></div>
                <div className="flex justify-between"><span className="text-zinc-500">Default Max Tool Calls</span><span>{settings.default_max_tool_calls}</span></div>
                <div className="flex justify-between"><span className="text-zinc-500">Execution Timeout</span><span>{settings.default_execution_timeout_seconds}s</span></div>
                <div className="flex justify-between"><span className="text-zinc-500">Request Timeout</span><span>{settings.default_request_timeout_seconds}s</span></div>
                <div className="flex justify-between"><span className="text-zinc-500">Max Retries</span><span>{settings.default_max_retries}</span></div>
                <div className="flex justify-between"><span className="text-zinc-500">Concurrency Limit</span><span>{settings.default_concurrency_limit}</span></div>
              </>
            ) : (
              "Loading…"
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Registered Sandboxed Tools</CardTitle>
            <CardDescription>Allowlisted tools available to evaluated AI agents.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {(settings?.available_tools || []).map((t) => (
              <Badge key={t} tone="info" className="font-mono">
                {t}
              </Badge>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
