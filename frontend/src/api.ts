import type {
  AuditResponse,
  ContractType,
  FollowUpResponse,
  HealthResponse,
  PipelineMode,
  ProviderChoice,
  SampleContract,
  UserRole,
} from "./types";

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const err = (await res.json()) as { detail?: string };
      if (err.detail) detail = err.detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch("/api/health");
  return handleResponse<HealthResponse>(res);
}

export async function fetchSampleContracts(): Promise<SampleContract[]> {
  const res = await fetch("/api/sample-contracts");
  return handleResponse<SampleContract[]>(res);
}

export async function auditContractText(params: {
  text: string;
  user_role: UserRole;
  contract_type: ContractType;
  mode: PipelineMode;
  provider: ProviderChoice;
}): Promise<AuditResponse> {
  const res = await fetch("/api/audit/text", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  return handleResponse<AuditResponse>(res);
}

export async function auditContractFile(params: {
  file: File;
  user_role: UserRole;
  contract_type: ContractType;
  mode: PipelineMode;
  provider: ProviderChoice;
}): Promise<AuditResponse> {
  const form = new FormData();
  form.append("file", params.file);
  form.append("user_role", params.user_role);
  form.append("contract_type", params.contract_type);
  form.append("mode", params.mode);
  form.append("provider", params.provider);

  const res = await fetch("/api/audit/file", {
    method: "POST",
    body: form,
  });
  return handleResponse<AuditResponse>(res);
}

export async function sendFollowUp(
  sessionId: string,
  question: string
): Promise<FollowUpResponse> {
  const res = await fetch(`/api/sessions/${sessionId}/followup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  return handleResponse<FollowUpResponse>(res);
}

export function getExportUrl(sessionId: string, fmt: "markdown" | "json"): string {
  return `/api/sessions/${sessionId}/export?fmt=${fmt}`;
}
