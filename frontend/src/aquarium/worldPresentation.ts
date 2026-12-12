import type { WorldSnapshot } from '../types';

/** Compress the unused central strip in presentation space only. */
export function townX(x: number): number {
  if (x <= 386) return x;
  if (x >= 610) return x - 120;
  return 386 + (x - 386) * (104 / 224);
}

export function compactTown(snapshot: WorldSnapshot): WorldSnapshot {
  return {
    ...snapshot,
    map_width: townX(snapshot.map_width),
    map_height: Math.max(640, ...snapshot.locations.map(location => location.y + location.height + 45)),
    locations: snapshot.locations.map(location => ({
      ...location,
      x: townX(location.x),
      width: townX(location.x + location.width) - townX(location.x),
    })),
    agents: snapshot.agents.map(agent => ({ ...agent, x: townX(agent.x), target_x: townX(agent.target_x) })),
  };
}

export const BUILDING_FRAMES: Readonly<Record<string, string>> = {
  'home-1': 'building-0-0', 'home-2': 'building-1-0',
  'home-3': 'building-2-0', 'home-4': 'building-3-0',
  'home-5': 'building-0-1', workplace: 'building-1-1',
  market: 'building-2-1', bank: 'building-3-1',
  'cafe-aurora': 'building-0-2', 'office-blue': 'building-1-2',
  'workshop-ruby': 'building-2-2', park: 'building-3-2',
};
