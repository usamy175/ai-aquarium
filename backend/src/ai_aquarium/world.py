import hashlib
import random

from ai_aquarium.domain import (
    AgentState,
    Location,
    LocationCategory,
    LocationFunction,
    LocationKind,
)
from ai_aquarium.economy import HOUSING_PROFILES
from ai_aquarium.employment import EMPLOYMENT_VERSION, generate_employment
from ai_aquarium.personality import generate_personalities

MAP_WIDTH = 1_240
MAP_HEIGHT = 720

AGENT_NAMES = [
    "Ana",
    "Bruno",
    "Caio",
    "Diana",
    "Elisa",
    "Felipe",
    "Giovana",
    "Hugo",
    "Iara",
    "João",
]

AGENT_COLORS = [
    "#ff6b6b",
    "#f7b731",
    "#45aaf2",
    "#a55eea",
    "#26de81",
    "#fd9644",
    "#2bcbba",
    "#eb3b5a",
    "#4b7bec",
    "#8854d0",
]

def create_locations() -> list[Location]:
    return [
        Location(
            id="home-1",
            name="Casa Aurora",
            kind=LocationKind.HOME,
            category=LocationCategory.RESIDENCE,
            functions=(LocationFunction.RESIDENCE,),
            x=45,
            y=55,
            width=125,
            height=90,
            color="#F5C97B",
            housing_cost_cents=HOUSING_PROFILES["home-1"].cost_cents,
            housing_comfort=HOUSING_PROFILES["home-1"].comfort,
        ),
        Location(
            id="home-2",
            name="Casa Ipê",
            kind=LocationKind.HOME,
            category=LocationCategory.RESIDENCE,
            functions=(LocationFunction.RESIDENCE,),
            x=205,
            y=55,
            width=125,
            height=90,
            color="#F0A6A6",
            housing_cost_cents=HOUSING_PROFILES["home-2"].cost_cents,
            housing_comfort=HOUSING_PROFILES["home-2"].comfort,
        ),
        Location(
            id="home-3",
            name="Casa Lago",
            kind=LocationKind.HOME,
            category=LocationCategory.RESIDENCE,
            functions=(LocationFunction.RESIDENCE,),
            x=45,
            y=185,
            width=125,
            height=90,
            color="#9CCFE7",
            housing_cost_cents=HOUSING_PROFILES["home-3"].cost_cents,
            housing_comfort=HOUSING_PROFILES["home-3"].comfort,
        ),
        Location(
            id="home-4",
            name="Casa Sol",
            kind=LocationKind.HOME,
            category=LocationCategory.RESIDENCE,
            functions=(LocationFunction.RESIDENCE,),
            x=205,
            y=185,
            width=125,
            height=90,
            color="#E7B5E8",
            housing_cost_cents=HOUSING_PROFILES["home-4"].cost_cents,
            housing_comfort=HOUSING_PROFILES["home-4"].comfort,
        ),
        Location(
            id="home-5",
            name="Casa Cedro",
            kind=LocationKind.HOME,
            category=LocationCategory.RESIDENCE,
            functions=(LocationFunction.RESIDENCE,),
            x=45,
            y=315,
            width=125,
            height=90,
            color="#A8D8A2",
            housing_cost_cents=HOUSING_PROFILES["home-5"].cost_cents,
            housing_comfort=HOUSING_PROFILES["home-5"].comfort,
        ),
        Location(
            id="workplace",
            name="Ateliê Central",
            kind=LocationKind.WORKPLACE,
            category=LocationCategory.WORKSHOP,
            functions=(LocationFunction.WORKPLACE,),
            x=610,
            y=55,
            width=280,
            height=110,
            color="#8CA8CC",
        ),
        Location(
            id="market",
            name="Mercado Coral",
            kind=LocationKind.MARKET,
            category=LocationCategory.COMMERCE,
            functions=(LocationFunction.WORKPLACE, LocationFunction.FOOD_RETAIL),
            x=610,
            y=215,
            width=130,
            height=110,
            color="#E49A75",
        ),
        Location(
            id="bank",
            name="Banco Azul",
            kind=LocationKind.BANK,
            category=LocationCategory.SERVICE,
            functions=(LocationFunction.SERVICE,),
            x=760,
            y=215,
            width=130,
            height=110,
            color="#82B6B4",
        ),
        Location(
            id="park",
            name="Praça das Águas",
            kind=LocationKind.PARK,
            category=LocationCategory.SOCIAL,
            functions=(LocationFunction.SOCIAL,),
            x=390,
            y=390,
            width=500,
            height=190,
            color="#8FC28B",
        ),
        Location(
            id="cafe-aurora",
            name="Café Aurora",
            kind=LocationKind.CAFE,
            category=LocationCategory.COMMERCE,
            functions=(LocationFunction.WORKPLACE,),
            x=970,
            y=55,
            width=210,
            height=110,
            color="#D79A6B",
        ),
        Location(
            id="office-blue",
            name="Escritório Azul",
            kind=LocationKind.OFFICE,
            category=LocationCategory.OFFICE,
            functions=(LocationFunction.WORKPLACE,),
            x=970,
            y=215,
            width=210,
            height=130,
            color="#789DC5",
        ),
        Location(
            id="workshop-ruby",
            name="Oficina Rubi",
            kind=LocationKind.WORKSHOP,
            category=LocationCategory.WORKSHOP,
            functions=(LocationFunction.WORKPLACE,),
            x=970,
            y=405,
            width=210,
            height=125,
            color="#C06C72",
        ),
    ]


def _stable_seed(value: str) -> int:
    digest = hashlib.sha256(value.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], byteorder="big")


def point_inside(
    location: Location, seed: int, agent_id: str, journey_index: int
) -> tuple[float, float]:
    rng = random.Random(_stable_seed(f"{seed}:{agent_id}:{journey_index}:{location.id}"))
    padding = 18
    return (
        rng.uniform(location.x + padding, location.x + location.width - padding),
        rng.uniform(location.y + padding, location.y + location.height - padding),
    )


def choose_destination(
    locations: list[Location], seed: int, agent: AgentState
) -> tuple[Location, float, float]:
    public_locations = [
        location
        for location in locations
        if LocationFunction.RESIDENCE not in location.functions
    ]
    home = next(location for location in locations if location.id == agent.home_id)
    candidates = [home, *public_locations]
    rng = random.Random(_stable_seed(f"{seed}:{agent.id}:destination:{agent.journey_index}"))
    location = candidates[rng.randrange(len(candidates))]
    target_x, target_y = point_inside(location, seed, agent.id, agent.journey_index)
    return location, target_x, target_y


def create_agents(
    seed: int,
    locations: list[Location],
    *,
    initial_money_cents: int = 7_200,
    initial_food_units: int = 0,
) -> list[AgentState]:
    rng = random.Random(seed)
    homes = [location for location in locations if location.kind == LocationKind.HOME]
    agent_ids = [f"agent-{index + 1:02d}" for index in range(len(AGENT_NAMES))]
    personalities = generate_personalities(seed, agent_ids)
    employment = generate_employment(seed, agent_ids)
    agents: list[AgentState] = []
    for index, name in enumerate(AGENT_NAMES):
        agent_id = agent_ids[index]
        home = homes[index % len(homes)]
        x, y = point_inside(home, seed, agent_id, 0)
        job = employment[agent_id]
        agent = AgentState(
            id=agent_id,
            name=name,
            age=rng.randint(20, 58),
            x=x,
            y=y,
            target_x=x,
            target_y=y,
            speed=rng.uniform(22, 34),
            color=AGENT_COLORS[index],
            activity="Escolhendo destino",
            home_id=home.id,
            hunger=rng.uniform(10, 30),
            energy=rng.uniform(70, 95),
            money_cents=initial_money_cents,
            food_units=initial_food_units,
            personality=personalities[agent_id],
            profession=job.profession,
            workplace_id=job.workplace_id,
            work_start_minute=job.work_start_minute,
            work_end_minute=job.work_end_minute,
            salary_cents=job.salary_cents,
            employment_version=EMPLOYMENT_VERSION,
        )
        location, target_x, target_y = choose_destination(locations, seed, agent)
        agent.destination_id = location.id
        agent.target_x = target_x
        agent.target_y = target_y
        agent.activity = f"Indo para {location.name}"
        agents.append(agent)
    return agents
