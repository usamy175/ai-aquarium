export type OperationalState = 'OK' | 'DEGRADED' | 'FAILED';

export interface OperationalStatus {
  state: OperationalState;
  simulation: {
    state: OperationalState;
    task_alive: boolean;
    simulation_running: boolean;
    tick_age_seconds: number | null;
    save_age_seconds: number | null;
    last_tick_at: string | null;
    last_save_at: string | null;
    last_save_duration_seconds: number | null;
    last_exception: { type: string; message: string; timestamp: string } | null;
    reasons: string[];
  };
  storage: {
    state: 'OK' | 'WARNING' | 'CRITICAL';
    policy: 'WARN_ONLY';
    raw_bytes: number;
    raw_max_bytes: number;
    shorts_bytes: number;
    shorts_max_bytes: number;
    quarantine_bytes: number;
    raw_count: number;
    shorts_count: number;
    sqlite_bytes: number | null;
    sqlite_growth_bytes: number | null;
    free_disk_bytes: number;
    warnings: string[];
    measured_at_unix_seconds: number;
  };
}

export async function fetchOperationalStatus(
  base: string, signal: AbortSignal, request: typeof fetch = fetch,
): Promise<OperationalStatus> {
  const response = await request(`${base.replace(/\/$/, '')}/api/readiness`, { signal });
  // A 503 is a meaningful diagnosis, not a reason to retain a previous green status.
  if (response.status !== 200 && response.status !== 503) throw new Error('Diagnóstico indisponível');
  const value = await response.json() as OperationalStatus;
  if (!['OK', 'DEGRADED', 'FAILED'].includes(value.state) || !value.simulation || !value.storage) {
    throw new Error('Resposta de diagnóstico inválida');
  }
  return value;
}

export function ageText(value: number | null): string {
  return value === null ? 'ainda não registrado' : `${value.toFixed(1)} s`;
}

export function sizeText(value: number | null): string {
  if (value === null) return 'indisponível';
  return value >= 1024 ** 3 ? `${(value / 1024 ** 3).toFixed(2)} GiB`
    : `${(value / 1024 ** 2).toFixed(2)} MiB`;
}
