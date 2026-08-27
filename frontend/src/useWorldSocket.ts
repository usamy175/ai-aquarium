import { useEffect, useState } from 'react';

import type { ConnectionStatus, WorldEnvelope, WorldSnapshot } from './types';

const configuredApiBase = import.meta.env.VITE_API_BASE_URL as string | undefined;

function websocketUrl(): string {
  if (configuredApiBase) {
    const url = new URL(configuredApiBase);
    url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
    url.pathname = '/ws';
    return url.toString();
  }
  return 'ws://127.0.0.1:8000/ws';
}

export function useWorldSocket(): { snapshot: WorldSnapshot | null; status: ConnectionStatus } {
  const [snapshot, setSnapshot] = useState<WorldSnapshot | null>(null);
  const [status, setStatus] = useState<ConnectionStatus>('connecting');

  useEffect(() => {
    let active = true;
    let socket: WebSocket | null = null;
    let retryTimer: number | null = null;

    const connect = () => {
      if (!active) return;
      setStatus('connecting');
      socket = new WebSocket(websocketUrl());
      socket.addEventListener('open', () => setStatus('connected'));
      socket.addEventListener('message', (message) => {
        const envelope = JSON.parse(String(message.data)) as WorldEnvelope;
        if (envelope.type === 'world_update') setSnapshot(envelope.data);
      });
      socket.addEventListener('close', () => {
        if (!active) return;
        setStatus('disconnected');
        retryTimer = window.setTimeout(connect, 1800);
      });
      socket.addEventListener('error', () => socket?.close());
    };

    connect();
    return () => {
      active = false;
      if (retryTimer !== null) window.clearTimeout(retryTimer);
      socket?.close();
    };
  }, []);

  return { snapshot, status };
}
