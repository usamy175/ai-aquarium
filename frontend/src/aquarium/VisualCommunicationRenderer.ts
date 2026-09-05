import Phaser from 'phaser';

import {
  visibleCommunicationContent,
  type VisualCommunicationMessage,
  type VisualCommunicationTone,
} from './visualCommunication';

interface CommunicationView {
  container: Phaser.GameObjects.Container;
  background: Phaser.GameObjects.Graphics;
  label: Phaser.GameObjects.Text;
  messageId: string | null;
  anchorAgentIds: string[];
}

interface PositionedView {
  view: CommunicationView;
  width: number;
  height: number;
  x: number;
  y: number;
}

const TONE_COLORS: Record<VisualCommunicationTone, { background: number; border: number; text: string }> = {
  routine: { background: 0xfff8e8, border: 0x55787c, text: '#17343b' },
  positive: { background: 0xf2fff7, border: 0x2d9479, text: '#164d42' },
  neutral: { background: 0xf7f3e8, border: 0x71898b, text: '#314e52' },
  negative: { background: 0xfff1ed, border: 0xc65353, text: '#6f2929' },
  romantic: { background: 0xfff0f6, border: 0xc45c86, text: '#702f4d' },
  goal: { background: 0xf7f1ff, border: 0x8c76bd, text: '#514079' },
  warning: { background: 0xfff6df, border: 0xd18a35, text: '#68451e' },
};

const MAXIMUM_POOL_SIZE = 7;
const TEXT_WRAP_WIDTH = 164;
const SCREEN_EDGE_MARGIN = 12;
const SCREEN_ANCHOR_OFFSET = 63;
const OVERLAP_GAP = 9;

export class VisualCommunicationRenderer {
  private readonly scene: Phaser.Scene;
  private readonly agentPosition: (agentId: string) => { x: number; y: number } | null;
  private readonly active = new Map<string, CommunicationView>();
  private readonly pool: CommunicationView[] = [];

  constructor(
    scene: Phaser.Scene,
    agentPosition: (agentId: string) => { x: number; y: number } | null,
  ) {
    this.scene = scene;
    this.agentPosition = agentPosition;
  }

  sync(
    communications: readonly VisualCommunicationMessage[],
    nowMs: number,
    camera: Phaser.Cameras.Scene2D.Camera,
  ): void {
    const retained = new Set(communications.map((item) => item.id));
    for (const [id, view] of this.active) {
      if (!retained.has(id)) this.release(id, view);
    }

    const positioned: PositionedView[] = [];
    for (const communication of communications) {
      const content = visibleCommunicationContent(communication, nowMs);
      const anchor = this.resolveAnchor(content.anchorAgentIds);
      if (!anchor) continue;
      const view = this.active.get(communication.id) ?? this.acquire(communication.id);
      const copy = content.text ? `${content.symbol}  ${content.text}` : content.symbol;
      this.configureView(view, copy, communication.tone, content.text !== null);
      const width = Math.max(34, view.label.width + (content.text ? 22 : 16));
      const height = Math.max(30, view.label.height + 14);
      const scale = 1 / camera.zoom;
      view.container.setScale(scale);
      let x = anchor.x;
      let y = anchor.y - SCREEN_ANCHOR_OFFSET / camera.zoom;
      ({ x, y } = this.clampToCamera(x, y, width, height, camera));
      const overlaps = positioned.find((item) => this.overlaps(item, x, y, width, height, camera.zoom));
      if (overlaps) {
        const direction = positioned.length % 2 === 0 ? -1 : 1;
        x += direction * (Math.max(width, overlaps.width) / 2 + 34) / camera.zoom;
        y -= (height + OVERLAP_GAP) / camera.zoom;
        ({ x, y } = this.clampToCamera(x, y, width, height, camera));
      }
      view.container.setPosition(x, y).setVisible(true);
      view.anchorAgentIds = [...content.anchorAgentIds];
      const elapsed = nowMs - communication.startedAtMs;
      const remaining = communication.expiresAtMs - nowMs;
      view.container.alpha = Math.min(1, elapsed / 180, remaining / 280);
      positioned.push({ view, width, height, x, y });
    }
  }

  destroy(): void {
    for (const view of this.active.values()) view.container.destroy(true);
    for (const view of this.pool) view.container.destroy(true);
    this.active.clear();
    this.pool.length = 0;
  }

  objectCount(): number {
    return this.active.size + this.pool.length;
  }

  worldBoundsForAgents(agentIds: readonly string[]): Phaser.Geom.Rectangle[] {
    const wanted = new Set(agentIds);
    return [...this.active.values()]
      .filter((view) => (
        view.container.visible && view.anchorAgentIds.some((agentId) => wanted.has(agentId))
      ))
      .map((view) => view.container.getBounds());
  }

  private acquire(messageId: string): CommunicationView {
    const view = this.pool.pop() ?? this.createView();
    view.messageId = messageId;
    this.active.set(messageId, view);
    return view;
  }

  private release(id: string, view: CommunicationView): void {
    this.active.delete(id);
    view.messageId = null;
    view.anchorAgentIds = [];
    view.container.setVisible(false);
    if (this.pool.length < MAXIMUM_POOL_SIZE) this.pool.push(view);
    else view.container.destroy(true);
  }

  private createView(): CommunicationView {
    const background = this.scene.add.graphics();
    const label = this.scene.add.text(0, 0, '', {
      color: '#17343b',
      fontFamily: 'Manrope, "Segoe UI Emoji", Arial, sans-serif',
      fontSize: '15px',
      fontStyle: 'bold',
      align: 'center',
      wordWrap: { width: TEXT_WRAP_WIDTH, useAdvancedWrap: true },
      lineSpacing: 2,
    }).setOrigin(0.5);
    const container = this.scene.add.container(0, 0, [background, label]).setDepth(35).setVisible(false);
    return { container, background, label, messageId: null, anchorAgentIds: [] };
  }

  private configureView(
    view: CommunicationView,
    copy: string,
    tone: VisualCommunicationTone,
    textual: boolean,
  ): void {
    const colors = TONE_COLORS[tone];
    view.label
      .setText(copy)
      .setColor(colors.text)
      .setFontSize(textual ? 15 : 18)
      .setWordWrapWidth(textual ? TEXT_WRAP_WIDTH : 54, true);
    const width = Math.max(34, view.label.width + (textual ? 22 : 16));
    const height = Math.max(30, view.label.height + 14);
    view.background.clear();
    view.background.fillStyle(0x172e32, 0.14).fillRoundedRect(-width / 2 + 2, -height / 2 + 3, width, height, 9);
    view.background.fillStyle(colors.background, 0.95).fillRoundedRect(-width / 2, -height / 2, width, height, 9);
    view.background.lineStyle(1.5, colors.border, 0.9).strokeRoundedRect(-width / 2, -height / 2, width, height, 9);
    view.background.fillStyle(colors.background, 0.95).fillTriangle(-5, height / 2 - 1, 5, height / 2 - 1, 0, height / 2 + 7);
    view.background.lineStyle(1.5, colors.border, 0.75).lineBetween(-5, height / 2, 0, height / 2 + 7).lineBetween(0, height / 2 + 7, 5, height / 2);
  }

  private resolveAnchor(agentIds: readonly string[]): { x: number; y: number } | null {
    const positions = agentIds
      .map((agentId) => this.agentPosition(agentId))
      .filter((position): position is { x: number; y: number } => position !== null);
    if (positions.length === 0) return null;
    return {
      x: positions.reduce((total, position) => total + position.x, 0) / positions.length,
      y: Math.min(...positions.map((position) => position.y)),
    };
  }

  private clampToCamera(
    x: number,
    y: number,
    width: number,
    height: number,
    camera: Phaser.Cameras.Scene2D.Camera,
  ): { x: number; y: number } {
    const horizontal = (width / 2 + SCREEN_EDGE_MARGIN) / camera.zoom;
    const vertical = (height / 2 + SCREEN_EDGE_MARGIN) / camera.zoom;
    return {
      x: Phaser.Math.Clamp(x, camera.worldView.left + horizontal, camera.worldView.right - horizontal),
      y: Phaser.Math.Clamp(y, camera.worldView.top + vertical, camera.worldView.bottom - vertical),
    };
  }

  private overlaps(
    positioned: PositionedView,
    x: number,
    y: number,
    width: number,
    height: number,
    zoom: number,
  ): boolean {
    return Math.abs(positioned.x - x) * zoom < (positioned.width + width) / 2 + OVERLAP_GAP
      && Math.abs(positioned.y - y) * zoom < (positioned.height + height) / 2 + OVERLAP_GAP;
  }
}
