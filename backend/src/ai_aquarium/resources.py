from dataclasses import dataclass

from ai_aquarium.domain import AgentState


@dataclass(frozen=True)
class FoodMarketPolicy:
    """Fixed-price, unlimited-supply market policy for the current milestone."""

    unit_price_cents: int
    purchase_units: int
    hunger_recovery_per_unit: float
    low_money_threshold_cents: int
    low_food_threshold_units: int

    @property
    def package_price_cents(self) -> int:
        return self.unit_price_cents * self.purchase_units


@dataclass(frozen=True)
class ResourceTransaction:
    applied: bool
    money_before_cents: int
    money_after_cents: int
    food_before: int
    food_after: int
    quantity: int
    total_price_cents: int
    money_became_low: bool = False
    food_became_low: bool = False


@dataclass(frozen=True)
class RecurringExpenseTransaction:
    applied: bool
    money_before_cents: int
    money_after_cents: int
    housing_cost_cents: int
    basic_expense_cents: int
    total_cost_cents: int
    protected_balance_cents: int
    missed_reason: str | None = None


@dataclass(frozen=True)
class MovingCostTransaction:
    applied: bool
    money_before_cents: int
    money_after_cents: int
    moving_cost_cents: int
    protected_balance_cents: int
    failure_reason: str | None = None


class AgentResourceService:
    """Owns the minimal money/food mutations; it has no action-selection rules."""

    def __init__(self, policy: FoodMarketPolicy) -> None:
        self.policy = policy

    def can_eat(self, agent: AgentState) -> bool:
        return agent.food_units > 0

    def can_buy_food(self, agent: AgentState) -> bool:
        return agent.money_cents >= self.policy.package_price_cents

    def consume_food(self, agent: AgentState) -> ResourceTransaction:
        money_before = agent.money_cents
        food_before = agent.food_units
        if food_before <= 0:
            return ResourceTransaction(
                applied=False,
                money_before_cents=money_before,
                money_after_cents=money_before,
                food_before=food_before,
                food_after=food_before,
                quantity=0,
                total_price_cents=0,
            )
        agent.food_units -= 1
        return ResourceTransaction(
            applied=True,
            money_before_cents=money_before,
            money_after_cents=money_before,
            food_before=food_before,
            food_after=agent.food_units,
            quantity=1,
            total_price_cents=0,
            food_became_low=(
                food_before > self.policy.low_food_threshold_units
                and agent.food_units <= self.policy.low_food_threshold_units
            ),
        )

    def buy_food(self, agent: AgentState) -> ResourceTransaction:
        money_before = agent.money_cents
        food_before = agent.food_units
        price = self.policy.package_price_cents
        if money_before < price:
            return ResourceTransaction(
                applied=False,
                money_before_cents=money_before,
                money_after_cents=money_before,
                food_before=food_before,
                food_after=food_before,
                quantity=0,
                total_price_cents=price,
            )
        agent.money_cents -= price
        agent.food_units += self.policy.purchase_units
        agent.total_food_expense_cents += price
        return ResourceTransaction(
            applied=True,
            money_before_cents=money_before,
            money_after_cents=agent.money_cents,
            food_before=food_before,
            food_after=agent.food_units,
            quantity=self.policy.purchase_units,
            total_price_cents=price,
            money_became_low=(
                money_before > self.policy.low_money_threshold_cents
                and agent.money_cents <= self.policy.low_money_threshold_cents
            ),
        )

    @staticmethod
    def pay_recurring_expense(
        agent: AgentState,
        *,
        housing_cost_cents: int,
        basic_expense_cents: int,
        protected_balance_cents: int = 0,
    ) -> RecurringExpenseTransaction:
        before = agent.money_cents
        total = housing_cost_cents + basic_expense_cents
        if before - total < protected_balance_cents:
            agent.missed_recurring_expense_count += 1
            return RecurringExpenseTransaction(
                applied=False,
                money_before_cents=before,
                money_after_cents=before,
                housing_cost_cents=housing_cost_cents,
                basic_expense_cents=basic_expense_cents,
                total_cost_cents=total,
                protected_balance_cents=protected_balance_cents,
                missed_reason=(
                    "INSUFFICIENT_FUNDS"
                    if before < total
                    else "SURVIVAL_RESERVE"
                ),
            )
        agent.money_cents -= total
        agent.total_recurring_expense_cents += total
        return RecurringExpenseTransaction(
            applied=True,
            money_before_cents=before,
            money_after_cents=agent.money_cents,
            housing_cost_cents=housing_cost_cents,
            basic_expense_cents=basic_expense_cents,
            total_cost_cents=total,
            protected_balance_cents=protected_balance_cents,
        )

    @staticmethod
    def pay_moving_cost(
        agent: AgentState,
        *,
        moving_cost_cents: int,
        protected_balance_cents: int = 0,
    ) -> MovingCostTransaction:
        """Apply one planned move without compromising the survival reserve."""

        before = agent.money_cents
        if before - moving_cost_cents < protected_balance_cents:
            return MovingCostTransaction(
                applied=False,
                money_before_cents=before,
                money_after_cents=before,
                moving_cost_cents=moving_cost_cents,
                protected_balance_cents=protected_balance_cents,
                failure_reason=(
                    "INSUFFICIENT_FUNDS"
                    if before < moving_cost_cents
                    else "SURVIVAL_RESERVE"
                ),
            )
        agent.money_cents -= moving_cost_cents
        agent.total_moving_expense_cents += moving_cost_cents
        return MovingCostTransaction(
            applied=True,
            money_before_cents=before,
            money_after_cents=agent.money_cents,
            moving_cost_cents=moving_cost_cents,
            protected_balance_cents=protected_balance_cents,
        )
