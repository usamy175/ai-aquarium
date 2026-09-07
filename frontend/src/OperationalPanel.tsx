import { useEffect, useState } from 'react';

import { ageText, fetchOperationalStatus, sizeText, type OperationalStatus } from './operationalStatus';

export function OperationalPanel() {
  const [status, setStatus] = useState<OperationalStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let controller: AbortController | undefined;
    const poll = async () => {
      controller = new AbortController();
      const timeout = setTimeout(() => controller?.abort(), 4000);
      try {
        const base = (import.meta.env.VITE_API_BASE_URL as string | undefined)
          ?? 'http://127.0.0.1:8000';
        const next = await fetchOperationalStatus(base, controller.signal);
        if (active) { setStatus(next); setError(null); }
      } catch {
        if (active) { setStatus(null); setError('Sem resposta operacional recente. Verifique o backend.'); }
      } finally {
        clearTimeout(timeout);
        if (active) timer = setTimeout(() => { void poll(); }, 2000);
      }
    };
    void poll();
    return () => { active = false; clearTimeout(timer); controller?.abort(); };
  }, []);
  return (
    <section className="director-debug-card" aria-label="Diagnóstico operacional">
      <div className="section-heading"><span>Operação local</span><small>piloto supervisionado</small></div>
      {error && <p role="status">DEGRADED — {error}</p>}
      {!status && !error && <p>Consultando saúde da simulação…</p>}
      {status && <>
        <p>Readiness: <strong>{status.state}</strong></p>
        <p>Simulação: <strong>{status.simulation.state}</strong> · Task {status.simulation.task_alive ? 'viva' : 'encerrada'}</p>
        <p>Último tick: {ageText(status.simulation.tick_age_seconds)} · Save: {ageText(status.simulation.save_age_seconds)}</p>
        <p>Duração do save: {ageText(status.simulation.last_save_duration_seconds)}</p>
        {status.simulation.reasons.length > 0 && <p>{status.simulation.reasons.join(' · ')}</p>}
        {status.simulation.last_exception && <p role="status">
          Último erro: {status.simulation.last_exception.type}: {status.simulation.last_exception.message}
          {' · '}{status.simulation.last_exception.timestamp}
        </p>}
        <p>Armazenamento: <strong>{status.storage.state}</strong> · somente alertas</p>
        <p>Raw: {sizeText(status.storage.raw_bytes)} / {sizeText(status.storage.raw_max_bytes)} ({status.storage.raw_count})</p>
        <p>Shorts: {sizeText(status.storage.shorts_bytes)} / {sizeText(status.storage.shorts_max_bytes)} ({status.storage.shorts_count})</p>
        <p>SQLite: {sizeText(status.storage.sqlite_bytes)} · Quarentena: {sizeText(status.storage.quarantine_bytes)}</p>
        <p>Disco livre: {sizeText(status.storage.free_disk_bytes)} · amostra {new Date(status.storage.measured_at_unix_seconds * 1000).toLocaleTimeString('pt-BR')}</p>
        {status.storage.warnings.map(warning => <p key={warning}>{warning}</p>)}
      </>}
    </section>
  );
}
