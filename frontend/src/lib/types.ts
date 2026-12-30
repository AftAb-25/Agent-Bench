export interface ModelConfig {
  id: string;
  name: string;
  provider: "openai" | "anthropic" | "google";
  model_identifier: string;
  env_var_name?: string | null;
  is_enabled: boolean;
  is_configured: boolean;
  connection_status: "unconfigured" | "configured" | "verified" | "error" | string;
  last_error?: string | null;
  api_key_masked?: string | null;
  input_cost_per_1k: number;
  output_cost_per_1k: number;
  config: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface ModelValidationResult {
  model_id: string;
  provider: string;
  model_identifier: string;
  valid: boolean;
  status: string;
  message: string;
  latency_ms?: number | null;
}

export interface BenchmarkTask {
  id: string;
  slug: string;
  name: string;
  category: string;
  description: string;
  prompt_template: string;
  required_tools: string[];
  expected_schema: Record<string, unknown>;
  ground_truth: Record<string, unknown>;
  grading_weights: Record<string, number>;
  numeric_tolerance: number;
  is_predefined: boolean;
  created_at: string;
  updated_at: string;
}

export interface UploadedDocument {
  id: string;
  filename: string;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  page_count: number;
  extraction_status: string;
  is_scanned: boolean;
  ocr_warning?: string | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface EvaluationResult {
  id: string;
  execution_id: string;
  overall_score: number;
  accuracy_score: number;
  calculation_score: number;
  tool_use_score: number;
  citation_score: number;
  completeness_score: number;
  format_compliance_score: number;
  reliability_score: number;
  efficiency_score: number;
  grading_weights: Record<string, number>;
  detailed_breakdown: Record<string, unknown>;
  passed: boolean;
  created_at: string;
}

export interface FailureRecord {
  id: string;
  execution_id: string;
  run_id: string;
  task_id: string;
  model_id: string;
  category: string;
  severity: string;
  description: string;
  evidence: Record<string, unknown>;
  suggested_fix: string;
  created_at: string;
}

export interface TaskExecution {
  id: string;
  run_id: string;
  task_id: string;
  task_name?: string | null;
  model_id: string;
  model_name?: string | null;
  provider?: string | null;
  status: string;
  step_count: number;
  tool_call_count: number;
  retry_count: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number;
  duration_seconds: number;
  final_output_text?: string | null;
  final_output_json?: Record<string, unknown> | null;
  error_message?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
  evaluation?: EvaluationResult | null;
  failures: FailureRecord[];
}

export interface BenchmarkRun {
  id: string;
  name: string;
  description?: string | null;
  status: string;
  execution_mode: "sequential" | "concurrent" | string;
  selected_model_ids: string[];
  selected_task_ids: string[];
  document_ids: string[];
  run_config: Record<string, unknown>;
  total_executions: number;
  completed_executions: number;
  failed_executions: number;
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
  executions?: TaskExecution[];
}

export interface ExecutionEvent {
  id: string;
  execution_id: string;
  task_id: string;
  model_id: string;
  sequence_number: number;
  event_type: string;
  status: string;
  summary: string;
  input_metadata: Record<string, unknown>;
  output_metadata: Record<string, unknown>;
  error_details?: string | null;
  duration_ms?: number | null;
  created_at: string;
}

export interface ToolCallRecord {
  id: string;
  execution_id: string;
  tool_name: string;
  call_identifier: string;
  arguments: Record<string, unknown>;
  result_payload: Record<string, unknown>;
  status: string;
  error_message?: string | null;
  duration_ms: number;
  step_number: number;
  created_at: string;
}

export interface TrajectoryDetail {
  execution: TaskExecution;
  events: ExecutionEvent[];
  tool_calls: ToolCallRecord[];
}

export interface OverviewData {
  counts: {
    models: number;
    configured_models: number;
    tasks: number;
    documents: number;
    runs: number;
    active_runs: number;
    executions: number;
    completed_executions: number;
  };
  metrics: {
    average_score: number | null;
    total_tokens: number;
    total_cost_usd: number;
    success_rate: number | null;
  };
  best_performing_model: {
    model_id: string;
    model_name: string;
    average_score: number;
    executions: number;
  } | null;
  recent_runs: BenchmarkRun[];
}

export interface ModelComparisonRow {
  model_id: string;
  model_name: string;
  provider: string;
  executions: number;
  overall_score: number;
  accuracy_score: number;
  calculation_score: number;
  tool_use_score: number;
  citation_accuracy: number;
  completeness_score: number;
  format_compliance_score: number;
  avg_execution_time: number;
  total_tokens: number;
  estimated_cost_usd: number;
  total_tool_calls: number;
  total_retries: number;
  failure_rate: number;
}

export interface ComparisonData {
  total_executions: number;
  best_model: ModelComparisonRow | null;
  models: ModelComparisonRow[];
  task_heatmap: Array<{
    task_id: string;
    task_name: string;
    scores: Record<string, number>;
  }>;
}

export interface FailureAnalysisData {
  total_executions: number;
  successful_executions: number;
  failed_executions: number;
  total_failure_records: number;
  summary_statement: string;
  distribution: Array<{
    category: string;
    count: number;
    percentage: number;
    suggested_fix: string;
    examples: Array<{
      id: string;
      execution_id: string;
      model_id: string;
      task_id: string;
      severity: string;
      description: string;
      evidence: Record<string, unknown>;
      suggested_fix: string;
    }>;
  }>;
}

export interface BenchmarkReport {
  id: string;
  run_id: string;
  report_format: "csv" | "json" | "pdf";
  filename: string;
  file_size_bytes: number;
  summary_metrics: Record<string, unknown>;
  created_at: string;
}

export interface RuntimeSettings {
  app_name: string;
  app_env: string;
  log_level: string;
  database_dialect: string;
  max_upload_size_mb: number;
  default_max_tool_calls: number;
  default_execution_timeout_seconds: number;
  default_request_timeout_seconds: number;
  default_max_retries: number;
  default_concurrency_limit: number;
  available_tools: string[];
  env_keys_present: Record<string, boolean>;
}
