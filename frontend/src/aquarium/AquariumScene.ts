import Phaser from 'phaser';

import type { AgentState, Location, WorldSnapshot } from '../types';

interface AgentView {
  container: Phaser.GameObjects.Container;
  activity: Phaser.GameObjects.Text;
  targetX: number;
  targetY: number;
}

export class AquariumScene extends Phaser.Scene {
  private snapshot: WorldSnapshot;
  private readonly agentViews = new Map<string, AgentView>();
  private readonly onSelect: (agent: AgentState) => void;

  constructor(snapshot: WorldSnapshot, onSelect: (agent: AgentState) => void) {
    super({ key: 'aquarium' });
    this.snapshot = snapshot;
    this.onSelect = onSelect;
  }

  create(): void {
    this.cameras.main.setBackgroundColor('#d8efe7');
    this.drawMap();
    this.reconcileAgents();
  }

  update(_time: number, delta: number): void {
    const smoothing = 1 - Math.exp(-delta / 160);
    for (const view of this.agentViews.values()) {
      view.container.x = Phaser.Math.Linear(view.container.x, view.targetX, smoothing);
      view.container.y = Phaser.Math.Linear(view.container.y, view.targetY, smoothing);
    }
  }

  setSnapshot(snapshot: WorldSnapshot): void {
    this.snapshot = snapshot;
    if (this.sys.isActive()) this.reconcileAgents();
  }

  private drawMap(): void {
    const graphics = this.add.graphics();
    graphics.fillStyle(0xd8efe7, 1).fillRect(0, 0, this.snapshot.map_width, this.snapshot.map_height);
    graphics.lineStyle(44, 0xb9d4ce, 1);
    graphics.lineBetween(360, 0, 360, 640);
    graphics.lineBetween(0, 360, 960, 360);
    graphics.lineStyle(3, 0xe9f5f1, 0.75);
    graphics.lineBetween(360, 0, 360, 640);
    graphics.lineBetween(0, 360, 960, 360);

    for (const location of this.snapshot.locations) this.drawLocation(location);

    for (let x = 415; x < 875; x += 72) {
      graphics.fillStyle(0x5d9f78, 1).fillCircle(x, 550, 8);
      graphics.fillStyle(0x89bd77, 1).fillCircle(x - 5, 542, 9);
      graphics.fillCircle(x + 5, 542, 9);
    }
  }

  private drawLocation(location: Location): void {
    const color = Phaser.Display.Color.HexStringToColor(location.color).color;
    this.add
      .rectangle(location.x, location.y, location.width, location.height, color, 0.92)
      .setOrigin(0)
      .setStrokeStyle(3, 0x173e48, 0.18);
    this.add
      .text(location.x + 12, location.y + 12, location.name, {
        color: '#12323a',
        fontFamily: 'Inter, Arial, sans-serif',
        fontSize: '15px',
        fontStyle: 'bold',
      })
      .setDepth(2);
  }

  private reconcileAgents(): void {
    for (const agent of this.snapshot.agents) {
      const existing = this.agentViews.get(agent.id);
      if (existing) {
        existing.targetX = agent.x;
        existing.targetY = agent.y;
        existing.activity.setText(agent.activity);
        continue;
      }

      const bodyColor = Phaser.Display.Color.HexStringToColor(agent.color).color;
      const shadow = this.add.circle(2, 4, 11, 0x0b2630, 0.16);
      const body = this.add.circle(0, 0, 11, bodyColor).setStrokeStyle(3, 0xffffff, 0.95);
      const name = this.add
        .text(0, -31, agent.name, {
          color: '#082a34',
          fontFamily: 'Inter, Arial, sans-serif',
          fontSize: '13px',
          fontStyle: 'bold',
          backgroundColor: '#f5fffbdd',
          padding: { x: 5, y: 2 },
        })
        .setOrigin(0.5);
      const activity = this.add
        .text(0, 20, agent.activity, {
          color: '#31545b',
          fontFamily: 'Inter, Arial, sans-serif',
          fontSize: '9px',
          backgroundColor: '#f5fffbcc',
          padding: { x: 4, y: 2 },
        })
        .setOrigin(0.5);
      const container = this.add.container(agent.x, agent.y, [shadow, body, name, activity]);
      container.setSize(42, 58).setInteractive({ useHandCursor: true });
      container.on('pointerdown', () => {
        const latest = this.snapshot.agents.find((item) => item.id === agent.id);
        if (latest) this.onSelect(latest);
      });
      container.setDepth(10);
      this.agentViews.set(agent.id, {
        container,
        activity,
        targetX: agent.x,
        targetY: agent.y,
      });
    }
  }
}
