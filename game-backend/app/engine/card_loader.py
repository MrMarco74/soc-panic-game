import json
import os
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import Card, CyremScenario

CATEGORY_FILE_MAP = {
    "apttarget.json": "APT_TARGETS",
    "apttool.json": "APT_TOOLS",
    "event.json": "EVENT",
    "management.json": "MANAGEMENT",
    "defense.json": "DEFENSE",
    "insider.json": "INSIDER",
    "tool.json": "TOOL",
    "placeholder.json": "PLACEHOLDER",
}


async def seed_cards(db: AsyncSession, data_dir: str) -> int:
    existing = await db.execute(select(Card.id))
    existing_ids = {row[0] for row in existing.fetchall()}

    count = 0
    data_path = Path(data_dir)

    for filename, default_category in CATEGORY_FILE_MAP.items():
        filepath = data_path / filename
        if not filepath.exists():
            continue

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                cards_data = json.load(f)
        except json.JSONDecodeError as e:
            import logging
            logging.getLogger(__name__).warning(f"Skipping {filename}: invalid JSON ({e})")
            continue

        for card_data in cards_data:
            card_id = card_data.get("id")
            if not card_id:
                continue

            category = card_data.get("card_type") or card_data.get("category", default_category)
            category = _normalize_category(category)

            if card_id in existing_ids:
                existing_card = await db.get(Card, card_id)
                if existing_card:
                    _update_card(existing_card, card_data, category)
            else:
                card = Card(
                    id=card_id,
                    category=category,
                    title=card_data.get("title", ""),
                    icon=card_data.get("icon"),
                    cost=card_data.get("cost"),
                    text=card_data.get("text", []),
                    footer=card_data.get("footer"),
                    card_type=card_data.get("card_type"),
                    is_free_card=card_data.get("is_free_card", False),
                    tool_class=card_data.get("tool_class"),
                    requires_target_stage=card_data.get("requires_target_stage"),
                    synergy_with=card_data.get("synergy_with"),
                    dice_effect=card_data.get("dice_effect"),
                    effect_type=card_data.get("effect_type"),
                    effect_value=card_data.get("effect_value"),
                    counter_type=card_data.get("counter_type"),
                    play_phase=card_data.get("play_phase"),
                    rarity=card_data.get("rarity"),
                    slug=card_data.get("slug"),
                    requires_target=card_data.get("requires_target", False),
                    effects=card_data.get("effects"),
                )
                db.add(card)
                existing_ids.add(card_id)
            count += 1

    await db.commit()
    return count


def _normalize_category(category: str) -> str:
    mapping = {
        "APT TARGETS": "APT_TARGETS",
        "APT TOOLS": "APT_TOOLS",
        "APT_TARGETS": "APT_TARGETS",
        "APT_TOOLS": "APT_TOOLS",
        "EVENT": "EVENT",
        "MANAGEMENT": "MANAGEMENT",
        "DEFENSE": "DEFENSE",
        "INSIDER": "INSIDER",
        "TOOL": "TOOL",
        "BUG": "INSIDER",
        "PLACEHOLDER": "PLACEHOLDER",
    }
    return mapping.get(category.upper().strip(), category.upper().replace(" ", "_"))


def _update_card(card: Card, data: dict, category: str):
    card.category = category
    card.title = data.get("title", card.title)
    card.icon = data.get("icon", card.icon)
    card.cost = data.get("cost", card.cost)
    card.text = data.get("text", card.text)
    card.footer = data.get("footer", card.footer)
    card.card_type = data.get("card_type", card.card_type)
    card.is_free_card = data.get("is_free_card", card.is_free_card)
    card.tool_class = data.get("tool_class", card.tool_class)
    card.requires_target_stage = data.get("requires_target_stage", card.requires_target_stage)
    card.synergy_with = data.get("synergy_with", card.synergy_with)
    card.dice_effect = data.get("dice_effect", card.dice_effect)
    card.effect_type = data.get("effect_type", card.effect_type)
    card.effect_value = data.get("effect_value", card.effect_value)
    card.slug = data.get("slug", card.slug)
    card.requires_target = data.get("requires_target", card.requires_target)
    card.effects = data.get("effects", card.effects)


async def seed_cyrem(db: AsyncSession, path: str) -> int:
    filepath = Path(path)
    if not filepath.exists():
        return 0

    with open(filepath, "r", encoding="utf-8") as f:
        scenarios = json.load(f)

    existing = await db.execute(select(CyremScenario.id))
    existing_ids = {row[0] for row in existing.fetchall()}

    count = 0
    for scenario_data in scenarios:
        scenario_id = scenario_data.get("id")
        if not scenario_id:
            continue

        if scenario_id in existing_ids:
            existing_scenario = await db.get(CyremScenario, scenario_id)
            if existing_scenario:
                existing_scenario.title = scenario_data.get("title", "")
                existing_scenario.icon = scenario_data.get("icon")
                existing_scenario.card_type = scenario_data.get("card_type")
                existing_scenario.category = scenario_data.get("category")
                existing_scenario.scenario = scenario_data.get("scenario", [])
                existing_scenario.learning_goals = scenario_data.get("learning_goals", [])
                existing_scenario.team_actions = scenario_data.get("team_actions", [])
                existing_scenario.moderator_actions = scenario_data.get("moderator_actions", [])
                existing_scenario.injects = scenario_data.get("injects", [])
                existing_scenario.evaluation = scenario_data.get("evaluation", [])
        else:
            scenario = CyremScenario(
                id=scenario_id,
                title=scenario_data.get("title", ""),
                icon=scenario_data.get("icon"),
                card_type=scenario_data.get("card_type"),
                category=scenario_data.get("category"),
                scenario=scenario_data.get("scenario", []),
                learning_goals=scenario_data.get("learning_goals", []),
                team_actions=scenario_data.get("team_actions", []),
                moderator_actions=scenario_data.get("moderator_actions", []),
                injects=scenario_data.get("injects", []),
                evaluation=scenario_data.get("evaluation", []),
            )
            db.add(scenario)
            existing_ids.add(scenario_id)
        count += 1

    await db.commit()
    return count
