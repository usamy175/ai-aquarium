from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from ai_aquarium.capture import CaptureTriggerMetadata
from ai_aquarium.domain import EventType, StoryCategory

DEFAULT_SHORT_LOCALE = "pt-BR"


@dataclass(frozen=True)
class EditorialTemplateSet:
    hooks: tuple[str, ...]
    title: str
    reinforcement: str
    description: str


@dataclass(frozen=True)
class RenderedEditorialTemplate:
    hook: str
    short_title: str
    reinforcement: str
    description_stub: str
    variant: int


PT_BR_EVENT_TEMPLATES: Mapping[str, EditorialTemplateSet] = {
    EventType.ROMANTIC_INTEREST_FORMED.value: EditorialTemplateSet(
        hooks=(
            "{first} percebeu um novo interesse por {second}",
            "Um novo interesse surgiu entre {people}",
            "{first} passou a demonstrar interesse por {second}",
        ),
        title="Um novo interesse entre {people}",
        reinforcement="NOVO INTERESSE",
        description="{first} demonstrou interesse por {second} no {time} da simulação.",
    ),
    EventType.ROMANTIC_INTEREST_ENDED.value: EditorialTemplateSet(
        hooks=(
            "O interesse de {first} por {second} terminou",
            "{first} deixou de demonstrar interesse por {second}",
            "A história entre {people} mudou de direção",
        ),
        title="Um interesse chegou ao fim",
        reinforcement="INTERESSE ENCERRADO",
        description="O interesse de {first} por {second} terminou no {time} da simulação.",
    ),
    EventType.MUTUAL_ROMANTIC_INTEREST_FORMED.value: EditorialTemplateSet(
        hooks=(
            "{people}: o interesse agora é mútuo",
            "Os dois lados confirmaram o mesmo interesse",
            "{people} passaram a se interessar um pelo outro",
            "O interesse entre {people} virou recíproco",
        ),
        title="Interesse mútuo entre {people}",
        reinforcement="AGORA É MÚTUO",
        description="{people} desenvolveram interesse mútuo no {time} da simulação.",
    ),
    EventType.MUTUAL_ROMANTIC_INTEREST_ENDED.value: EditorialTemplateSet(
        hooks=(
            "O interesse entre {people} deixou de ser mútuo",
            "A reciprocidade entre {people} terminou",
            "{people} já não compartilham o mesmo interesse",
        ),
        title="Um interesse mútuo terminou",
        reinforcement="NÃO É MAIS MÚTUO",
        description="O interesse entre {people} deixou de ser mútuo no {time} da simulação.",
    ),
    EventType.ROMANTIC_RELATIONSHIP_STARTED.value: EditorialTemplateSet(
        hooks=(
            "{people} decidiram começar um namoro",
            "Uma nova relação começou entre {people}",
            "{people} agora estão namorando",
            "{people} deram início a um relacionamento",
        ),
        title="{people} começaram a namorar",
        reinforcement="AGORA ESTÃO NAMORANDO",
        description="{people} iniciaram um relacionamento no {time} da simulação.",
    ),
    EventType.ROMANTIC_RELATIONSHIP_ENDED.value: EditorialTemplateSet(
        hooks=(
            "{people} encerraram o namoro",
            "O relacionamento entre {people} chegou ao fim",
            "{people} decidiram seguir separados",
        ),
        title="O relacionamento de {people} terminou",
        reinforcement="RELACIONAMENTO ENCERRADO",
        description="{people} encerraram o relacionamento no {time} da simulação.",
    ),
    EventType.FRIENDSHIP_FORMED.value: EditorialTemplateSet(
        hooks=(
            "{people} construíram uma amizade",
            "Uma nova amizade surgiu entre {people}",
            "{people} deixaram de ser apenas conhecidos",
            "Uma amizade foi confirmada entre {people}",
        ),
        title="Nova amizade: {people}",
        reinforcement="AGORA SÃO AMIGOS",
        description="{people} formaram uma amizade no {time} da simulação.",
    ),
    EventType.FRIENDSHIP_ENDED.value: EditorialTemplateSet(
        hooks=(
            "A amizade entre {people} chegou ao fim",
            "{people} já não são amigos",
            "A relação entre {people} mudou",
        ),
        title="Uma amizade terminou",
        reinforcement="AMIZADE ENCERRADA",
        description="A amizade entre {people} terminou no {time} da simulação.",
    ),
    EventType.RIVALRY_FORMED.value: EditorialTemplateSet(
        hooks=(
            "Uma rivalidade surgiu entre {people}",
            "A relação entre {people} virou rivalidade",
            "{people} agora são rivais",
        ),
        title="Nova rivalidade: {people}",
        reinforcement="AGORA SÃO RIVAIS",
        description="{people} formaram uma rivalidade no {time} da simulação.",
    ),
    EventType.RIVALRY_ENDED.value: EditorialTemplateSet(
        hooks=(
            "A rivalidade entre {people} terminou",
            "{people} deixaram a rivalidade para trás",
            "A tensão entre {people} diminuiu",
        ),
        title="Uma rivalidade chegou ao fim",
        reinforcement="RIVALIDADE ENCERRADA",
        description="A rivalidade entre {people} terminou no {time} da simulação.",
    ),
    EventType.HOME_CHANGED.value: EditorialTemplateSet(
        hooks=(
            "{first} mudou de casa",
            "Uma nova casa para {first}",
            "Agora {first} tem outra residência",
        ),
        title="{first} mudou de casa",
        reinforcement="MUDANÇA CONCLUÍDA",
        description="{first} mudou de residência no {time} da simulação.",
    ),
    EventType.RECURRING_EXPENSE_MISSED.value: EditorialTemplateSet(
        hooks=(
            "{first} não conseguiu pagar uma despesa",
            "Uma despesa ficou sem pagamento para {first}",
            "{first} não conseguiu cobrir uma despesa",
        ),
        title="Uma despesa não foi paga por {first}",
        reinforcement="DESPESA NÃO PAGA",
        description="{first} não conseguiu pagar uma despesa no {time} da simulação.",
    ),
    EventType.FINANCIAL_RESERVE_LOW.value: EditorialTemplateSet(
        hooks=(
            "A reserva financeira de {first} ficou baixa",
            "{first} entrou em alerta com a própria reserva",
            "O dinheiro guardado por {first} já não cobre muito tempo",
        ),
        title="Reserva baixa para {first}",
        reinforcement="RESERVA EM ALERTA",
        description="A reserva financeira de {first} ficou baixa no {time} da simulação.",
    ),
    EventType.GOAL_COMPLETED.value: EditorialTemplateSet(
        hooks=(
            "{first} conseguiu cumprir um objetivo",
            "Uma meta foi concluída por {first}",
            "{first} chegou ao fim de um objetivo pessoal",
        ),
        title="Objetivo concluído por {first}",
        reinforcement="OBJETIVO CONCLUÍDO",
        description="{first} concluiu um objetivo pessoal no {time} da simulação.",
    ),
    EventType.GOAL_ABANDONED.value: EditorialTemplateSet(
        hooks=(
            "{first} precisou abandonar um objetivo",
            "Uma meta de {first} ficou pelo caminho",
            "Um objetivo pessoal de {first} foi encerrado",
        ),
        title="Objetivo encerrado por {first}",
        reinforcement="OBJETIVO ABANDONADO",
        description="{first} abandonou um objetivo pessoal no {time} da simulação.",
    ),
    EventType.HUNGER_HIGH.value: EditorialTemplateSet(
        hooks=(
            "A fome de {first} chegou ao nível crítico",
            "{first} precisava encontrar comida",
            "A fome de {first} precisava de atenção",
        ),
        title="Fome crítica para {first}",
        reinforcement="FOME EM NÍVEL CRÍTICO",
        description="A fome de {first} atingiu o nível crítico no {time} da simulação.",
    ),
    EventType.ENERGY_LOW.value: EditorialTemplateSet(
        hooks=(
            "A energia de {first} ficou muito baixa",
            "{first} precisava descansar",
            "A energia de {first} precisava de atenção",
        ),
        title="Energia baixa para {first}",
        reinforcement="ENERGIA EM NÍVEL BAIXO",
        description="A energia de {first} ficou baixa no {time} da simulação.",
    ),
    "MANUAL_TEST": EditorialTemplateSet(
        hooks=(
            "Um teste visual dentro do AI Aquarium",
            "Como uma cena do Aquário vira vídeo vertical",
        ),
        title="Teste visual do AI Aquarium",
        reinforcement="MOMENTO DE TESTE",
        description="Registro manual usado para validar a fábrica de Shorts.",
    ),
}


PT_BR_CATEGORY_FALLBACKS: Mapping[str, EditorialTemplateSet] = {
    StoryCategory.ROMANCE.value: EditorialTemplateSet(
        hooks=("Uma mudança romântica envolveu {people}",),
        title="Uma mudança entre {people}",
        reinforcement="MUDANÇA NA RELAÇÃO",
        description="Uma mudança romântica envolveu {people} no {time} da simulação.",
    ),
    StoryCategory.SOCIAL.value: EditorialTemplateSet(
        hooks=("Um encontro mudou a relação entre {people}",),
        title="Um momento social entre {people}",
        reinforcement="A RELAÇÃO MUDOU",
        description="Uma mudança social envolveu {people} no {time} da simulação.",
    ),
    StoryCategory.HOUSING.value: EditorialTemplateSet(
        hooks=("Uma mudança de moradia envolveu {first}",),
        title="Mudança de moradia para {first}",
        reinforcement="MUDANÇA DE MORADIA",
        description="Uma mudança de moradia envolveu {first} no {time} da simulação.",
    ),
    StoryCategory.ECONOMY.value: EditorialTemplateSet(
        hooks=("Uma mudança financeira afetou {first}",),
        title="Mudança financeira para {first}",
        reinforcement="MUDANÇA FINANCEIRA",
        description="Uma mudança financeira afetou {first} no {time} da simulação.",
    ),
    StoryCategory.PERSONAL_GOAL.value: EditorialTemplateSet(
        hooks=("Um objetivo pessoal marcou o dia de {first}",),
        title="Objetivo pessoal de {first}",
        reinforcement="OBJETIVO ATUALIZADO",
        description="Um objetivo pessoal de {first} mudou no {time} da simulação.",
    ),
    StoryCategory.SURVIVAL.value: EditorialTemplateSet(
        hooks=("{first} precisou cuidar de uma necessidade urgente",),
        title="Uma necessidade urgente para {first}",
        reinforcement="NECESSIDADE URGENTE",
        description="Uma necessidade de {first} ficou urgente no {time} da simulação.",
    ),
    "manual_test": PT_BR_EVENT_TEMPLATES["MANUAL_TEST"],
}


TEMPLATE_CATALOG: Mapping[str, Mapping[str, EditorialTemplateSet]] = {
    DEFAULT_SHORT_LOCALE: PT_BR_EVENT_TEMPLATES,
}


def display_names(agent_ids: Sequence[str], agent_names: Mapping[str, str]) -> list[str]:
    result: list[str] = []
    for index, agent_id in enumerate(agent_ids, start=1):
        result.append(agent_names.get(agent_id, f"Morador {index}"))
    return result


def participant_phrase(names: Sequence[str]) -> str:
    if not names:
        return "um morador"
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} e {names[1]}"
    return f"{', '.join(names[:-1])} e {names[-1]}"


def _variant_index(identity: str, count: int) -> int:
    digest = hashlib.sha256(identity.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") % count


def render_editorial_template(
    trigger: CaptureTriggerMetadata,
    names: Sequence[str],
    simulated_time: str,
    *,
    locale: str = DEFAULT_SHORT_LOCALE,
) -> RenderedEditorialTemplate:
    if locale != DEFAULT_SHORT_LOCALE:
        raise ValueError(f"locale ainda não suportado: {locale}")
    templates = TEMPLATE_CATALOG[locale]
    template = templates.get(trigger.event_type) or PT_BR_CATEGORY_FALLBACKS.get(
        trigger.category
    )
    if template is None:
        template = EditorialTemplateSet(
            hooks=("Algo importante aconteceu no AI Aquarium",),
            title="Um momento importante no AI Aquarium",
            reinforcement="MOMENTO IMPORTANTE",
            description="Um momento importante aconteceu no {time} da simulação.",
        )
    people = participant_phrase(names)
    first = names[0] if names else "Um morador"
    second = names[1] if len(names) > 1 else "outro morador"
    values = {
        "people": people,
        "first": first,
        "second": second,
        "time": simulated_time,
    }
    identity = f"{trigger.event_id}|{trigger.event_type}|{locale}"
    variant = _variant_index(identity, len(template.hooks))
    return RenderedEditorialTemplate(
        hook=template.hooks[variant].format_map(values),
        short_title=template.title.format_map(values),
        reinforcement=template.reinforcement.format_map(values),
        description_stub=template.description.format_map(values),
        variant=variant,
    )
