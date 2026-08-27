import { useEffect, useRef } from 'react';
import Phaser from 'phaser';

import type { AgentState, WorldSnapshot } from '../types';
import { AquariumScene } from './AquariumScene';

interface AquariumCanvasProps {
  snapshot: WorldSnapshot;
  onSelectAgent: (agent: AgentState) => void;
}

export function AquariumCanvas({ snapshot, onSelectAgent }: AquariumCanvasProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<AquariumScene | null>(null);
  const selectRef = useRef(onSelectAgent);
  selectRef.current = onSelectAgent;

  useEffect(() => {
    if (!hostRef.current) return;
    const scene = new AquariumScene(snapshot, (agent) => selectRef.current(agent));
    sceneRef.current = scene;
    const game = new Phaser.Game({
      type: Phaser.AUTO,
      parent: hostRef.current,
      width: snapshot.map_width,
      height: snapshot.map_height,
      backgroundColor: '#d8efe7',
      scene,
      render: { antialias: true, pixelArt: false },
      scale: { mode: Phaser.Scale.FIT, autoCenter: Phaser.Scale.CENTER_BOTH },
    });
    return () => {
      game.destroy(true);
      sceneRef.current = null;
    };
  }, []);

  useEffect(() => sceneRef.current?.setSnapshot(snapshot), [snapshot]);

  return <div className="aquarium-canvas" ref={hostRef} aria-label="Mapa da cidade" />;
}
