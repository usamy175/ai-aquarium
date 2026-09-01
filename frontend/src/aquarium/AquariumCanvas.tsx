import { useEffect, useRef, useState } from 'react';
import Phaser from 'phaser';

import type { AgentState, WorldSnapshot } from '../types';
import type { ImportantEventCard, InterfaceMode } from './spectator';
import { AquariumScene } from './AquariumScene';

interface AquariumCanvasProps {
  snapshot: WorldSnapshot;
  selectedAgentId: string | null;
  onSelectAgent: (agent: AgentState) => void;
  mode: InterfaceMode;
  importantFocus: ImportantEventCard | null;
  autoFocusImportantEvents: boolean;
}

export function AquariumCanvas({
  snapshot,
  selectedAgentId,
  onSelectAgent,
  mode,
  importantFocus,
  autoFocusImportantEvents,
}: AquariumCanvasProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<AquariumScene | null>(null);
  const selectRef = useRef(onSelectAgent);
  const [following, setFollowing] = useState(false);
  selectRef.current = onSelectAgent;

  useEffect(() => {
    if (!hostRef.current) return;
    const scene = new AquariumScene(
      snapshot,
      (agent) => selectRef.current(agent),
      (enabled) => setFollowing(enabled),
    );
    sceneRef.current = scene;
    const game = new Phaser.Game({
      type: Phaser.AUTO,
      parent: hostRef.current,
      width: hostRef.current.clientWidth,
      height: hostRef.current.clientHeight,
      backgroundColor: '#d8efe7',
      scene,
      render: { antialias: true, pixelArt: false },
      scale: { mode: Phaser.Scale.RESIZE, autoCenter: Phaser.Scale.CENTER_BOTH },
    });
    return () => {
      game.destroy(true);
      sceneRef.current = null;
    };
  }, []);

  useEffect(() => sceneRef.current?.setSnapshot(snapshot), [snapshot]);
  useEffect(() => sceneRef.current?.setPresentationMode(mode === 'spectator'), [mode]);
  useEffect(() => {
    sceneRef.current?.setSelectedAgent(selectedAgentId);
    if (following) sceneRef.current?.setFollowSelected(true);
  }, [following, selectedAgentId]);
  useEffect(() => {
    if (autoFocusImportantEvents && importantFocus) {
      sceneRef.current?.focusImportantEvent(importantFocus.agentIds);
    }
  }, [autoFocusImportantEvents, importantFocus]);

  const toggleFollow = () => {
    const enabled = !following;
    setFollowing(enabled);
    sceneRef.current?.setFollowSelected(enabled);
  };

  const resetCamera = () => {
    setFollowing(false);
    sceneRef.current?.resetCamera();
  };

  return (
    <div className="aquarium-stage">
      <div className="aquarium-canvas" ref={hostRef} aria-label="Mapa interativo da Vila Coral" />
      <div className="camera-controls" aria-label="Controles da câmera">
        <button type="button" onClick={() => sceneRef.current?.zoomBy(0.2)} aria-label="Aproximar mapa">+</button>
        <button type="button" onClick={() => sceneRef.current?.zoomBy(-0.2)} aria-label="Afastar mapa">−</button>
        <button type="button" className="camera-reset" onClick={resetCamera}>Visão geral</button>
        <button
          type="button"
          className={following ? 'camera-follow active' : 'camera-follow'}
          onClick={toggleFollow}
          disabled={!selectedAgentId}
          aria-pressed={following}
        >
          {following ? 'Seguindo' : 'Acompanhar'}
        </button>
      </div>
      <span className="camera-hint">Arraste para mover · use a roda para zoom</span>
    </div>
  );
}
