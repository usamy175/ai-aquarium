import Phaser from 'phaser';

import type { AgentState, Location, SocialInteraction, WorldEvent, WorldSnapshot } from '../types';
import {
  appearanceForAgent,
  locationVisualStyle,
  visualStateForAgent,
  visualStateLabel,
  type AgentAppearance,
  type AgentVisualState,
} from './visuals';
import {
  cameraFocusForPoints,
  moodPresentation,
} from './spectator';
import type { DirectedMoment, ManualOverrideReason } from './director';
import {
  VisualCommunicationLayer,
  type VisualCommunicationDiagnostics,
  type VisualCommunicationDirectorContext,
} from './visualCommunication';
import { VisualCommunicationRenderer } from './VisualCommunicationRenderer';
import {
  FOCUS_FRAMING_PARAMETERS,
  createFocusGeometrySample,
  mergeFocusGeometrySamples,
  type AuthoritativeFocusRegion,
  type FocusRectangle,
} from './focusFraming';

interface AgentView {
  container: Phaser.GameObjects.Container;
  body: Phaser.GameObjects.Container;
  leftLeg: Phaser.GameObjects.Rectangle;
  rightLeg: Phaser.GameObjects.Rectangle;
  activity: Phaser.GameObjects.Text;
  name: Phaser.GameObjects.Text;
  face: Phaser.GameObjects.Text;
  selection: Phaser.GameObjects.Ellipse;
  targetX: number;
  targetY: number;
  state: AgentVisualState;
  phaseOffset: number;
}

function colorValue(hex: string): number {
  return Phaser.Display.Color.HexStringToColor(hex).color;
}

export class AquariumScene extends Phaser.Scene {
  private snapshot: WorldSnapshot;
  private readonly agentViews = new Map<string, AgentView>();
  private readonly onSelect: (agent: AgentState) => void;
  private readonly onFollowChange: (enabled: boolean) => void;
  private readonly onManualCameraInput: (reason: ManualOverrideReason) => void;
  private readonly onCommunicationChange: (diagnostics: VisualCommunicationDiagnostics) => void;
  private readonly onFocusRegion: (region: AuthoritativeFocusRegion) => void;
  private readonly communicationLayer = new VisualCommunicationLayer();
  private communicationRenderer?: VisualCommunicationRenderer;
  private communicationDirector: VisualCommunicationDirectorContext | null = null;
  private communicationDiagnosticSignature = '';
  private socialLayer?: Phaser.GameObjects.Graphics;
  private selectedAgentId: string | null = null;
  private minimumZoom = 1;
  private dragPointer: { x: number; y: number } | null = null;
  private readonly seenEventIds = new Set<string>();
  private spectatorMode = true;
  private directedMoment: DirectedMoment | null = null;
  private focusTrackingStartedAtMs = 0;
  private focusLastSampleAtMs = Number.NEGATIVE_INFINITY;
  private focusSamples: AuthoritativeFocusRegion[] = [];
  private focusRegionEmitted = false;

  constructor(
    snapshot: WorldSnapshot,
    onSelect: (agent: AgentState) => void,
    onFollowChange: (enabled: boolean) => void,
    onManualCameraInput: (reason: ManualOverrideReason) => void,
    onCommunicationChange: (diagnostics: VisualCommunicationDiagnostics) => void,
    onFocusRegion: (region: AuthoritativeFocusRegion) => void,
  ) {
    super({ key: 'aquarium' });
    this.snapshot = snapshot;
    this.onSelect = onSelect;
    this.onFollowChange = onFollowChange;
    this.onManualCameraInput = onManualCameraInput;
    this.onCommunicationChange = onCommunicationChange;
    this.onFocusRegion = onFocusRegion;
  }

  create(): void {
    this.cameras.main
      .setBackgroundColor('#b9d9c1')
      .setBounds(0, 0, this.snapshot.map_width, this.snapshot.map_height);
    this.configureCamera();
    this.scale.on('resize', () => this.configureCamera());
    this.drawMap();
    this.socialLayer = this.add.graphics().setDepth(8);
    for (const event of this.snapshot.events) this.seenEventIds.add(event.id);
    this.reconcileAgents();
    this.communicationLayer.initialize(this.snapshot, this.time.now);
    this.communicationRenderer = new VisualCommunicationRenderer(
      this,
      (agentId) => {
        const view = this.agentViews.get(agentId);
        return view ? { x: view.container.x, y: view.container.y } : null;
      },
    );
    this.events.once(Phaser.Scenes.Events.SHUTDOWN, () => {
      this.communicationRenderer?.destroy();
      this.communicationRenderer = undefined;
      this.communicationLayer.destroy();
    });
    this.bindCameraControls();
  }

  update(time: number, delta: number): void {
    const smoothing = 1 - Math.exp(-delta / 150);
    for (const view of this.agentViews.values()) {
      view.container.x = Phaser.Math.Linear(view.container.x, view.targetX, smoothing);
      view.container.y = Phaser.Math.Linear(view.container.y, view.targetY, smoothing);
      this.animateAgent(view, time);
    }
    this.refreshAgentLabels();
    this.drawSocialConnections();
    const communicationNow = this.time.now;
    const communications = this.communicationLayer.advance(communicationNow);
    this.communicationRenderer?.sync(communications, communicationNow, this.cameras.main);
    this.sampleFocusGeometry(communicationNow);
    this.emitCommunicationDiagnostics(communicationNow);
  }

  setSnapshot(snapshot: WorldSnapshot): void {
    this.snapshot = snapshot;
    if (!this.sys.isActive()) return;
    this.reconcileAgents();
    this.communicationLayer.ingestSnapshot(
      snapshot,
      this.time.now,
      this.communicationDirector,
    );
    this.processVisualEvents(snapshot.events);
  }

  setDirectedMoment(moment: DirectedMoment | null): void {
    const framingChanged = focusMomentSignature(this.directedMoment) !== focusMomentSignature(moment);
    if (framingChanged) this.finishFocusGeometry();
    this.directedMoment = moment;
    this.communicationDirector = moment
      ? { eventId: moment.eventId, presentationLevel: moment.presentationLevel }
      : null;
    if (
      framingChanged
      && moment
      && (moment.presentationLevel === 'FOCUS' || moment.presentationLevel === 'HIGHLIGHT')
      && moment.suggestedFocus === 'AGENTS'
      && moment.participantIds.length > 0
    ) {
      this.focusTrackingStartedAtMs = this.time.now;
      this.focusLastSampleAtMs = Number.NEGATIVE_INFINITY;
      this.focusSamples = [];
      this.focusRegionEmitted = false;
    }
    if (!this.sys.isActive()) return;
    this.communicationLayer.ingestSnapshot(
      this.snapshot,
      this.time.now,
      this.communicationDirector,
    );
  }

  setSelectedAgent(agentId: string | null): void {
    this.selectedAgentId = agentId;
    for (const [id, view] of this.agentViews) {
      const selected = id === agentId;
      view.selection.setVisible(selected);
      view.activity.setVisible(selected);
      view.name.setVisible(selected || (this.spectatorMode && this.cameras.main.zoom >= 1.12));
      view.container.setDepth(selected ? 20 : 10 + view.container.y / 1_000);
    }
  }

  setPresentationMode(spectatorMode: boolean): void {
    this.spectatorMode = spectatorMode;
    if (!this.sys.isActive()) return;
    this.refreshAgentLabels();
  }

  focusAgent(agentId: string): void {
    this.setSelectedAgent(agentId);
    this.focusAgents([agentId]);
  }

  focusAgents(agentIds: readonly string[]): void {
    const points = agentIds
      .map((agentId) => this.agentViews.get(agentId)?.container)
      .filter((view): view is Phaser.GameObjects.Container => Boolean(view))
      .map((view) => ({ x: view.x, y: view.y }));
    const focus = cameraFocusForPoints(points, this.minimumZoom);
    if (!focus) return;
    this.cameras.main.stopFollow();
    this.onFollowChange(false);
    this.cameras.main.zoomTo(focus.zoom, 360, 'Sine.easeInOut');
    this.cameras.main.pan(focus.x, focus.y, 420, 'Sine.easeInOut');
  }

  focusLocation(locationId: string): void {
    const location = this.snapshot.locations.find((item) => item.id === locationId);
    if (!location) return;
    this.cameras.main.stopFollow();
    this.onFollowChange(false);
    this.cameras.main.zoomTo(Math.max(this.minimumZoom, 1.3), 360, 'Sine.easeInOut');
    this.cameras.main.pan(
      location.x + location.width / 2,
      location.y + location.height / 2,
      420,
      'Sine.easeInOut',
    );
  }

  focusImportantEvent(agentIds: readonly string[], locationId: string | null): void {
    if (agentIds.length > 0) this.focusAgents(agentIds);
    else if (locationId) this.focusLocation(locationId);
  }

  followAgent(agentId: string | null): void {
    if (!agentId) {
      this.cameras.main.stopFollow();
      this.onFollowChange(false);
      return;
    }
    const view = this.agentViews.get(agentId);
    if (!view) return;
    this.setSelectedAgent(agentId);
    this.cameras.main.startFollow(view.container, true, 0.08, 0.08);
    this.onFollowChange(true);
  }

  setFollowSelected(enabled: boolean): void {
    this.followAgent(enabled ? this.selectedAgentId : null);
  }

  zoomBy(amount: number): void {
    const zoom = Phaser.Math.Clamp(this.cameras.main.zoom + amount, this.minimumZoom, 2.2);
    this.cameras.main.zoomTo(zoom, 180, 'Sine.easeOut');
  }

  returnToOverview(): void {
    this.setFollowSelected(false);
    this.cameras.main.zoomTo(this.minimumZoom, 220, 'Sine.easeOut');
    this.cameras.main.pan(
      this.snapshot.map_width / 2,
      this.snapshot.map_height / 2,
      220,
      'Sine.easeOut',
    );
  }

  resetCamera(): void {
    this.returnToOverview();
  }

  private bindCameraControls(): void {
    this.input.on('pointerdown', (pointer: Phaser.Input.Pointer) => {
      this.onManualCameraInput('PAN');
      this.dragPointer = { x: pointer.x, y: pointer.y };
    });
    this.input.on('pointerup', () => {
      this.dragPointer = null;
    });
    this.input.on('pointermove', (pointer: Phaser.Input.Pointer) => {
      if (!pointer.isDown || !this.dragPointer) return;
      this.cameras.main.stopFollow();
      this.onFollowChange(false);
      const deltaX = pointer.x - this.dragPointer.x;
      const deltaY = pointer.y - this.dragPointer.y;
      this.cameras.main.scrollX -= deltaX / this.cameras.main.zoom;
      this.cameras.main.scrollY -= deltaY / this.cameras.main.zoom;
      this.dragPointer = { x: pointer.x, y: pointer.y };
    });
    this.input.on('wheel', (
      _pointer: Phaser.Input.Pointer,
      _objects: Phaser.GameObjects.GameObject[],
      _deltaX: number,
      deltaY: number,
    ) => {
      this.onManualCameraInput('ZOOM');
      this.zoomBy(deltaY > 0 ? -0.15 : 0.15);
    });
  }

  private configureCamera(): void {
    const camera = this.cameras.main;
    const fitWidth = camera.width / this.snapshot.map_width;
    const fitHeight = camera.height / this.snapshot.map_height;
    this.minimumZoom = Math.min(1, Math.max(0.55, Math.min(fitWidth, fitHeight)));
    if (camera.zoom < this.minimumZoom || camera.zoom === 1) camera.setZoom(this.minimumZoom);
    camera.centerOn(this.snapshot.map_width / 2, this.snapshot.map_height / 2);
  }

  private refreshAgentLabels(): void {
    const showSupportingNames = this.spectatorMode && this.cameras.main.zoom >= 1.12;
    for (const [id, view] of this.agentViews) {
      view.name.setVisible(id === this.selectedAgentId || showSupportingNames);
    }
  }

  private drawMap(): void {
    const graphics = this.add.graphics().setDepth(0);
    graphics.fillStyle(0xb9d9c1, 1).fillRect(0, 0, this.snapshot.map_width, this.snapshot.map_height);

    for (let x = 0; x < this.snapshot.map_width; x += 32) {
      for (let y = 0; y < this.snapshot.map_height; y += 32) {
        const shade = ((x / 32) + (y / 32)) % 2 === 0 ? 0xc4dfc8 : 0xbfdcc5;
        graphics.fillStyle(shade, 0.26).fillRect(x, y, 32, 32);
      }
    }

    graphics.fillStyle(0xe7d8b7, 1);
    graphics.fillRoundedRect(338, 0, 48, this.snapshot.map_height, 18);
    graphics.fillRoundedRect(0, 338, this.snapshot.map_width, 46, 18);
    graphics.fillRoundedRect(918, 0, 42, this.snapshot.map_height, 16);
    graphics.fillRoundedRect(360, 352, 310, 34, 14);
    graphics.fillStyle(0xf5ead2, 0.72);
    graphics.fillRoundedRect(349, 0, 6, this.snapshot.map_height, 3);
    graphics.fillRoundedRect(0, 349, this.snapshot.map_width, 6, 3);
    graphics.fillRoundedRect(929, 0, 6, this.snapshot.map_height, 3);

    this.drawPlotBorders(graphics);
    for (const location of this.snapshot.locations) this.drawLocation(location);
    this.drawDecorations(graphics);
  }

  private drawPlotBorders(graphics: Phaser.GameObjects.Graphics): void {
    graphics.lineStyle(2, 0x789b75, 0.34);
    for (const location of this.snapshot.locations.filter((item) => item.kind === 'HOME')) {
      graphics.strokeRoundedRect(
        location.x - 12,
        location.y - 14,
        location.width + 24,
        location.height + 28,
        12,
      );
    }
  }

  private drawDecorations(graphics: Phaser.GameObjects.Graphics): void {
    const trees = [
      [24, 30], [185, 38], [24, 165], [185, 165], [24, 292], [188, 306],
      [410, 32], [455, 95], [520, 55], [906, 45], [906, 185], [906, 420],
      [355, 500], [355, 625], [925, 610], [1205, 45], [1205, 190], [1205, 370],
      [1030, 580], [1140, 620],
    ];
    for (const [x, y] of trees) {
      graphics.fillStyle(0x725642, 1).fillRoundedRect(x - 3, y + 7, 6, 12, 2);
      graphics.fillStyle(0x3e865d, 1).fillCircle(x, y, 11);
      graphics.fillStyle(0x65a76f, 1).fillCircle(x - 6, y - 5, 8);
      graphics.fillStyle(0x7fbd77, 1).fillCircle(x + 6, y - 4, 7);
    }
    for (let x = 420; x < 870; x += 76) {
      graphics.fillStyle(0x5e8e66, 1).fillCircle(x, 604, 4);
      graphics.fillStyle(0xf2cf62, 1).fillCircle(x - 3, 599, 3);
      graphics.fillStyle(0xe77d78, 1).fillCircle(x + 4, 601, 3);
    }
  }

  private drawLocation(location: Location): void {
    const visualStyle = locationVisualStyle(location);
    if (visualStyle === 'park') {
      this.drawPark(location);
      return;
    }

    const base = colorValue(location.color);
    const { x, y, width, height } = location;
    this.add.rectangle(x + 5, y + 8, width, height, 0x405a50, 0.2).setOrigin(0).setDepth(1);
    this.add.rectangle(x, y, width, height, base, 1).setOrigin(0).setStrokeStyle(2, 0x33565a, 0.28).setDepth(2);

    if (visualStyle === 'home') this.drawHomeDetails(location);
    if (visualStyle === 'atelier') this.drawWorkplaceDetails(location);
    if (visualStyle === 'market') this.drawMarketDetails(location);
    if (visualStyle === 'bank') this.drawBankDetails(location);
    if (visualStyle === 'cafe') this.drawCafeDetails(location);
    if (visualStyle === 'office') this.drawOfficeDetails(location);
    if (visualStyle === 'workshop') this.drawWorkshopDetails(location);

    this.add
      .text(x + width / 2, y - 9, location.name, {
        color: '#173b42',
        fontFamily: 'Manrope, Arial, sans-serif',
        fontSize: '12px',
        fontStyle: 'bold',
        backgroundColor: '#f8f1dcee',
        padding: { x: 7, y: 3 },
      })
      .setOrigin(0.5)
      .setDepth(5);
  }

  private drawHomeDetails(location: Location): void {
    const { x, y, width, height } = location;
    const details = this.add.graphics().setDepth(3);
    details.fillStyle(0xb76552, 1).fillTriangle(x - 5, y + 17, x + width / 2, y - 15, x + width + 5, y + 17);
    details.fillStyle(0x7a4d40, 1).fillRect(x + width / 2 - 9, y + height - 30, 18, 30);
    details.fillStyle(0xdceff0, 1).fillRoundedRect(x + 18, y + 37, 22, 20, 3);
    details.fillRoundedRect(x + width - 40, y + 37, 22, 20, 3);
    details.lineStyle(2, 0x51757a, 0.55);
    details.lineBetween(x + 29, y + 37, x + 29, y + 57);
    details.lineBetween(x + width - 29, y + 37, x + width - 29, y + 57);
    const comfort = (location.housing_comfort ?? 50) / 100;
    details.fillStyle(0xf4d66f, 0.65 + comfort * 0.3).fillCircle(x + width - 12, y + 11, 3 + comfort * 2);
    if (comfort >= 0.55) {
      details.fillStyle(0x527b4d, 1).fillRoundedRect(x + 8, y + height - 13, 18, 7, 3);
      details.fillStyle(0xe98b7e, 1).fillCircle(x + 12, y + height - 15, 3).fillCircle(x + 21, y + height - 16, 3);
    }
    if (comfort >= 0.72) {
      details.lineStyle(2, 0xf7ead0, 0.9).strokeRoundedRect(x + 12, y + 30, width - 24, height - 37, 4);
    }
  }

  private drawWorkplaceDetails(location: Location): void {
    const details = this.add.graphics().setDepth(3);
    const { x, y, width } = location;
    details.fillStyle(0x566d91, 1);
    for (let index = 0; index < 5; index += 1) {
      const start = x + index * (width / 5);
      details.fillTriangle(start, y, start + width / 10, y - 18, start + width / 5, y);
    }
    for (let column = 0; column < 5; column += 1) {
      details.fillStyle(0xc8e1e4, 1).fillRoundedRect(x + 22 + column * 51, y + 30, 29, 27, 3);
    }
    details.fillStyle(0x49606e, 1).fillRoundedRect(x + width / 2 - 16, y + 69, 32, 41, 3);
  }

  private drawMarketDetails(location: Location): void {
    const details = this.add.graphics().setDepth(3);
    const { x, y, width } = location;
    details.fillStyle(0xf8e5c7, 1).fillRect(x + 8, y + 7, width - 16, 28);
    for (let index = 0; index < 6; index += 1) {
      details.fillStyle(index % 2 === 0 ? 0xe7655e : 0xffefd8, 1);
      details.fillRect(x + 8 + index * 19, y + 7, 19, 30);
    }
    details.fillStyle(0x5a6e68, 1).fillRoundedRect(x + 52, y + 59, 28, 51, 3);
    details.fillStyle(0xbfe1df, 1).fillRoundedRect(x + 14, y + 52, 26, 24, 3);
    details.fillRoundedRect(x + 90, y + 52, 26, 24, 3);
  }

  private drawBankDetails(location: Location): void {
    const details = this.add.graphics().setDepth(3);
    const { x, y, width } = location;
    details.fillStyle(0x3f7275, 1).fillTriangle(x + 8, y + 22, x + width / 2, y - 6, x + width - 8, y + 22);
    details.fillStyle(0xd7eeeb, 1);
    for (let column = 0; column < 4; column += 1) details.fillRoundedRect(x + 17 + column * 28, y + 29, 9, 55, 3);
    details.fillStyle(0x31565d, 1).fillRoundedRect(x + 51, y + 70, 28, 40, 3);
  }

  private drawCafeDetails(location: Location): void {
    const details = this.add.graphics().setDepth(3);
    const { x, y, width, height } = location;
    details.fillStyle(0xf9ead1, 1).fillRect(x + 10, y + 8, width - 20, 28);
    for (let index = 0; index < 8; index += 1) {
      details.fillStyle(index % 2 === 0 ? 0xa9504f : 0xffefd7, 1);
      details.fillRect(x + 10 + index * ((width - 20) / 8), y + 8, (width - 20) / 8, 29);
    }
    details.fillStyle(0x4c625c, 1).fillRoundedRect(x + width / 2 - 15, y + height - 46, 30, 46, 3);
    details.fillStyle(0xcce3df, 1).fillRoundedRect(x + 24, y + 51, 44, 27, 3);
    details.fillRoundedRect(x + width - 68, y + 51, 44, 27, 3);
    details.lineStyle(3, 0x70483b, 1).strokeCircle(x + width / 2, y + 54, 10);
    details.lineStyle(2, 0x70483b, 1).arc(x + width / 2 + 10, y + 54, 6, -1.2, 1.2);
  }

  private drawOfficeDetails(location: Location): void {
    const details = this.add.graphics().setDepth(3);
    const { x, y, width, height } = location;
    for (let row = 0; row < 2; row += 1) {
      for (let column = 0; column < 5; column += 1) {
        details.fillStyle(0xcbe5ea, 1).fillRoundedRect(x + 19 + column * 38, y + 18 + row * 38, 25, 24, 3);
      }
    }
    details.fillStyle(0x435d72, 1).fillRoundedRect(x + width / 2 - 17, y + height - 44, 34, 44, 3);
    details.fillStyle(0xe3eef0, 1).fillRect(x + 10, y + 98, width - 20, 6);
  }

  private drawWorkshopDetails(location: Location): void {
    const details = this.add.graphics().setDepth(3);
    const { x, y, width, height } = location;
    details.fillStyle(0x754d52, 1);
    for (let index = 0; index < 4; index += 1) {
      const start = x + index * (width / 4);
      details.fillTriangle(start, y, start + width / 8, y - 14, start + width / 4, y);
    }
    details.fillStyle(0x59646b, 1).fillRoundedRect(x + 22, y + 36, 92, height - 36, 4);
    details.lineStyle(2, 0x8a9698, 1);
    for (let line = 1; line < 4; line += 1) details.lineBetween(x + 22, y + 36 + line * 20, x + 114, y + 36 + line * 20);
    details.fillStyle(0xcce0de, 1).fillRoundedRect(x + 144, y + 43, 38, 29, 3);
    details.fillStyle(0x3c4f54, 1).fillRoundedRect(x + 151, y + height - 35, 25, 35, 3);
  }

  private drawPark(location: Location): void {
    const details = this.add.graphics().setDepth(1);
    const { x, y, width, height } = location;
    details.fillStyle(colorValue(location.color), 0.84).fillRoundedRect(x, y, width, height, 24);
    details.lineStyle(3, 0x547d55, 0.35).strokeRoundedRect(x, y, width, height, 24);
    details.fillStyle(0x77bdd0, 0.92).fillEllipse(x + width / 2, y + 92, 180, 74);
    details.lineStyle(4, 0xd9eddb, 0.75).strokeEllipse(x + width / 2, y + 92, 190, 84);
    details.fillStyle(0xd8c49a, 1).fillRoundedRect(x + 24, y + 138, 68, 8, 3);
    details.fillStyle(0x7b6047, 1).fillRect(x + 29, y + 146, 5, 14).fillRect(x + 82, y + 146, 5, 14);
    details.fillStyle(0xd8c49a, 1).fillRoundedRect(x + width - 92, y + 138, 68, 8, 3);
    details.fillStyle(0x7b6047, 1).fillRect(x + width - 87, y + 146, 5, 14).fillRect(x + width - 34, y + 146, 5, 14);
    this.add.text(x + 18, y + 15, location.name, {
      color: '#214d3a', fontFamily: 'Manrope, Arial, sans-serif', fontSize: '13px', fontStyle: 'bold',
      backgroundColor: '#f3f0d9dd', padding: { x: 7, y: 3 },
    }).setDepth(5);
  }

  private reconcileAgents(): void {
    const activeIds = new Set(this.snapshot.agents.map((agent) => agent.id));
    for (const [id, view] of this.agentViews) {
      if (!activeIds.has(id)) {
        view.container.destroy(true);
        this.agentViews.delete(id);
      }
    }

    for (const agent of this.snapshot.agents) {
      const state = visualStateForAgent(agent);
      const existing = this.agentViews.get(agent.id);
      if (existing) {
        existing.targetX = agent.x;
        existing.targetY = agent.y;
        existing.state = state;
        existing.activity.setText(visualStateLabel(state));
        existing.face.setText(moodPresentation(agent.mood).face);
        continue;
      }
      this.agentViews.set(agent.id, this.createAgentView(agent, state));
    }
    this.setSelectedAgent(this.selectedAgentId);
  }

  private createAgentView(agent: AgentState, state: AgentVisualState): AgentView {
    const appearance = appearanceForAgent(this.snapshot.seed, agent.id);
    const shadow = this.add.ellipse(0, 11, 27, 10, 0x18373b, 0.22);
    const selection = this.add.ellipse(0, 9, 39, 19, 0xffd76b, 0.08).setStrokeStyle(2, 0xffd76b, 0.95).setVisible(agent.id === this.selectedAgentId);
    const leftLeg = this.add.rectangle(-4, 6, 6, 13, colorValue(appearance.trousers)).setOrigin(0.5, 0);
    const rightLeg = this.add.rectangle(4, 6, 6, 13, colorValue(appearance.trousers)).setOrigin(0.5, 0);
    const torso = this.add.rectangle(0, -3, 21, 22, colorValue(appearance.shirt)).setStrokeStyle(1, 0xffffff, 0.36);
    const head = this.add.circle(0, -20, 9, colorValue(appearance.skin)).setStrokeStyle(1, 0x5d4034, 0.2);
    const face = this.add.text(0, -18, moodPresentation(agent.mood).face, {
      color: '#593f37', fontFamily: 'Arial, sans-serif', fontSize: '8px', fontStyle: 'bold',
    }).setOrigin(0.5);
    const body = this.add.container(0, 0, [
      leftLeg,
      rightLeg,
      torso,
      this.createOutfitDetail(appearance),
      head,
      this.createHair(appearance),
      face,
      this.createAccessory(appearance),
    ]);
    const name = this.add.text(0, 25, agent.name, {
      color: '#17343b', fontFamily: 'Manrope, Arial, sans-serif', fontSize: '11px', fontStyle: 'bold',
      backgroundColor: '#fffdf1e8', padding: { x: 5, y: 2 },
    }).setOrigin(0.5).setVisible(agent.id === this.selectedAgentId);
    const activity = this.add.text(0, 40, visualStateLabel(state), {
      color: '#456269', fontFamily: 'Manrope, Arial, sans-serif', fontSize: '8px',
      backgroundColor: '#f7f0d6dc', padding: { x: 4, y: 1 },
    }).setOrigin(0.5);
    const container = this.add.container(agent.x, agent.y, [shadow, selection, body, name, activity]);
    container.setSize(48, 72).setInteractive({ useHandCursor: true });
    container.on('pointerdown', (_pointer: Phaser.Input.Pointer, _x: number, _y: number, event: Phaser.Types.Input.EventData) => {
      event.stopPropagation();
      const latest = this.snapshot.agents.find((item) => item.id === agent.id);
      if (latest) {
        this.onManualCameraInput('SELECT_AGENT');
        this.onSelect(latest);
        this.focusAgent(latest.id);
      }
    });
    container.setDepth(10);
    const view: AgentView = {
      container, body, leftLeg, rightLeg, activity, name, face, selection,
      targetX: agent.x, targetY: agent.y, state,
      phaseOffset: (stablePhase(agent.id) % 1000) / 1000 * Math.PI * 2,
    };
    return view;
  }

  private createHair(appearance: AgentAppearance): Phaser.GameObjects.Graphics {
    const hair = this.add.graphics();
    hair.fillStyle(colorValue(appearance.hair), 1);
    if (appearance.hairStyle === 'crop') hair.fillCircle(0, -23, 9).fillRect(-9, -23, 18, 5);
    if (appearance.hairStyle === 'wave') hair.fillCircle(-4, -25, 6).fillCircle(3, -25, 6).fillCircle(7, -21, 4);
    if (appearance.hairStyle === 'tuft') hair.fillTriangle(-8, -22, -4, -31, 0, -23).fillTriangle(-1, -24, 5, -32, 8, -21);
    if (appearance.hairStyle === 'bun') hair.fillCircle(0, -24, 9).fillRect(-9, -24, 18, 5).fillCircle(6, -31, 5);
    return hair;
  }

  private createAccessory(appearance: AgentAppearance): Phaser.GameObjects.Graphics {
    const item = this.add.graphics();
    const accent = colorValue(appearance.accent);
    if (appearance.accessory === 'glasses') {
      item.lineStyle(1.5, 0x34434d, 1).strokeCircle(-4, -20, 3).strokeCircle(4, -20, 3);
      item.lineBetween(-1, -20, 1, -20);
    }
    if (appearance.accessory === 'headband') item.fillStyle(accent, 1).fillRect(-8, -26, 16, 3);
    if (appearance.accessory === 'cap') item.fillStyle(accent, 1).fillRoundedRect(-8, -29, 16, 7, 3).fillRect(3, -23, 9, 2);
    if (appearance.accessory === 'scarf') item.fillStyle(accent, 1).fillRoundedRect(-10, -12, 20, 4, 2).fillRect(5, -9, 4, 9);
    return item;
  }

  private createOutfitDetail(appearance: AgentAppearance): Phaser.GameObjects.Graphics {
    const detail = this.add.graphics();
    const accent = colorValue(appearance.accent);
    if (appearance.outfitStyle === 'stripe') detail.fillStyle(accent, 0.9).fillRect(-10, -5, 20, 4);
    if (appearance.outfitStyle === 'vest') {
      detail.lineStyle(3, accent, 0.9).lineBetween(-6, -12, -2, 6).lineBetween(6, -12, 2, 6);
    }
    if (appearance.outfitStyle === 'apron') detail.fillStyle(accent, 0.78).fillRoundedRect(-7, -7, 14, 14, 2);
    if (appearance.outfitStyle === 'sash') detail.lineStyle(4, accent, 0.9).lineBetween(-8, -11, 7, 7);
    return detail;
  }

  private animateAgent(view: AgentView, time: number): void {
    const pulse = time / 250 + view.phaseOffset;
    view.body.setRotation(0).setScale(1).setY(0);
    view.leftLeg.y = 0;
    view.rightLeg.y = 0;
    if (view.state === 'WALK') {
      view.body.y = Math.sin(pulse * 1.8) * 1.2;
      view.leftLeg.y = Math.sin(pulse * 2.4) * 2;
      view.rightLeg.y = -Math.sin(pulse * 2.4) * 2;
    } else if (view.state === 'SLEEP') {
      view.body.rotation = -0.16;
      view.body.y = 4 + Math.sin(pulse * 0.45) * 0.8;
    } else if (view.state === 'REST') {
      view.body.scaleY = 0.94 + Math.sin(pulse * 0.55) * 0.025;
      view.body.y = 3;
    } else if (view.state === 'EAT') view.body.y = Math.abs(Math.sin(pulse * 1.5)) * 1.7;
    else if (view.state === 'WORK') view.body.rotation = Math.sin(pulse * 1.9) * 0.04;
    else if (view.state === 'BUY_FOOD') view.body.rotation = Math.sin(pulse) * 0.045;
    else if (view.state === 'SOCIALIZE') view.body.y = Math.sin(pulse * 1.1) * 1.3;
    else view.body.scaleY = 1 + Math.sin(pulse * 0.45) * 0.015;
  }

  private drawSocialConnections(): void {
    if (!this.socialLayer) return;
    this.socialLayer.clear();
    for (const interaction of this.snapshot.active_social_interactions) this.drawInteraction(interaction);
  }

  private drawInteraction(interaction: SocialInteraction): void {
    if (!this.socialLayer) return;
    const first = this.agentViews.get(interaction.initiator_id);
    const second = this.agentViews.get(interaction.partner_id);
    if (!first || !second) return;
    const color = interaction.phase === 'CONVERSING' ? 0x46a995 : 0xd8994d;
    this.socialLayer.lineStyle(2, color, 0.7).lineBetween(first.container.x, first.container.y - 4, second.container.x, second.container.y - 4);
    this.socialLayer.lineStyle(2, color, 0.8).strokeCircle(first.container.x, first.container.y + 4, 19).strokeCircle(second.container.x, second.container.y + 4, 19);
  }

  private processVisualEvents(events: WorldEvent[]): void {
    for (const event of events) {
      if (this.seenEventIds.has(event.id)) continue;
      this.seenEventIds.add(event.id);
      if (event.type === 'MOOD_CHANGED') this.showMoodFeedback(event);
    }
    if (this.seenEventIds.size > 300) {
      const retained = new Set(events.map((event) => event.id));
      this.seenEventIds.clear();
      for (const id of retained) this.seenEventIds.add(id);
    }
  }

  private showMoodFeedback(event: WorldEvent): void {
    const current = Number(event.metadata.current_mood ?? 0);
    const delta = Number(event.metadata.applied_delta ?? 0);
    const agentId = String(event.metadata.agent_id ?? '');
    if (Math.abs(current) < 60 || delta === 0) return;
    const view = this.agentViews.get(agentId);
    if (!view) return;
    const feedback = this.add.text(view.container.x, view.container.y - 56, delta > 0 ? '↑' : '↓', {
      color: delta > 0 ? '#eab15d' : '#c65353', fontFamily: 'Arial, sans-serif', fontSize: '17px', fontStyle: 'bold',
    }).setOrigin(0.5).setDepth(20);
    this.tweens.add({
      targets: feedback, y: feedback.y - 20, alpha: 0, duration: 1_400, ease: 'Sine.easeOut',
      onComplete: () => feedback.destroy(),
    });
  }

  private emitCommunicationDiagnostics(nowMs: number): void {
    const diagnostics = this.communicationLayer.diagnostics(nowMs);
    const signature = JSON.stringify(diagnostics);
    if (signature === this.communicationDiagnosticSignature) return;
    this.communicationDiagnosticSignature = signature;
    this.onCommunicationChange(diagnostics);
  }

  private sampleFocusGeometry(nowMs: number): void {
    const moment = this.directedMoment;
    if (!moment || this.focusRegionEmitted) return;
    const elapsed = nowMs - this.focusTrackingStartedAtMs;
    const endAt = FOCUS_FRAMING_PARAMETERS.settleDelayMs
      + FOCUS_FRAMING_PARAMETERS.samplingDurationMs;
    if (elapsed >= endAt) {
      this.finishFocusGeometry();
      return;
    }
    if (
      elapsed < FOCUS_FRAMING_PARAMETERS.settleDelayMs
      || nowMs - this.focusLastSampleAtMs < 100
    ) return;
    const participantBounds = moment.participantIds
      .map((agentId) => this.agentViews.get(agentId)?.container.getBounds())
      .filter((bounds): bounds is Phaser.Geom.Rectangle => Boolean(bounds))
      .map(toFocusRectangle);
    if (participantBounds.length !== moment.participantIds.length) return;
    const communicationBounds = (
      this.communicationRenderer?.worldBoundsForAgents(moment.participantIds) ?? []
    ).map(toFocusRectangle);
    const camera = this.cameras.main;
    const sample = createFocusGeometrySample({
      moment,
      participantBounds,
      communicationBounds,
      cameraWorldView: toFocusRectangle(camera.worldView),
      cameraState: {
        scroll_x: Number(camera.scrollX.toFixed(3)),
        scroll_y: Number(camera.scrollY.toFixed(3)),
        zoom: Number(camera.zoom.toFixed(6)),
        viewport_width: camera.width,
        viewport_height: camera.height,
      },
      canvasResolution: {
        width: this.game.canvas.width,
        height: this.game.canvas.height,
      },
      sampledAt: new Date().toISOString(),
    });
    if (sample) {
      this.focusSamples.push(sample);
      this.focusLastSampleAtMs = nowMs;
    }
  }

  private finishFocusGeometry(): void {
    if (this.focusRegionEmitted) return;
    const region = mergeFocusGeometrySamples(this.focusSamples);
    if (region) this.onFocusRegion(region);
    this.focusRegionEmitted = true;
  }
}

function toFocusRectangle(rectangle: FocusRectangle): FocusRectangle {
  return {
    x: rectangle.x,
    y: rectangle.y,
    width: rectangle.width,
    height: rectangle.height,
  };
}

function focusMomentSignature(moment: DirectedMoment | null): string {
  if (!moment) return '';
  return [
    moment.eventId,
    moment.presentationLevel,
    moment.suggestedFocus,
    ...moment.participantIds,
  ].join('|');
}

function stablePhase(agentId: string): number {
  let value = 0;
  for (let index = 0; index < agentId.length; index += 1) {
    value = (value * 31 + agentId.charCodeAt(index)) >>> 0;
  }
  return value;
}
