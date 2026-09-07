import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties } from 'react';

import { AquariumCanvas } from './aquarium/AquariumCanvas';
import {
  appearanceForAgent,
  eventCategory,
  goalLabel,
  goalProgressText,
  moodLabel,
  moodTendency,
  type EventCategory,
} from './aquarium/visuals';
import {
  ambientPresentation,
  importantEventCard,
  isSpectatorEvent,
  moodPresentation,
  selectedAgentFrom,
  type InterfaceMode,
} from './aquarium/spectator';
import {
  advanceDirector,
  applyManualDirectorOverride,
  averageDirectorDurationMs,
  createDirectorState,
  directorReasonLabel,
  ingestDirectorEvents,
  nextDirectorWakeAt,
  setDirectorEnabled,
  type DirectorState,
  type ManualOverrideReason,
} from './aquarium/director';
import {
  captureBufferDurationMs,
  createCaptureState,
  type CaptureState,
} from './aquarium/capture';
import { RollingCaptureController } from './aquarium/rollingCapture';
import type { AuthoritativeFocusRegion } from './aquarium/focusFraming';
import {
  createVisualCommunicationDiagnostics,
  type VisualCommunicationDiagnostics,
} from './aquarium/visualCommunication';
import type {
  AgentState,
  ConnectionStatus,
  DecisionUnavailableReason,
  HousingDecision,
  LocationCategory,
  PersonalGoalEndReason,
  PersonalGoalStatus,
  PersonalGoalType,
  PersonalityTrait,
  RelationshipState,
  WorldEvent,
  WorldTime,
} from './types';
import { useWorldSocket } from './useWorldSocket';
import { OperationalPanel } from './OperationalPanel';

const statusLabels: Record<ConnectionStatus, string> = {
  connecting: 'Conectando', connected: 'Ao vivo', disconnected: 'Reconectando',
};

const actionLabels = {
  WANDER: 'Passeando',
  WORK: 'Trabalhando',
  BUY_FOOD: 'Comprando comida',
  EAT: 'Comendo',
  REST: 'Descansando',
  SLEEP: 'Dormindo',
  SOCIALIZE: 'Conversando',
} as const;

const actionStatusLabels = {
  MOVING_TO_TARGET: 'A caminho',
  WAITING_TO_START: 'Aguardando início',
  IN_PROGRESS: 'Em andamento',
} as const;

const unavailableReasonLabels: Record<DecisionUnavailableReason, string> = {
  NO_FOOD: 'Sem comida no inventário',
  FOOD_ALREADY_AVAILABLE: 'Já possui comida',
  INSUFFICIENT_FUNDS: 'Dinheiro insuficiente',
  OUTSIDE_WORK_WINDOW: 'Fora do horário de trabalho',
  NO_SOCIAL_PARTNER: 'Nenhum parceiro disponível por perto',
};

const considerationLabels: Record<string, string> = {
  hunger: 'fome',
  energy_readiness: 'energia',
  stock_shortage: 'estoque vazio',
  affordability: 'poder de compra',
  fatigue: 'cansaço',
  daytime_fit: 'período do dia',
  physical_fatigue: 'fadiga física',
  sleep_pressure: 'pressão de sono',
  schedule: 'horário',
  hunger_readiness: 'saciedade',
  financial_need: 'necessidade financeira',
  needs_calm: 'necessidades calmas',
  schedule_free: 'agenda livre',
  fallback: 'base',
  social_opportunity: 'oportunidade social',
  social_distance: 'proximidade',
  social_affinity: 'afinidade atual',
  social_novelty: 'novidade social',
};

const personalityLabels: Record<PersonalityTrait, string> = {
  sociability: 'Sociabilidade',
  ambition: 'Ambição',
  responsibility: 'Responsabilidade',
  impulsivity: 'Impulsividade',
  generosity: 'Generosidade',
};

const relationshipStateLabels: Record<RelationshipState, string> = {
  NEUTRAL: 'Neutra',
  FRIEND: 'Amizade',
  RIVAL: 'Rivalidade',
};

const eventCategoryLabels: Record<EventCategory, string> = {
  world: 'Cidade',
  movement: 'Trajeto',
  needs: 'Necessidade',
  economy: 'Rotina',
  social: 'Social',
  mood: 'Humor',
  goal: 'Objetivo',
};

const goalStatusLabels: Record<PersonalGoalStatus, string> = {
  ACTIVE: 'Em andamento',
  COMPLETED: 'Concluído',
  ABANDONED: 'Encerrado',
};

const goalEndReasonLabels: Record<PersonalGoalEndReason, string> = {
  TARGET_REACHED: 'Meta atingida',
  STALLED: 'Sem progresso por vários dias',
  DEADLINE_REACHED: 'Prazo encerrado',
};

const housingDecisionLabels: Record<HousingDecision, string> = {
  STAY: 'Permanecer',
  UPGRADE: 'Mais conforto',
  DOWNGRADE: 'Menor custo',
};

const housingReasonLabels: Record<string, string> = {
  CRITICAL_SURVIVAL_NEED: 'necessidade crítica priorizada',
  MOVE_COOLDOWN_ACTIVE: 'mudança recente ainda em cooldown',
  PERSISTENT_FINANCIAL_PRESSURE: 'pressão financeira persistente',
  RECENT_EXPENSE_MISSED: 'despesa recente não coberta',
  LOW_RESERVE_COVERAGE: 'baixa cobertura da reserva',
  RECENT_OPERATING_DEFICIT: 'despesas recentes acima da renda',
  PERSISTENT_PRESSURE_NOT_YET_ESTABLISHED: 'pressão ainda sem histórico suficiente',
  LOWEST_COST_PROFILE: 'já está no menor custo',
  ACTIVE_SAVINGS_GOAL_CAUTION: 'objetivo de reserva torna o upgrade mais cauteloso',
  INSUFFICIENT_STABILITY_HISTORY: 'estabilidade recente ainda insuficiente',
  CURRENT_RESERVE_BELOW_UPGRADE_MINIMUM: 'reserva atual abaixo do mínimo',
  PROJECTED_RESERVE_TOO_LOW: 'reserva projetada insuficiente',
  PROJECTED_COST_NOT_SUSTAINABLE: 'novo custo não se sustenta pela renda recente',
  MOVING_COST_WOULD_BREACH_SURVIVAL_RESERVE: 'custo da mudança comprometeria a sobrevivência',
  SUSTAINABLE_COMFORT_UPGRADE: 'upgrade sustentável após estabilidade',
  HIGHEST_COMFORT_PROFILE: 'já está no maior conforto',
  CURRENT_HOME_REMAINS_COHERENT: 'moradia atual continua coerente',
};

const locationCategoryLabels: Record<LocationCategory, string> = {
  RESIDENCE: 'Moradia',
  COMMERCE: 'Comércio',
  OFFICE: 'Escritório',
  WORKSHOP: 'Oficina',
  SOCIAL: 'Social',
  SERVICE: 'Serviço',
};

function formatSignedPercent(value: number): string {
  const percentage = value * 100;
  const formatted = Math.abs(percentage).toFixed(1).replace('.', ',');
  return `${percentage >= 0 ? '+' : '−'}${formatted}%`;
}

function formatTime(time: WorldTime): string {
  return `${String(time.hour).padStart(2, '0')}:${String(time.minute).padStart(2, '0')}`;
}

function formatMoney(cents: number): string {
  return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(cents / 100);
}

function formatSignedMoney(cents: number): string {
  if (cents === 0) return formatMoney(0);
  return `${cents > 0 ? '+' : '−'}${formatMoney(Math.abs(cents))}`;
}

function formatMinuteOfDay(totalMinutes: number): string {
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}`;
}

function formatSocialTimestamp(totalMinutes: number | null): string {
  if (totalMinutes === null) return 'sem encontro';
  const wholeMinutes = Math.floor(totalMinutes);
  const minuteOfDay = wholeMinutes % (24 * 60);
  return `dia ${Math.floor(wholeMinutes / (24 * 60)) + 1}, ${formatMinuteOfDay(minuteOfDay)}`;
}

function worldTotalMinutes(time: WorldTime): number {
  return (time.day - 1) * 24 * 60 + time.hour * 60 + time.minute;
}

function describeEvent(event: WorldEvent): string {
  const agentName = String(event.metadata.agent_name ?? 'Um morador');
  const rawGoalType = event.metadata.goal_type;
  const goalDescription = typeof rawGoalType === 'string'
    ? (goalLabel(rawGoalType as PersonalGoalType) ?? 'um objetivo pessoal').toLocaleLowerCase('pt-BR')
    : 'um objetivo pessoal';
  switch (event.type) {
    case 'WORLD_STARTED': return 'A cidade despertou pela primeira vez';
    case 'WORLD_RESUMED': return 'A cidade retomou seu ritmo';
    case 'DESTINATION_CHOSEN':
      return `${agentName} seguiu para ${String(event.metadata.destination_name ?? 'outro local')}`;
    case 'AGENT_MOVED':
      return `${agentName} chegou a ${String(event.metadata.location_name ?? 'seu destino')}`;
    case 'HUNGER_HIGH':
      return `${agentName} está com muita fome`;
    case 'ENERGY_LOW':
      return `${agentName} está ficando sem energia`;
    case 'FOOD_PURCHASE_STARTED':
      return `${agentName} começou a comprar comida`;
    case 'FOOD_PURCHASED':
      return `${agentName} comprou ${String(event.metadata.quantity ?? 0)} unidades de comida`;
    case 'FOOD_PURCHASE_FAILED':
      return `${agentName} não conseguiu comprar comida`;
    case 'FOOD_CONSUMED':
      return `${agentName} consumiu uma unidade de comida`;
    case 'MONEY_LOW':
      return `${agentName} está com pouco dinheiro`;
    case 'FOOD_LOW':
      return `A comida de ${agentName} acabou`;
    case 'WORK_COMMUTE_STARTED':
      return `${agentName} saiu para trabalhar`;
    case 'WORK_STARTED':
      return `${agentName} começou a trabalhar`;
    case 'WORK_FINISHED':
      return `${agentName} terminou o expediente`;
    case 'SALARY_RECEIVED':
      return `${agentName} recebeu ${formatMoney(Number(event.metadata.salary_cents ?? 0))}`;
    case 'RECURRING_EXPENSE_PAID':
      return `${agentName} pagou ${formatMoney(Number(event.metadata.total_cost_cents ?? 0))} em despesas recorrentes`;
    case 'RECURRING_EXPENSE_MISSED':
      return `${agentName} não conseguiu cobrir as despesas recorrentes`;
    case 'FINANCIAL_RESERVE_LOW':
      return `${agentName} está com a reserva financeira baixa`;
    case 'HOME_CHANGED':
      return event.metadata.direction === 'UPGRADE'
        ? `${agentName} mudou para uma moradia mais confortável`
        : `${agentName} mudou para uma moradia de menor custo`;
    case 'EATING_STARTED':
      return `${agentName} começou a comer`;
    case 'AGENT_ATE':
      return `${agentName} matou a fome`;
    case 'EATING_FINISHED':
      return `${agentName} terminou de comer`;
    case 'REST_STARTED':
      return `${agentName} parou para descansar`;
    case 'REST_FINISHED':
      return `${agentName} terminou o descanso`;
    case 'SLEEP_STARTED':
      return `${agentName} foi dormir`;
    case 'SLEEP_FINISHED':
      return `${agentName} acordou com energia renovada`;
    case 'SOCIAL_APPROACH_STARTED':
      return `${String(event.metadata.initiator_name)} foi conversar com ${String(event.metadata.partner_name)}`;
    case 'CONVERSATION_STARTED':
      return `${String(event.metadata.initiator_name)} e ${String(event.metadata.partner_name)} começaram a conversar`;
    case 'CONVERSATION_FINISHED':
      return `${String(event.metadata.initiator_name)} e ${String(event.metadata.partner_name)} terminaram a conversa`;
    case 'AFFINITY_CHANGED': {
      const delta = Number(event.metadata.affinity_delta ?? 0);
      const direction = delta > 0 ? 'se aproximaram' : delta < 0 ? 'se desentenderam' : 'mantiveram a afinidade';
      return `${String(event.metadata.initiator_name)} e ${String(event.metadata.partner_name)} ${direction}`;
    }
    case 'FRIENDSHIP_FORMED':
      return `${String(event.metadata.initiator_name)} e ${String(event.metadata.partner_name)} se tornaram amigos`;
    case 'FRIENDSHIP_ENDED':
      return `A amizade entre ${String(event.metadata.initiator_name)} e ${String(event.metadata.partner_name)} esfriou`;
    case 'RIVALRY_FORMED':
      return `${String(event.metadata.initiator_name)} e ${String(event.metadata.partner_name)} desenvolveram uma rivalidade`;
    case 'RIVALRY_ENDED':
      return `A rivalidade entre ${String(event.metadata.initiator_name)} e ${String(event.metadata.partner_name)} perdeu força`;
    case 'ROMANTIC_INTEREST_FORMED':
      return `${String(event.metadata.source_agent_name)} começou a demonstrar interesse por ${String(event.metadata.target_agent_name)}`;
    case 'ROMANTIC_INTEREST_ENDED':
      return `O interesse de ${String(event.metadata.source_agent_name)} por ${String(event.metadata.target_agent_name)} diminuiu`;
    case 'MUTUAL_ROMANTIC_INTEREST_FORMED':
      return `${String(event.metadata.agent_a_name)} e ${String(event.metadata.agent_b_name)} demonstram interesse mútuo`;
    case 'MUTUAL_ROMANTIC_INTEREST_ENDED':
      return `O interesse mútuo entre ${String(event.metadata.agent_a_name)} e ${String(event.metadata.agent_b_name)} deixou de existir`;
    case 'ROMANTIC_RELATIONSHIP_STARTED':
      return `${String(event.metadata.agent_a_name)} e ${String(event.metadata.agent_b_name)} começaram um relacionamento`;
    case 'ROMANTIC_RELATIONSHIP_ENDED':
      return `${String(event.metadata.agent_a_name)} e ${String(event.metadata.agent_b_name)} terminaram o relacionamento`;
    case 'GOAL_STARTED':
      return `${agentName} decidiu ${goalDescription}`;
    case 'GOAL_COMPLETED':
      return `${agentName} atingiu seu objetivo de ${goalDescription}`;
    case 'GOAL_ABANDONED':
      return `${agentName} encerrou seu objetivo de ${goalDescription}`;
    case 'MOOD_CHANGED': {
      const improved = Number(event.metadata.applied_delta ?? 0) > 0;
      const causes: Record<string, string> = {
        CONVERSATION_POSITIVE: 'depois de uma boa conversa',
        CONVERSATION_NEGATIVE: 'depois de uma conversa difícil',
        FRIENDSHIP_FORMED: 'com uma nova amizade',
        FRIENDSHIP_ENDED: 'com o fim de uma amizade',
        RIVALRY_FORMED: 'com uma nova rivalidade',
        RIVALRY_ENDED: 'com o alívio de uma rivalidade',
        HUNGER_HIGH: 'por causa da fome',
        ENERGY_LOW: 'por causa do cansaço',
        MONEY_LOW: 'por estar com pouco dinheiro',
        GOAL_COMPLETED: 'por concluir um objetivo pessoal',
        GOAL_ABANDONED: 'por deixar um objetivo para trás',
        MUTUAL_ROMANTIC_INTEREST: 'ao perceber um interesse correspondido',
        ROMANTIC_RELATIONSHIP_STARTED: 'ao começar um relacionamento',
        ROMANTIC_RELATIONSHIP_ENDED: 'após o término de um relacionamento',
      };
      const cause = causes[String(event.metadata.cause)] ?? 'após um acontecimento marcante';
      return `${agentName} ficou ${improved ? 'mais animado' : 'mais abatido'} ${cause}`;
    }
  }
}

function GoalPanel({ agent, time }: { agent: AgentState; time: WorldTime | undefined }) {
  const goal = agent.personal_goal;
  if (!goal) {
    return (
      <div className="goal-box" aria-label="Objetivo pessoal do morador">
        <div className="goal-heading"><span>Objetivo atual</span><strong>Em formação</strong></div>
        <small>O morador ainda está reunindo contexto para escolher uma meta.</small>
      </div>
    );
  }
  const elapsedMinutes = Math.max(0, (time ? worldTotalMinutes(time) : goal.updated_at) - goal.started_at);
  const elapsedDay = Math.floor(elapsedMinutes / (24 * 60)) + 1;
  const progress = Math.min(100, goal.progress / goal.target * 100);
  return (
    <div className={`goal-box goal-${goal.status.toLowerCase()}`} aria-label="Objetivo pessoal do morador">
      <div className="goal-heading">
        <span>Objetivo atual</span>
        <strong>{goalStatusLabels[goal.status]}</strong>
      </div>
      <h4>{goalLabel(goal.type)}</h4>
      <div className="goal-progress-copy">
        <strong>{goalProgressText(goal)}</strong>
        <span>Dia {elapsedDay}</span>
      </div>
      <div className="goal-track" role="progressbar" aria-label="Progresso do objetivo" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(progress)}>
        <span style={{ width: `${progress}%` }} />
      </div>
      {goal.end_reason && <small>{goalEndReasonLabels[goal.end_reason]}</small>}
    </div>
  );
}

function MoodPanel({ agent }: { agent: AgentState }) {
  const position = (agent.mood + 100) / 2;
  const magnitude = Math.abs(agent.mood) / 2;
  const start = agent.mood < 0 ? position : 50;
  return (
    <div className="mood-box" aria-label="Humor do morador">
      <div className="mood-heading">
        <span>Humor</span>
        <strong>{moodLabel(agent.mood)} · {Math.round(agent.mood)}</strong>
      </div>
      <div className="mood-track" role="meter" aria-valuemin={-100} aria-valuemax={100} aria-valuenow={Math.round(agent.mood)}>
        <i className={agent.mood >= 0 ? 'positive' : 'negative'} style={{ left: `${start}%`, width: `${magnitude}%` }} />
        <b style={{ left: `${position}%` }} />
      </div>
      <small>{moodTendency(agent.mood, agent.mood_baseline)}</small>
    </div>
  );
}

function NeedMeter({
  label,
  value,
  kind,
  trend,
}: {
  label: string;
  value: number;
  kind: 'hunger' | 'energy';
  trend: string;
}) {
  const roundedValue = Math.round(value);
  return (
    <div className={`need-meter ${kind}`}>
      <div className="need-label"><span>{label}</span><strong>{roundedValue}</strong></div>
      <div
        className="need-track"
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={roundedValue}
      >
        <span style={{ width: `${roundedValue}%` }} />
      </div>
      <small>{trend}</small>
    </div>
  );
}

function ResidentAvatar({ agent, seed }: { agent: AgentState; seed: number }) {
  const appearance = appearanceForAgent(seed, agent.id);
  const style = {
    '--avatar-skin': appearance.skin,
    '--avatar-hair': appearance.hair,
    '--avatar-shirt': appearance.shirt,
    '--avatar-trousers': appearance.trousers,
    '--avatar-accent': appearance.accent,
  } as CSSProperties;
  return (
    <span
      className={`resident-avatar hair-${appearance.hairStyle} accessory-${appearance.accessory} outfit-${appearance.outfitStyle}`}
      style={style}
      aria-label={`Avatar visual persistente de ${agent.name}`}
    >
      <i className="avatar-hair" />
      <i className="avatar-head" />
      <i className="avatar-accessory" />
      <i className="avatar-body" />
    </span>
  );
}

function SpectatorResidentPanel({
  agent,
  seed,
  homeName,
  friendNames,
  rivalNames,
  partnerName,
}: {
  agent: AgentState;
  seed: number;
  homeName: string;
  friendNames: string[];
  rivalNames: string[];
  partnerName: string | null;
}) {
  const mood = moodPresentation(agent.mood);
  const goal = agent.personal_goal ? goalLabel(agent.personal_goal.type) : 'Escolhendo um novo objetivo';
  const pressure = agent.hunger >= 80
    ? 'Está precisando comer'
    : agent.energy <= 25
      ? 'Está muito cansado'
      : agent.financial_reserve_low
        ? 'Está cuidando de uma reserva baixa'
        : null;
  return (
    <div className="spectator-resident" data-testid="spectator-resident">
      <div className="resident-identity spectator-identity">
        <ResidentAvatar agent={agent} seed={seed} />
        <div>
          <h3>{agent.name}</h3>
          <p>{mood.icon} {mood.label}</p>
        </div>
      </div>
      <div className="spectator-now">
        <span>{INDICATOR_FOR_ACTION[agent.current_action]}</span>
        <div><small>Agora</small><strong>{actionLabels[agent.current_action]}</strong></div>
      </div>
      <div className="spectator-facts" aria-label="Resumo humano do morador">
        <p><span>☕</span><strong>{agent.profession}</strong></p>
        <p><span>🏠</span><strong>{homeName}</strong><small>Conforto {agent.housing_comfort.toFixed(0)}/100</small></p>
        <p><span>🎯</span><strong>{goal}</strong></p>
        <p><span>❤️</span><strong>{partnerName ? `${partnerName} — namorando` : 'Sem relacionamento'}</strong></p>
        <p><span>💰</span><strong>{formatMoney(agent.money_cents)}</strong><small>Moradia {formatMoney(agent.housing_cost_cents)}/{agent.recurring_expense_period_days} dias</small></p>
      </div>
      {pressure && <div className="spectator-pressure">⚠ {pressure}</div>}
      <div className="spectator-social">
        <div><span>🤝 Amigos</span><strong>{friendNames.length > 0 ? friendNames.join(', ') : 'Ainda nenhum'}</strong></div>
        <div><span>⚔ Rivais</span><strong>{rivalNames.length > 0 ? rivalNames.join(', ') : 'Nenhum'}</strong></div>
      </div>
      <p className="spectator-depth-hint">Use o modo Debug para ver Utility AI, scores e histórico completo.</p>
    </div>
  );
}

const INDICATOR_FOR_ACTION = {
  WANDER: '🚶', WORK: '💼', BUY_FOOD: '🛒', EAT: '🍴', REST: '☕', SLEEP: 'Zz', SOCIALIZE: '💬',
} as const;

export default function App() {
  const { snapshot, status } = useWorldSocket();
  const [mode, setMode] = useState<InterfaceMode>('spectator');
  const [director, setDirector] = useState<DirectorState>(() => createDirectorState(true));
  const [capture, setCapture] = useState<CaptureState<Blob>>(() => createCaptureState<Blob>(false));
  const [captureCanvas, setCaptureCanvas] = useState<HTMLCanvasElement | null>(null);
  const [visualCommunication, setVisualCommunication] = useState<VisualCommunicationDiagnostics>(
    createVisualCommunicationDiagnostics,
  );
  const [focusRegion, setFocusRegion] = useState<AuthoritativeFocusRegion | null>(null);
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);
  const captureController = useRef<RollingCaptureController | null>(null);
  const lastCaptureMomentEventId = useRef<string | null>(null);
  const seenScoredEventIds = useRef(new Set<string>());
  const eventsInitialized = useRef(false);
  const selectedAgent = useMemo(
    () => selectedAgentFrom(snapshot?.agents ?? [], selectedAgentId),
    [selectedAgentId, snapshot],
  );
  const selectedDestination = useMemo(
    () => snapshot?.locations.find((location) => location.id === selectedAgent?.destination_id),
    [selectedAgent?.destination_id, snapshot?.locations],
  );
  const selectedWorkplace = useMemo(
    () => snapshot?.locations.find((location) => location.id === selectedAgent?.workplace_id),
    [selectedAgent?.workplace_id, snapshot?.locations],
  );
  const selectedHome = useMemo(
    () => snapshot?.locations.find((location) => location.id === selectedAgent?.home_id),
    [selectedAgent?.home_id, snapshot?.locations],
  );
  const selectedRelationships = useMemo(() => (
    snapshot?.relationships
      .filter((relationship) => (
        relationship.agent_a === selectedAgentId || relationship.agent_b === selectedAgentId
      ))
      .sort((left, right) => right.affinity - left.affinity) ?? []
  ), [selectedAgentId, snapshot?.relationships]);
  const selectedRomanticInterests = useMemo(() => (
    snapshot?.romantic_interests
      .filter((interest) => interest.source_agent_id === selectedAgentId)
      .sort((left, right) => right.attraction - left.attraction) ?? []
  ), [selectedAgentId, snapshot?.romantic_interests]);
  const selectedRomanticRelationships = useMemo(() => (
    snapshot?.romantic_relationships
      .filter((relationship) => (
        relationship.relationship_count > 0
        && (relationship.agent_a === selectedAgentId || relationship.agent_b === selectedAgentId)
      ))
      .sort((left, right) => {
        if (left.state !== right.state) return left.state === 'DATING' ? -1 : 1;
        return (right.ended_at ?? right.started_at ?? 0) - (left.ended_at ?? left.started_at ?? 0);
      }) ?? []
  ), [selectedAgentId, snapshot?.romantic_relationships]);
  const selectedInteraction = useMemo(
    () => snapshot?.active_social_interactions.find(
      (interaction) => interaction.id === selectedAgent?.social_interaction_id,
    ) ?? null,
    [selectedAgent?.social_interaction_id, snapshot?.active_social_interactions],
  );
  const activeDatingCount = useMemo(() => (
    snapshot?.romantic_relationships.filter((relationship) => relationship.state === 'DATING').length ?? 0
  ), [snapshot?.romantic_relationships]);
  const ambient = ambientPresentation(snapshot?.time ?? { day: 1, hour: 12, minute: 0 });
  const activeMoment = director.current;
  const activeSourceEvent = activeMoment
    ? snapshot?.events.find((event) => event.id === activeMoment.eventId) ?? null
    : null;
  const activeEventCard = activeSourceEvent ? importantEventCard(activeSourceEvent, true) : null;
  const captureBufferSeconds = captureBufferDurationMs(capture) / 1_000;

  const agentName = (agentId: string) => (
    snapshot?.agents.find((agent) => agent.id === agentId)?.name ?? agentId
  );
  const locationName = (locationId: string | null) => (
    locationId
      ? snapshot?.locations.find((location) => location.id === locationId)?.name ?? locationId
      : '—'
  );

  useEffect(() => {
    if (!selectedAgentId && snapshot?.agents[0]) setSelectedAgentId(snapshot.agents[0].id);
  }, [selectedAgentId, snapshot]);

  useEffect(() => {
    const controller = new RollingCaptureController(setCapture);
    captureController.current = controller;
    return () => {
      controller.dispose();
      captureController.current = null;
    };
  }, []);

  useEffect(() => {
    captureController.current?.attachCanvas(captureCanvas);
  }, [captureCanvas]);

  useEffect(() => {
    if (!snapshot) return;
    if (!eventsInitialized.current) {
      for (const scored of snapshot.scored_events) seenScoredEventIds.current.add(scored.event_id);
      eventsInitialized.current = true;
      return;
    }
    const sourceEvents = new Map(snapshot.events.map((event) => [event.id, event]));
    const threads = new Map(snapshot.story_threads.map((thread) => [thread.id, thread]));
    const newScores = snapshot.scored_events
      .filter((scored) => !seenScoredEventIds.current.has(scored.event_id))
      .sort((left, right) => left.event_sequence - right.event_sequence);
    for (const scored of newScores) seenScoredEventIds.current.add(scored.event_id);
    if (newScores.length > 0) {
      const inputs = newScores.map((scoredEvent) => ({
        scoredEvent,
        sourceEvent: sourceEvents.get(scoredEvent.event_id) ?? null,
        storyThread: scoredEvent.story_thread_id
          ? threads.get(scoredEvent.story_thread_id) ?? null
          : null,
      }));
      setDirector((current) => ingestDirectorEvents(current, inputs, Date.now()));
    }
    if (seenScoredEventIds.current.size > 1_000) {
      seenScoredEventIds.current = new Set(snapshot.scored_events.map((scored) => scored.event_id));
    }
  }, [snapshot]);

  useEffect(() => {
    const nowMs = Date.now();
    const wakeAt = nextDirectorWakeAt(director, nowMs);
    if (wakeAt === null) return;
    const timer = window.setTimeout(() => {
      setDirector((current) => advanceDirector(current, Date.now()));
    }, Math.max(0, wakeAt - nowMs));
    return () => window.clearTimeout(timer);
  }, [director]);

  useEffect(() => {
    if (!activeMoment || lastCaptureMomentEventId.current === activeMoment.eventId) return;
    lastCaptureMomentEventId.current = activeMoment.eventId;
    const scoredEvent = snapshot?.scored_events.find((scored) => scored.event_id === activeMoment.eventId);
    if (scoredEvent) captureController.current?.triggerMoment(activeMoment, scoredEvent);
  }, [activeMoment, snapshot?.scored_events]);

  const handleCanvasReady = useCallback((canvas: HTMLCanvasElement | null) => {
    setCaptureCanvas(canvas);
  }, []);
  const handleCommunicationChange = useCallback((diagnostics: VisualCommunicationDiagnostics) => {
    setVisualCommunication(diagnostics);
  }, []);
  const handleFocusRegion = useCallback((region: AuthoritativeFocusRegion) => {
    setFocusRegion(region);
    captureController.current?.recordFocusRegion(region);
  }, []);

  const selectAgent = (agent: AgentState) => setSelectedAgentId(agent.id);
  const handleManualCameraInput = (reason: ManualOverrideReason) => {
    setDirector((current) => applyManualDirectorOverride(current, Date.now(), reason));
  };

  const friendNames = selectedRelationships
    .filter((relationship) => relationship.state === 'FRIEND')
    .map((relationship) => agentName(
      relationship.agent_a === selectedAgentId ? relationship.agent_b : relationship.agent_a,
    ));
  const rivalNames = selectedRelationships
    .filter((relationship) => relationship.state === 'RIVAL')
    .map((relationship) => agentName(
      relationship.agent_a === selectedAgentId ? relationship.agent_b : relationship.agent_a,
    ));
  const activeDating = selectedRomanticRelationships.find((relationship) => relationship.state === 'DATING');
  const datingPartnerName = activeDating && selectedAgent
    ? agentName(activeDating.agent_a === selectedAgent.id ? activeDating.agent_b : activeDating.agent_a)
    : null;
  const visibleEvents = mode === 'debug'
    ? snapshot?.events.slice(0, 10) ?? []
    : snapshot?.events.filter(isSpectatorEvent).slice(0, 6) ?? [];

  return (
    <main className={`app-shell mode-${mode}`} data-interface-mode={mode}>
      <header className="topbar">
        <div className="brand-block">
          <div className="brand-mark" aria-hidden="true"><span /><span /><span /></div>
          <div><p className="eyebrow">Simulação social persistente</p><h1>AI Aquarium</h1></div>
        </div>
        <div className="clock-block" aria-live="polite">
          <span className="day-label">Dia {snapshot?.time.day ?? '—'}</span>
          <strong>{snapshot ? formatTime(snapshot.time) : '--:--'}</strong>
          <span className="speed-label">5 min / segundo</span>
        </div>
        <div className="header-actions">
          {capture.enabled && (
            <div className="capture-live-pill" aria-label="Captura de vídeo ligada">
              <span />Capture
            </div>
          )}
          <div className="mode-switch" role="group" aria-label="Modo da interface">
            <button
              type="button"
              className={mode === 'spectator' ? 'active' : ''}
              aria-pressed={mode === 'spectator'}
              onClick={() => setMode('spectator')}
            >Assistir</button>
            <button
              type="button"
              className={mode === 'debug' ? 'active' : ''}
              aria-pressed={mode === 'debug'}
              onClick={() => setMode('debug')}
            >Debug</button>
          </div>
          <div className={`connection-pill ${status}`}>
            <span className="connection-dot" />{statusLabels[status]}
          </div>
        </div>
      </header>

      <section className="workspace">
        <div className="world-panel">
          <div className="panel-heading">
            <div><p className="eyebrow">Uma pequena cidade, dez histórias em movimento</p><h2>Vila Coral</h2></div>
            <div className="population"><strong>{snapshot?.agents.length ?? 10}</strong> moradores</div>
          </div>
          <div className="map-frame">
            {snapshot ? (
              <AquariumCanvas
                snapshot={snapshot}
                selectedAgentId={selectedAgentId}
                onSelectAgent={selectAgent}
                mode={mode}
                directedMoment={activeMoment}
                directorEnabled={director.enabled}
                overviewReturnCount={director.overviewReturnCount}
                onManualCameraInput={handleManualCameraInput}
                onCanvasReady={handleCanvasReady}
                onCommunicationChange={handleCommunicationChange}
                onFocusRegion={handleFocusRegion}
                focusRegion={focusRegion}
              />
            ) : (
              <div className="world-loading">
                <div className="ripple" /><strong>Procurando a cidade…</strong>
                <span>Inicie o backend em 127.0.0.1:8000</span>
              </div>
            )}
            {snapshot && (
              <div className="world-hud" aria-label="Resumo da cidade">
                <strong>Dia {snapshot.time.day} · {formatTime(snapshot.time)}</strong>
                <span>{snapshot.agents.length} habitantes</span>
                <span>{activeDatingCount} {activeDatingCount === 1 ? 'relacionamento' : 'relacionamentos'}</span>
                <em>{ambient.label}</em>
              </div>
            )}
            <div
              className={`daylight-overlay phase-${ambient.phase}`}
              style={{ backgroundColor: ambient.color, opacity: ambient.opacity }}
              aria-hidden="true"
            />
            {activeEventCard && (
              <div
                className={`important-event-card tone-${activeEventCard.tone} level-${activeMoment?.presentationLevel.toLowerCase()}`}
                role="status"
                aria-live="polite"
              >
                <span aria-hidden="true">{activeEventCard.icon}</span>
                <p>
                  <small>{activeMoment?.presentationLevel === 'HIGHLIGHT' ? 'Destaque do Director' : 'Aconteceu agora'}</small>
                  <strong>{activeEventCard.title}</strong>
                </p>
              </div>
            )}
            <label className="autofocus-toggle">
              <input
                type="checkbox"
                checked={director.enabled}
                onChange={(event) => setDirector((current) => setDirectorEnabled(current, event.target.checked))}
              />
              <span>Director: {director.enabled ? 'ligado' : 'desligado'}</span>
            </label>
            <div className="map-legend">
              <span><i className="legend-home" /> Casas</span>
              <span><i className="legend-service" /> Trabalho & comércio</span>
              <span><i className="legend-park" /> Praça</span>
            </div>
          </div>
        </div>

        <aside className="sidebar">
          <section className="resident-card">
            <div className="section-title">
              <div><p className="eyebrow">Em foco</p><h2>{mode === 'spectator' ? 'Quem estamos vendo' : 'Painel técnico'}</h2></div>
              <span className="mini-badge">{mode === 'spectator' ? 'Spectator' : 'Debug'}</span>
            </div>
            {selectedAgent ? (
              mode === 'spectator' ? (
                <SpectatorResidentPanel
                  agent={selectedAgent}
                  seed={snapshot?.seed ?? 0}
                  homeName={selectedHome?.name ?? selectedAgent.home_id}
                  friendNames={friendNames}
                  rivalNames={rivalNames}
                  partnerName={datingPartnerName}
                />
              ) : (
              <div className="resident-details">
                <div className="resident-identity">
                  <ResidentAvatar agent={selectedAgent} seed={snapshot?.seed ?? 0} />
                  <div><h3>{selectedAgent.name}</h3><p>{selectedAgent.age} anos</p></div>
                </div>
                <div className="activity-box">
                  <div className="action-heading">
                    <span>Ação atual</span>
                    <em>{actionStatusLabels[selectedAgent.action_status]}</em>
                  </div>
                  <strong>{actionLabels[selectedAgent.current_action]}</strong>
                  <p>{selectedAgent.activity}</p>
                  {selectedDestination && <small>Destino · {selectedDestination.name}</small>}
                  {selectedAgent.social_partner_id && (
                    <small>
                      Com {agentName(selectedAgent.social_partner_id)} · {selectedInteraction?.phase === 'CONVERSING' ? 'em conversa' : 'aproximando-se'}
                    </small>
                  )}
                  {selectedAgent.action_duration_minutes !== null && (
                    <div className="action-progress">
                      <span style={{ width: `${Math.round(selectedAgent.action_progress * 100)}%` }} />
                    </div>
                  )}
                </div>
                <div className="needs-grid" aria-label="Necessidades do morador">
                  <NeedMeter
                    label="Fome"
                    value={selectedAgent.hunger}
                    kind="hunger"
                    trend={selectedAgent.current_action === 'EAT' ? '↓ recuperando' : '↑ aumentando'}
                  />
                  <NeedMeter
                    label="Energia"
                    value={selectedAgent.energy}
                    kind="energy"
                    trend={
                      selectedAgent.current_action === 'REST' || selectedAgent.current_action === 'SLEEP'
                        ? '↑ recuperando'
                        : '↓ diminuindo'
                    }
                  />
                </div>
                <MoodPanel agent={selectedAgent} />
                <GoalPanel agent={selectedAgent} time={snapshot?.time} />
                <div className="economy-box" aria-label="Economia pessoal do morador">
                  <span>Saldo <strong>{formatMoney(selectedAgent.money_cents)}</strong></span>
                  <span>Renda <strong>{formatMoney(selectedAgent.total_income_cents)}</strong></span>
                  <span>Despesas <strong>{formatMoney(selectedAgent.total_expense_cents)}</strong></span>
                  <span>Reserva <strong>{selectedAgent.financial_reserve_days.toFixed(1).replace('.', ',')} dias</strong></span>
                  <span>Moradia <strong>{selectedHome?.name ?? selectedAgent.home_id}</strong></span>
                  <span>Custo moradia <strong>{formatMoney(selectedAgent.housing_cost_cents)}/{selectedAgent.recurring_expense_period_days} dias</strong></span>
                  <span>Conforto <strong>{selectedAgent.housing_comfort.toFixed(0)}/100</strong></span>
                  <span>Custo periódico <strong>{formatMoney(selectedAgent.recurring_expense_cents)}/{selectedAgent.recurring_expense_period_days} dias</strong></span>
                  <span className="economy-wide">
                    Avaliação residencial
                    <strong>
                      {selectedAgent.last_housing_evaluation
                        ? `${housingDecisionLabels[selectedAgent.last_housing_evaluation.decision]} · ${selectedAgent.last_housing_evaluation.reason_codes.slice(0, 2).map((reason) => housingReasonLabels[reason] ?? reason).join(' · ')}`
                        : 'Aguardando histórico financeiro'}
                    </strong>
                    {selectedAgent.last_housing_evaluation && (
                      <small>
                        cobertura projetada {selectedAgent.last_housing_evaluation.projected_coverage_ratio.toFixed(2).replace('.', ',')}× · despesas {formatSignedMoney(selectedAgent.last_housing_evaluation.expected_expense_change_cents)}
                      </small>
                    )}
                  </span>
                  <span className="economy-wide">
                    Última mudança
                    <strong>
                      {selectedAgent.last_home_change
                        ? `${formatSocialTimestamp(selectedAgent.last_home_change.evaluated_at)} · ${locationName(selectedAgent.last_home_change.current_home_id)} → ${locationName(selectedAgent.last_home_change.candidate_home_id)}`
                        : 'Nenhuma até agora'}
                    </strong>
                    <small>{selectedAgent.home_change_count} {selectedAgent.home_change_count === 1 ? 'mudança registrada' : 'mudanças registradas'}</small>
                  </span>
                </div>
                <div className="resource-row" aria-label="Recursos do morador">
                  <span>Comida <strong>{selectedAgent.food_units} {selectedAgent.food_units === 1 ? 'unidade' : 'unidades'}</strong></span>
                  <span>Patrimônio líquido <strong>{formatMoney(selectedAgent.net_worth_cents)}</strong></span>
                </div>
                <div className="employment-box" aria-label="Emprego do morador">
                  <span>Profissão <strong>{selectedAgent.profession}</strong></span>
                  <span>
                    Trabalho
                    <strong>{selectedWorkplace?.name ?? selectedAgent.workplace_id}</strong>
                    {selectedWorkplace && <small>{locationCategoryLabels[selectedWorkplace.category]}</small>}
                  </span>
                  <span>Horário <strong>{formatMinuteOfDay(selectedAgent.work_start_minute)}–{formatMinuteOfDay(selectedAgent.work_end_minute)}</strong></span>
                  <span>Salário <strong>{formatMoney(selectedAgent.salary_cents)}/jornada</strong></span>
                </div>
                <div className="personality-box" aria-label="Personalidade do morador">
                  <div className="personality-heading">
                    <span>Personalidade</span><small>perfil persistente</small>
                  </div>
                  {selectedAgent.personality ? (
                    <div className="personality-grid">
                      {(Object.entries(selectedAgent.personality) as [PersonalityTrait, number][]).map(([trait, value]) => (
                        <div className="trait-item" key={trait}>
                          <span>{personalityLabels[trait]}</span>
                          <div><i style={{ width: `${value}%` }} /></div>
                          <strong>{value}</strong>
                        </div>
                      ))}
                    </div>
                  ) : <p>Perfil aguardando sincronização.</p>}
                </div>
                <div className="social-box" aria-label="Relações sociais do morador">
                  <div className="social-heading">
                    <span>Convívio</span><small>afinidade simétrica</small>
                  </div>
                  {selectedRelationships.length > 0 ? (
                    <div className="relationship-list">
                      {selectedRelationships.map((relationship) => {
                        const otherId = relationship.agent_a === selectedAgent.id
                          ? relationship.agent_b
                          : relationship.agent_a;
                        return (
                          <div className="relationship-item" key={`${relationship.agent_a}-${relationship.agent_b}`}>
                            <span className="relationship-name">
                              {agentName(otherId)}
                              <b className={`relationship-state state-${relationship.state.toLowerCase()}`}>
                                {relationshipStateLabels[relationship.state]}
                              </b>
                            </span>
                            <i className={relationship.affinity > 0 ? 'positive' : relationship.affinity < 0 ? 'negative' : ''}>
                              {relationship.affinity > 0 ? '+' : ''}{relationship.affinity.toFixed(1).replace('.', ',')}
                            </i>
                            <small>
                              {relationship.interaction_count} {relationship.interaction_count === 1 ? 'conversa' : 'conversas'}
                              <em>{formatSocialTimestamp(relationship.last_interaction_at)}</em>
                            </small>
                          </div>
                        );
                      })}
                    </div>
                  ) : <p>Nenhuma conversa registrada ainda.</p>}
                  {selectedAgent.social_memories.length > 0 && (
                    <div className="memory-list">
                      <strong>Memórias recentes</strong>
                      {[...selectedAgent.social_memories]
                        .sort((left, right) => right.world_timestamp - left.world_timestamp)
                        .slice(0, 4)
                        .map((memory) => (
                          <span key={memory.id}>
                            {agentName(memory.other_agent_id)}
                            {memory.event_type === 'CONVERSATION' ? (
                              <em className={memory.affinity_delta >= 0 ? 'positive' : 'negative'}>
                                {memory.affinity_delta >= 0 ? '+' : ''}{memory.affinity_delta.toFixed(1).replace('.', ',')}
                              </em>
                            ) : (
                              <em className="memory-event">
                                {memory.event_type === 'ROMANTIC_RELATIONSHIP_STARTED' ? 'Início' : 'Término'}
                              </em>
                            )}
                          </span>
                        ))}
                    </div>
                  )}
                </div>
                <div className="dating-box" aria-label="Relacionamento romântico formal do morador">
                  <div className="social-heading">
                    <span>Relacionamento</span><small>estado simétrico · estabilidade</small>
                  </div>
                  {selectedRomanticRelationships[0]?.state === 'DATING' ? (() => {
                    const relationship = selectedRomanticRelationships[0];
                    const partnerId = relationship.agent_a === selectedAgent.id
                      ? relationship.agent_b
                      : relationship.agent_a;
                    return (
                      <div className="dating-status dating-active">
                        <span>Namorando {agentName(partnerId)}</span>
                        <strong>{relationship.stability.toFixed(0)}/100</strong>
                        <small>
                          desde {formatSocialTimestamp(relationship.started_at)}
                          <em>qualidade recente {relationship.last_quality_target.toFixed(0)}</em>
                        </small>
                      </div>
                    );
                  })() : selectedRomanticRelationships[0]?.ended_at ? (() => {
                    const relationship = selectedRomanticRelationships[0];
                    const formerPartnerId = relationship.agent_a === selectedAgent.id
                      ? relationship.agent_b
                      : relationship.agent_a;
                    return (
                      <div className="dating-status">
                        <span>Último relacionamento com {agentName(formerPartnerId)}</span>
                        <strong>Encerrado</strong>
                        <small>
                          {formatSocialTimestamp(relationship.ended_at)}
                          <em>atrações preservadas</em>
                        </small>
                      </div>
                    );
                  })() : <p>Nenhum relacionamento formal até agora.</p>}
                </div>
                <div className="romance-box" aria-label="Interesse romântico direcional do morador">
                  <div className="social-heading">
                    <span>Interesse romântico</span><small>atração direcional · debug</small>
                  </div>
                  {selectedRomanticInterests.length > 0 ? (
                    <div className="relationship-list">
                      {selectedRomanticInterests.map((interest) => {
                        const reciprocal = snapshot?.romantic_interests.find((candidate) => (
                          candidate.source_agent_id === interest.target_agent_id
                          && candidate.target_agent_id === selectedAgent.id
                        ));
                        const mutual = interest.state === 'INTERESTED' && reciprocal?.state === 'INTERESTED';
                        return (
                          <div className="relationship-item" key={`${interest.source_agent_id}-${interest.target_agent_id}`}>
                            <span className="relationship-name">
                              {selectedAgent.name} → {agentName(interest.target_agent_id)}
                              <b className={`romantic-state romantic-${interest.state.toLowerCase()}`}>
                                {interest.state === 'INTERESTED' ? 'Com interesse' : 'Nenhum'}
                              </b>
                            </span>
                            <i className={interest.state === 'INTERESTED' ? 'positive' : ''}>
                              {interest.attraction.toFixed(0)}
                            </i>
                            <small>
                              compatibilidade {(interest.last_compatibility * 100).toFixed(0)}%
                              <em>{mutual ? 'Interesse mútuo' : 'Sem reciprocidade confirmada'}</em>
                            </small>
                          </div>
                        );
                      })}
                    </div>
                  ) : <p>Ainda não há histórico suficiente de convivência.</p>}
                </div>
                <div className="decision-panel" aria-label="Avaliação da Utility AI">
                  <div className="decision-title">
                    <div><span>Utility AI</span><strong>Como a ação foi escolhida</strong></div>
                    <em>{selectedAgent.last_decision ? 'última avaliação' : 'aguardando'}</em>
                  </div>
                  {selectedAgent.last_decision ? (
                    <div className="decision-list">
                      {[...selectedAgent.last_decision.actions]
                        .sort((left, right) => {
                          if (left.available !== right.available) return left.available ? -1 : 1;
                          return (right.score ?? -1) - (left.score ?? -1);
                        })
                        .map((candidate) => {
                          const chosen = candidate.action === selectedAgent.last_decision?.chosen_action;
                          const baseScore = candidate.base_score ?? candidate.score;
                          const personalityAdjustment = candidate.personality_adjustment ?? 0;
                          const personalityModifiers = candidate.personality_modifiers ?? [];
                          const personalityScale = candidate.personality_scale ?? 1;
                          const moodAdjustment = candidate.mood_adjustment ?? 0;
                          const moodScale = candidate.mood_scale ?? 1;
                          const goalAdjustment = candidate.goal_adjustment ?? 0;
                          const goalScale = candidate.goal_scale ?? 1;
                          return (
                            <article
                              className={`decision-item${chosen ? ' chosen' : ''}${candidate.available ? '' : ' unavailable'}`}
                              key={candidate.action}
                            >
                              <div className="decision-candidate">
                                <strong>{actionLabels[candidate.action]}</strong>
                                <span>
                                  {chosen ? 'escolhida · ' : ''}
                                  {candidate.score === null ? 'indisponível' : `${Math.round(candidate.score * 100)}%`}
                                </span>
                              </div>
                              {candidate.target_agent_id && (
                                <small className="decision-target">Com {agentName(candidate.target_agent_id)}</small>
                              )}
                              {candidate.score !== null && (
                                <div className="decision-score"><span style={{ width: `${candidate.score * 100}%` }} /></div>
                              )}
                              {baseScore !== null && candidate.score !== null && (
                                <div className="decision-breakdown">
                                  <span>Base {Math.round(baseScore * 100)}%</span>
                                  <span className={personalityAdjustment >= 0 ? 'positive' : 'negative'}>
                                    Personalidade {formatSignedPercent(personalityAdjustment)}
                                  </span>
                                  <span className={moodAdjustment >= 0 ? 'positive' : 'negative'}>
                                    Humor {formatSignedPercent(moodAdjustment)}
                                  </span>
                                  <span className={goalAdjustment >= 0 ? 'positive' : 'negative'}>
                                    Objetivo {formatSignedPercent(goalAdjustment)}
                                  </span>
                                  <strong>Final {Math.round(candidate.score * 100)}%</strong>
                                </div>
                              )}
                              {personalityModifiers.length > 0 && (
                                <div className="modifier-list">
                                  {personalityModifiers.map((modifier, index) => (
                                    <span key={`${modifier.trait}-${index}`}>
                                      {personalityLabels[modifier.trait]} {formatSignedPercent(modifier.effect)}
                                    </span>
                                  ))}
                                </div>
                              )}
                              {candidate.available && personalityScale < 1 && (
                                <small className="survival-note">
                                  Influência reduzida pelas necessidades urgentes ({Math.round(personalityScale * 100)}%)
                                </small>
                              )}
                              {candidate.available && moodAdjustment !== 0 && moodScale < 1 && (
                                <small className="survival-note">
                                  Efeito do humor reduzido pelas necessidades urgentes ({Math.round(moodScale * 100)}%)
                                </small>
                              )}
                              {candidate.available && goalAdjustment !== 0 && goalScale < 1 && (
                                <small className="survival-note">
                                  Efeito do objetivo reduzido pelas necessidades urgentes ({Math.round(goalScale * 100)}%)
                                </small>
                              )}
                              <small>
                                {candidate.unavailable_reason
                                  ? unavailableReasonLabels[candidate.unavailable_reason]
                                  : candidate.considerations
                                    .map((item) => `${considerationLabels[item.name] ?? item.name} ${Math.round(item.score * 100)}%`)
                                    .join(' · ')}
                              </small>
                            </article>
                          );
                        })}
                    </div>
                  ) : <p>A primeira avaliação aparecerá quando o agente estiver livre.</p>}
                </div>
                <div className="coordinate-row">
                  <span>posição x <strong>{Math.round(selectedAgent.x)}</strong></span>
                  <span>posição y <strong>{Math.round(selectedAgent.y)}</strong></span>
                </div>
              </div>
              )
            ) : <p className="empty-copy">Clique em um morador no mapa.</p>}
          </section>

          {mode === 'debug' && <OperationalPanel />}
          {mode === 'debug' && (
            <section className="director-debug-card" aria-label="Diagnóstico do Director">
              <div className="section-title">
                <div><p className="eyebrow">Apresentação automática</p><h2>Director</h2></div>
                <span className={`mini-badge director-${director.enabled ? 'on' : 'off'}`}>
                  {director.enabled ? 'ON' : 'OFF'}
                </span>
              </div>
              <div className="director-current">
                <span>Momento atual</span>
                {director.current ? (
                  <>
                    <strong>{director.current.eventType}</strong>
                    <small>
                      score {director.current.score.toFixed(2)} · {director.current.presentationLevel}
                    </small>
                    <small>thread {director.current.storyThreadId ?? '—'}</small>
                    <small>{director.current.decisionReasons.map(directorReasonLabel).join(' · ')}</small>
                  </>
                ) : <strong>Rotina em visão livre</strong>}
              </div>
              <div className="director-metrics">
                <span>Fila <strong>{director.queue.length}/4</strong></span>
                <span>Recebidos <strong>{director.metrics.received}</strong></span>
                <span>Ignorados <strong>{director.metrics.ignored}</strong></span>
                <span>Card/Foco/Destaque <strong>{director.metrics.cards}/{director.metrics.focuses}/{director.metrics.highlights}</strong></span>
                <span>Preempções <strong>{director.metrics.preemptions}</strong></span>
                <span>Extensões <strong>{director.metrics.sameThreadExtensions}</strong></span>
                <span>Duração média <strong>{(averageDirectorDurationMs(director.metrics) / 1_000).toFixed(1)}s</strong></span>
              </div>
              {director.manualOverrideUntilMs > 0 && (
                <p className="director-override">Controle manual ativo · {director.lastManualOverrideReason}</p>
              )}
              <div className="director-history">
                {director.history.slice(0, 5).map((moment) => (
                  <span key={moment.eventId}>
                    <b>{moment.presentationLevel}</b> {moment.eventType} · {moment.score.toFixed(1)}
                  </span>
                ))}
              </div>
            </section>
          )}

          {mode === 'debug' && (
            <section className="director-debug-card communication-debug-card" aria-label="Diagnóstico da comunicação visual">
              <div className="section-title">
                <div><p className="eyebrow">Canvas Phaser</p><h2>Comunicação visual</h2></div>
                <span className="mini-badge">{visualCommunication.active.length} ativas</span>
              </div>
              <div className="director-metrics">
                <span>Apresentadas <strong>{visualCommunication.presented}</strong></span>
                <span>Descartadas <strong>{visualCommunication.droppedByLimit}</strong></span>
                <span>Substituídas <strong>{visualCommunication.replacedByPriority}</strong></span>
              </div>
              <div className="director-history">
                {visualCommunication.active.map((item) => (
                  <span key={item.id} title={item.reason}>
                    <b>{item.kind}</b> {item.templateId} · p{item.priority} · {item.durationMs}ms
                  </span>
                ))}
                {visualCommunication.active.length === 0 && <span>Nenhuma comunicação temporária ativa.</span>}
              </div>
            </section>
          )}

          {mode === 'debug' && (
            <section className="capture-debug-card" aria-label="Diagnóstico da captura">
              <div className="section-title">
                <div><p className="eyebrow">Rolling Buffer V1</p><h2>Capture</h2></div>
                <span className={`mini-badge capture-${capture.enabled ? 'on' : 'off'}`}>
                  {capture.enabled ? 'ON' : 'OFF'}
                </span>
              </div>
              <label className="capture-switch">
                <input
                  type="checkbox"
                  checked={capture.enabled}
                  onChange={(event) => captureController.current?.setEnabled(event.target.checked)}
                />
                <span>Captura local {capture.enabled ? 'ligada' : 'desligada'}</span>
              </label>
              <div className="director-metrics capture-metrics">
                <span>Buffer <strong>{captureBufferSeconds.toFixed(1)}s</strong></span>
                <span>Gravação <strong>{capture.recordingActive ? 'ativa' : 'parada'}</strong></span>
                <span>Chunks <strong>{capture.buffer.length}</strong></span>
                <span>Memória <strong>{(capture.bufferBytes / (1024 * 1024)).toFixed(2)} MB</strong></span>
                <span>Sessão <strong>{capture.activeSession?.id.slice(0, 8) ?? capture.pendingUpload?.status ?? '—'}</strong></span>
                <span>Clipes brutos <strong>{capture.rawClipCount}</strong></span>
                <span>Último clipe <strong>{capture.lastClip?.video_filename ?? '—'}</strong></span>
                <span>Formato <strong>{capture.mimeType ?? 'aguardando'}</strong></span>
                <span>Região focal <strong>{focusRegion ? `${focusRegion.sample_count} amostras` : '—'}</strong></span>
                <span>Crop seguro <strong>{focusRegion ? (focusRegion.crop_eligible ? 'sim' : 'fallback') : '—'}</strong></span>
              </div>
              {focusRegion && (
                <p className="capture-session-copy">
                  {focusRegion.event_id} · {focusRegion.participant_ids.join(', ')} · normalizado
                  {' '}{focusRegion.normalized_bounds.x.toFixed(3)}, {focusRegion.normalized_bounds.y.toFixed(3)}
                  {' '}{focusRegion.normalized_bounds.width.toFixed(3)}×{focusRegion.normalized_bounds.height.toFixed(3)}
                  {' · '}{focusRegion.eligibility_reason}
                </p>
              )}
              {capture.activeSession && (
                <p className="capture-session-copy">
                  {capture.activeSession.primaryTrigger.eventType} · {capture.activeSession.primaryTrigger.directedMomentLevel}
                  {' · '}{capture.activeSession.secondaryTriggers.length} gatilho(s) secundário(s)
                </p>
              )}
              {capture.error && <p className="capture-error">Capture: {capture.error}</p>}
              <div className="capture-actions">
                <button
                  type="button"
                  disabled={!capture.enabled || !capture.recordingActive}
                  onClick={() => captureController.current?.triggerManual(
                    snapshot ? worldTotalMinutes(snapshot.time) : 0,
                  )}
                >Test Capture</button>
                {capture.retryAvailable && (
                  <button type="button" onClick={() => captureController.current?.retryLastUpload()}>
                    Repetir upload
                  </button>
                )}
              </div>
              <small className="capture-boundary">
                Somente canvas Phaser: mundo, moradores, câmera e efeitos. HUD, cards e painéis DOM ficam fora.
              </small>
            </section>
          )}

          <section className="event-card">
            <div className="section-title">
              <div>
                <p className="eyebrow">{mode === 'spectator' ? 'O que importa agora' : 'Registro vivo completo'}</p>
                <h2>Acontecimentos</h2>
              </div>
              <span className="pulse-icon" aria-hidden="true" />
            </div>
            <div className="event-feed">
              {visibleEvents.map((event) => {
                const category = eventCategory(event.type);
                return (
                  <article
                    className={`event-item event-${category}${event.importance >= 70 ? ' event-important' : ''}`}
                    key={event.id}
                  >
                    <time>{formatTime(event.world_time)}</time>
                    <div>
                      <span className="event-kind">{eventCategoryLabels[category]}</span>
                      <p>{describeEvent(event)}</p>
                    </div>
                  </article>
                );
              })}
              {visibleEvents.length === 0 && (
                <p className="empty-copy">
                  {mode === 'spectator'
                    ? 'A cidade está seguindo sua rotina. Eventos marcantes aparecerão aqui.'
                    : 'Os primeiros eventos aparecerão aqui.'}
                </p>
              )}
            </div>
          </section>
        </aside>
      </section>

      <footer><span>Seed {snapshot?.seed ?? '—'}</span><span>Backend autoritativo · SQLite · WebSocket</span></footer>
    </main>
  );
}
