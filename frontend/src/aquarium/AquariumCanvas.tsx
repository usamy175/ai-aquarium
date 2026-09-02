import { useEffect, useRef, useState } from 'react';
import Phaser from 'phaser';

import type { AgentState, WorldSnapshot } from '../types';
import type { DirectedMoment, ManualOverrideReason } from './director';
import type { InterfaceMode } from './spectator';
import type { VisualCommunicationDiagnostics } from './visualCommunication';
import { AquariumScene } from './AquariumScene';

interface AquariumCanvasProps {
  snapshot: WorldSnapshot;
  selectedAgentId: string | null;
  onSelectAgent: (agent: AgentState) => void;
  mode: InterfaceMode;
  directedMoment: DirectedMoment | null;
  directorEnabled: boolean;
  overviewReturnCount: number;
  onManualCameraInput: (reason: ManualOverrideReason) => void;
  onCanvasReady: (canvas: HTMLCanvasElement | null) => void;
  onCommunicationChange: (diagnostics: VisualCommunicationDiagnostics) => void;
}

export function AquariumCanvas({
  snapshot,
  selectedAgentId,
  onSelectAgent,
  mode,
  directedMoment,
  directorEnabled,
  overviewReturnCount,
  onManualCameraInput,
  onCanvasReady,
  onCommunicationChange,
}: AquariumCanvasProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<AquariumScene | null>(null);
  const selectRef = useRef(onSelectAgent);
  const manualInputRef = useRef(onManualCameraInput);
  const communicationRef = useRef(onCommunicationChange);
  const handledOverviewReturn = useRef(overviewReturnCount);
  const [following, setFollowing] = useState(false);
  selectRef.current = onSelectAgent;
  manualInputRef.current = onManualCameraInput;
  communicationRef.current = onCommunicationChange;

  useEffect(() => {
    if (!hostRef.current) return;
    const scene = new AquariumScene(
      snapshot,
      (agent) => selectRef.current(agent),
      (enabled) => setFollowing(enabled),
      (reason) => manualInputRef.current(reason),
      (diagnostics) => communicationRef.current(diagnostics),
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
    onCanvasReady(game.canvas);
    return () => {
      onCanvasReady(null);
      game.destroy(true);
      sceneRef.current = null;
    };
  }, [onCanvasReady]);

  useEffect(() => sceneRef.current?.setSnapshot(snapshot), [snapshot]);
  useEffect(() => sceneRef.current?.setPresentationMode(mode === 'spectator'), [mode]);
  useEffect(() => sceneRef.current?.setDirectedMoment(directedMoment), [directedMoment]);
  useEffect(() => {
    sceneRef.current?.setSelectedAgent(selectedAgentId);
    if (following) sceneRef.current?.setFollowSelected(true);
  }, [following, selectedAgentId]);
  useEffect(() => {
    if (!directorEnabled || !directedMoment) return;
    if (
      directedMoment.suggestedFocus !== 'NONE'
      && (directedMoment.presentationLevel === 'FOCUS' || directedMoment.presentationLevel === 'HIGHLIGHT')
    ) {
      sceneRef.current?.focusImportantEvent(directedMoment.participantIds, directedMoment.locationId);
    }
  }, [directedMoment, directorEnabled]);

  useEffect(() => {
    if (overviewReturnCount === handledOverviewReturn.current) return;
    handledOverviewReturn.current = overviewReturnCount;
    sceneRef.current?.returnToOverview();
  }, [overviewReturnCount]);

  const toggleFollow = () => {
    const enabled = !following;
    onManualCameraInput('FOLLOW');
    setFollowing(enabled);
    sceneRef.current?.setFollowSelected(enabled);
  };

  const resetCamera = () => {
    onManualCameraInput('OVERVIEW');
    setFollowing(false);
    sceneRef.current?.resetCamera();
  };

  return (
    <div className="aquarium-stage">
      <div className="aquarium-canvas" ref={hostRef} aria-label="Mapa interativo da Vila Coral" />
      <div className="camera-controls" aria-label="Controles da câmera">
        <button type="button" onClick={() => { onManualCameraInput('ZOOM'); sceneRef.current?.zoomBy(0.2); }} aria-label="Aproximar mapa">+</button>
        <button type="button" onClick={() => { onManualCameraInput('ZOOM'); sceneRef.current?.zoomBy(-0.2); }} aria-label="Afastar mapa">−</button>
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
