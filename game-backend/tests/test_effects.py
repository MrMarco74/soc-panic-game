"""Tests for structured effects parsing, counter system, and effect enforcement."""

import json
import os
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.engine.card_loader import seed_cards
from app.engine.counter_system import (
    COUNTER_SLUG_MAP,
    can_counter,
    find_counter_card,
    get_counter_slug,
    parse_counter_from_footer,
)
from app.engine.effect_parser import (
    CostMultiplier,
    DamageImmunity,
    DamageReduction,
    DiscardCard,
    DrawCard,
    ExtraPlay,
    NegateNext,
    PeekDeck,
    PointChange,
    PreventCard,
    RemoveCard,
    RevealCard,
    SkipTurn,
    parse_card_effects,
    parse_structured_effects,
)
from app.engine.game_engine import GameEngine
from app.models.db_models import (
    Card,
    Deck,
    GameState,
    PendingAction,
    Player,
    PlayerGameState,
    Room,
)


# ── STRUCTURED EFFECTS PARSING ──────────────────


class TestParseStructuredEffects:
    def test_point_change(self):
        effects = parse_structured_effects([{"type": "point_change", "target": "SOC", "amount": -5}])
        assert len(effects) == 1
        assert isinstance(effects[0], PointChange)
        assert effects[0].target == "SOC"
        assert effects[0].amount == -5

    def test_cost_multiplier(self):
        effects = parse_structured_effects([{"type": "cost_multiplier", "factor": 3.0}])
        assert len(effects) == 1
        assert isinstance(effects[0], CostMultiplier)
        assert effects[0].factor == 3.0

    def test_skip_turn(self):
        effects = parse_structured_effects([{"type": "skip_turn", "target": "SOC"}])
        assert len(effects) == 1
        assert isinstance(effects[0], SkipTurn)
        assert effects[0].target == "SOC"

    def test_draw_card(self):
        effects = parse_structured_effects([{"type": "draw_card", "count": 2, "from": "INSIDER"}])
        assert len(effects) == 1
        assert isinstance(effects[0], DrawCard)
        assert effects[0].count == 2
        assert effects[0].from_category == "INSIDER"

    def test_negate_next(self):
        effects = parse_structured_effects([{"type": "negate_next", "card_type": "APT_TOOLS"}])
        assert len(effects) == 1
        assert isinstance(effects[0], NegateNext)
        assert effects[0].card_type == "APT_TOOLS"

    def test_reveal(self):
        effects = parse_structured_effects([{"type": "reveal", "target": "APT"}])
        assert len(effects) == 1
        assert isinstance(effects[0], RevealCard)

    def test_damage_reduction(self):
        effects = parse_structured_effects([{"type": "damage_reduction", "amount": 5}])
        assert len(effects) == 1
        assert isinstance(effects[0], DamageReduction)
        assert effects[0].amount == 5

    def test_damage_reduction_percent(self):
        effects = parse_structured_effects([{"type": "damage_reduction", "percent": 50}])
        assert len(effects) == 1
        assert isinstance(effects[0], DamageReduction)
        assert effects[0].percent == 50

    def test_damage_immunity(self):
        effects = parse_structured_effects([{"type": "damage_immunity"}])
        assert len(effects) == 1
        assert isinstance(effects[0], DamageImmunity)

    def test_prevent_card(self):
        effects = parse_structured_effects([{"type": "prevent_card", "card_type": "INSIDER"}])
        assert len(effects) == 1
        assert isinstance(effects[0], PreventCard)
        assert effects[0].card_type == "INSIDER"

    def test_extra_play(self):
        effects = parse_structured_effects([{"type": "extra_play", "target": "APT"}])
        assert len(effects) == 1
        assert isinstance(effects[0], ExtraPlay)

    def test_discard(self):
        effects = parse_structured_effects([{"type": "discard", "target": "SOC", "card_type": "TOOL", "count": 1}])
        assert len(effects) == 1
        assert isinstance(effects[0], DiscardCard)
        assert effects[0].target == "SOC"
        assert effects[0].card_type == "TOOL"

    def test_peek(self):
        effects = parse_structured_effects([{"type": "peek", "deck": "EVENT"}])
        assert len(effects) == 1
        assert isinstance(effects[0], PeekDeck)
        assert effects[0].deck == "EVENT"

    def test_remove_card(self):
        effects = parse_structured_effects([{"type": "remove_card", "card_type": "INSIDER", "count": 1}])
        assert len(effects) == 1
        assert isinstance(effects[0], RemoveCard)
        assert effects[0].card_type == "INSIDER"

    def test_multiple_effects(self):
        effects = parse_structured_effects([
            {"type": "point_change", "target": "SOC", "amount": -5},
            {"type": "discard", "target": "SOC", "card_type": "TOOL", "count": 1},
        ])
        assert len(effects) == 2
        assert isinstance(effects[0], PointChange)
        assert isinstance(effects[1], DiscardCard)

    def test_unknown_effect_becomes_raw(self):
        effects = parse_structured_effects([{"type": "unknown_type", "data": "test"}])
        assert len(effects) == 1
        from app.engine.effect_parser import RawEffect
        assert isinstance(effects[0], RawEffect)


class TestParseCardEffectsPreference:
    """Test that parse_card_effects prefers structured JSON over text parsing."""

    def test_structured_effects_preferred(self):
        effects = parse_card_effects(
            text_lines=["SOC verliert 10 Punkte"],
            cost=10,
            effects_json=[{"type": "point_change", "target": "SOC", "amount": -5}],
        )
        # Should use structured (amount=-5), not text (amount=-10)
        assert len(effects) == 1
        assert effects[0].amount == -5

    def test_falls_back_to_text_without_json(self):
        effects = parse_card_effects(
            text_lines=["SOC verliert 10 Punkte"],
            cost=10,
        )
        assert any(isinstance(e, PointChange) and e.amount == -10 for e in effects)


# ── TEXT PARSING (GERMAN) ────────────────────────


class TestGermanTextParsing:
    def test_verdreifacht(self):
        effects = parse_card_effects(["Die Kosten verdreifacht sich."])
        assert any(isinstance(e, CostMultiplier) and e.factor == 3.0 for e in effects)

    def test_verdoppelt(self):
        effects = parse_card_effects(["Die Kosten verdoppeln sich."])
        assert any(isinstance(e, CostMultiplier) and e.factor == 2.0 for e in effects)

    def test_verhindert_insider(self):
        effects = parse_card_effects(["Verhindert eine kommende Insider-Karte vollständig."])
        assert any(isinstance(e, PreventCard) and e.card_type == "INSIDER" for e in effects)

    def test_verhindert_apt_tools(self):
        effects = parse_card_effects(["Verhindert eine APT-Tools-Karte."])
        assert any(isinstance(e, PreventCard) and e.card_type == "APT_TOOLS" for e in effects)

    def test_neutralisiert_apt(self):
        effects = parse_card_effects(["Neutralisiert die nächste APT-Tools-Karte."])
        assert any(isinstance(e, NegateNext) and e.card_type == "APT_TOOLS" for e in effects)

    def test_reduziert_schaden(self):
        effects = parse_card_effects(["Reduziert Schaden der nächsten Karte um 5."])
        assert any(isinstance(e, DamageReduction) and e.amount == 5 for e in effects)

    def test_keinen_punktverlust(self):
        effects = parse_card_effects(["Der nächste Angriff verursacht keinen Punktverlust."])
        assert any(isinstance(e, DamageImmunity) for e in effects)

    def test_entfernt_dauerhaft(self):
        effects = parse_card_effects(["Entfernt 1 zufällige BUG-Karte dauerhaft."])
        assert any(isinstance(e, RemoveCard) and e.count == 1 for e in effects)

    def test_peek_ansehen(self):
        effects = parse_card_effects(["SOC darf die oberste Event-Karte ansehen."])
        assert any(isinstance(e, PeekDeck) for e in effects)

    def test_toolkarte_abwerfen(self):
        effects = parse_card_effects(["SOC muss die nächste Toolkarte abwerfen."])
        assert any(isinstance(e, DiscardCard) and e.card_type == "TOOL" for e in effects)

    def test_zweite_karte_spielen(self):
        effects = parse_card_effects(["APT kann sofort eine zweite Karte spielen."])
        assert any(isinstance(e, ExtraPlay) for e in effects)

    def test_50_percent_weniger_schaden(self):
        effects = parse_card_effects(["Der nächste APT-Angriff verursacht 50% weniger Schaden."])
        assert any(isinstance(e, DamageReduction) and e.percent == 50 for e in effects)


# ── COUNTER SYSTEM ───────────────────────────────


class TestCounterSystem:
    def test_parse_counter_from_footer_edr(self):
        assert parse_counter_from_footer("Konter: EDR") == "EDR"

    def test_parse_counter_from_footer_keine(self):
        assert parse_counter_from_footer("Konter: Keine") is None

    def test_parse_counter_from_footer_none(self):
        assert parse_counter_from_footer("Kosten: 10 Punkte") is None

    def test_parse_counter_from_footer_empty(self):
        assert parse_counter_from_footer("") is None
        assert parse_counter_from_footer(None) is None

    def test_existing_tool_slug_mappings(self):
        assert get_counter_slug("edr") == "edr-endpoint-detection-response"
        assert get_counter_slug("password auditor") == "password-auditor"
        assert get_counter_slug("patch automation") == "patch-automation"
        assert get_counter_slug("siem integration") == "siem-integration"
        assert get_counter_slug("dns monitoring") == "dns-monitoring-suite"
        assert get_counter_slug("backup integrity checker") == "backup-integrity-checker"
        assert get_counter_slug("firewall optimizer") == "firewall-rule-optimizer"
        assert get_counter_slug("network segmentation") == "network-segmentation-manager"

    def test_new_tool_slug_mappings(self):
        assert get_counter_slug("ad audit") == "ad-audit-tool"
        assert get_counter_slug("access review") == "access-review-platform"
        assert get_counter_slug("application whitelisting") == "application-whitelisting"
        assert get_counter_slug("bitlocker policy") == "bitlocker-policy-enforcer"
        assert get_counter_slug("change management") == "change-management-system"
        assert get_counter_slug("credential manager") == "credential-manager"
        assert get_counter_slug("dlp") == "data-loss-prevention-dlp"
        assert get_counter_slug("endpoint protection") == "endpoint-protection-suite"
        assert get_counter_slug("hardening guide") == "hardening-guide"
        assert get_counter_slug("mfa enforcement") == "mfa-enforcement-tool"
        assert get_counter_slug("pentest") == "pentest-as-a-service"
        assert get_counter_slug("secret scanner") == "secret-scanner"
        assert get_counter_slug("zero trust gateway") == "zero-trust-gateway"

    def test_can_counter_by_slug(self):
        hand = [{"id": "edr-endpoint-detection-response", "slug": "edr-endpoint-detection-response", "title": "EDR"}]
        assert can_counter(hand, "EDR") is True

    def test_can_counter_by_title_fallback(self):
        hand = [{"id": "custom-card", "title": "MFA Enforcement Tool", "slug": "mfa-enforcement-tool"}]
        assert can_counter(hand, "MFA Enforcement") is True

    def test_cannot_counter_with_wrong_card(self):
        hand = [{"id": "siem-integration", "slug": "siem-integration", "title": "SIEM Integration"}]
        assert can_counter(hand, "EDR") is False

    def test_find_counter_card(self):
        hand = [
            {"id": "siem-integration", "slug": "siem-integration", "title": "SIEM Integration"},
            {"id": "edr-endpoint-detection-response", "slug": "edr-endpoint-detection-response", "title": "EDR"},
        ]
        found = find_counter_card(hand, "EDR")
        assert found is not None
        assert found["id"] == "edr-endpoint-detection-response"

    def test_find_counter_card_none(self):
        hand = [{"id": "siem-integration", "slug": "siem-integration", "title": "SIEM Integration"}]
        assert find_counter_card(hand, "EDR") is None


# ── CARD JSON VALIDATION ────────────────────────


class TestCardDataEffects:
    """Verify all card JSON files have structured effects."""

    @pytest.fixture
    def data_dir(self):
        return os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "data",
        )

    def _load_json(self, data_dir, filename):
        path = os.path.join(data_dir, filename)
        if not os.path.exists(path):
            pytest.skip(f"{filename} not found")
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def test_apttool_all_have_effects(self, data_dir):
        cards = self._load_json(data_dir, "apttool.json")
        for card in cards:
            assert "effects" in card, f"Card {card.get('id')} missing effects"
            effects = parse_structured_effects(card["effects"])
            assert len(effects) > 0, f"Card {card.get('id')} has empty effects"

    def test_defense_all_have_effects(self, data_dir):
        cards = self._load_json(data_dir, "defense.json")
        for card in cards:
            assert "effects" in card, f"Card {card.get('id')} missing effects"
            effects = parse_structured_effects(card["effects"])
            assert len(effects) > 0

    def test_insider_all_have_effects(self, data_dir):
        cards = self._load_json(data_dir, "insider.json")
        for card in cards:
            assert "effects" in card, f"Card {card.get('id')} missing effects"

    def test_management_all_have_effects(self, data_dir):
        cards = self._load_json(data_dir, "management.json")
        for card in cards:
            assert "effects" in card, f"Card {card.get('id')} missing effects"

    def test_event_all_have_effects(self, data_dir):
        cards = self._load_json(data_dir, "event.json")
        for card in cards:
            assert "effects" in card, f"Card {card.get('id')} missing effects"

    def test_tool_all_have_effects(self, data_dir):
        cards = self._load_json(data_dir, "tool.json")
        assert len(cards) >= 43, f"Expected at least 43 TOOL cards, got {len(cards)}"
        for card in cards:
            assert "effects" in card, f"Card {card.get('id')} missing effects"
            effects = parse_structured_effects(card["effects"])
            assert len(effects) > 0, f"Card {card.get('id')} has empty effects"

    def test_no_bug_category_in_data(self, data_dir):
        """BUG should be merged into INSIDER — no cards with category BUG."""
        for filename in ["insider.json", "event.json", "management.json"]:
            cards = self._load_json(data_dir, filename)
            for card in cards:
                assert card.get("category", "").upper() != "BUG", (
                    f"Card {card.get('id')} in {filename} still has BUG category"
                )


# ── ENGINE EFFECT ENFORCEMENT ────────────────────


@pytest_asyncio.fixture
async def game_with_cards(db: AsyncSession, settings: Settings):
    """Create a seeded game ready for ACTION phase."""
    card_dir = settings.CARD_DATA_DIR
    if not os.path.exists(card_dir):
        pytest.skip("Card data directory not found")
    await seed_cards(db, card_dir)

    room = Room(room_code="EFTEST", status="IN_GAME")
    db.add(room)
    await db.flush()

    soc = Player(room_id=room.id, name="SOC_Test", role="SOC", token="et1")
    apt = Player(room_id=room.id, name="APT_Test", role="APT", token="et2")
    gm = Player(room_id=room.id, name="GM_Test", role="GM", token="et3")
    db.add_all([soc, apt, gm])
    await db.flush()
    room.host_player_id = soc.id

    engine = GameEngine(db, settings)
    gs = await engine.setup_game(room.id)

    target_id = gs.apt_target_choices[0]["id"]
    await engine.apt_choose_target(gs.id, apt.id, target_id)

    # Advance to ACTION
    await engine.advance_phase(gs.id, force=True)  # BUDGET -> EVENT
    
    # Resolve any pending action from the event (like a dice roll)
    from app.models.db_models import PendingAction
    from sqlalchemy import select
    test_pa = await db.execute(select(PendingAction).where(PendingAction.game_state_id == gs.id))
    pa = test_pa.scalar_one_or_none()
    if pa:
        pa.resolved = True
        await db.commit()

    await engine.advance_phase(gs.id, force=True)  # EVENT -> ACTION

    # Move to sub_phase b (APT turn) so we can play cards in tests
    stats = dict(gs.stats or {})
    stats["sub_phase"] = "b"
    gs.stats = stats
    await db.commit()

    return {
        "db": db, "gs": gs, "soc": soc, "apt": apt, "engine": engine,
    }


async def _get_pgs(db, gs_id, player_id):
    result = await db.execute(
        select(PlayerGameState).where(
            PlayerGameState.game_state_id == gs_id,
            PlayerGameState.player_id == player_id,
        )
    )
    return result.scalar_one()


@pytest.mark.asyncio
async def test_negate_next_blocks_apt_tool(game_with_cards):
    """Playing a TOOL with NegateNext should block the next APT_TOOLS card."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]
    apt = game_with_cards["apt"]

    # Set negate_next in stats (simulating a TOOL card having been played)
    stats = dict(gs.stats or {})
    stats["negate_next"] = "APT_TOOLS"
    gs.stats = stats
    await db.flush()

    # Give APT an APT_TOOLS card
    apt_pgs = await _get_pgs(db, gs.id, apt.id)
    apt_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "apt_test_negate",
        "category": "APT_TOOLS",
        "title": "Test APT Tool",
        "cost": 6,
        "text": ["SOC verliert 6 Punkte."],
        "footer": "Kosten: 6",
        "tool_class": "RECON",
        "requires_target_stage": 0,
    }
    apt_pgs.hand = [*apt_pgs.hand, apt_card]
    await db.flush()

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    soc_before = soc_pgs.points

    result = await engine.play_card(gs.id, apt.id, apt_card["instance_id"])

    # Effect should be negated
    assert any(e.get("type") == "negated" for e in result["effects"])

    # SOC should NOT have lost points
    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    assert soc_pgs.points == soc_before


@pytest.mark.asyncio
async def test_prevent_card_blocks_insider(game_with_cards):
    """PreventCard INSIDER should block the next INSIDER card."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]
    apt = game_with_cards["apt"]

    stats = dict(gs.stats or {})
    stats["prevent_card_type"] = "INSIDER"
    gs.stats = stats
    await db.flush()

    apt_pgs = await _get_pgs(db, gs.id, apt.id)
    insider_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "insider_prevent_test",
        "category": "INSIDER",
        "title": "Test Insider",
        "cost": 0,
        "text": ["SOC verliert 5 Punkte."],
        "footer": "Konter: Keine",
        "is_free_card": True,
    }
    apt_pgs.hand = [*apt_pgs.hand, insider_card]
    await db.flush()

    result = await engine.play_card(gs.id, apt.id, insider_card["instance_id"])
    assert any(e.get("type") == "prevented" for e in result["effects"])
    assert result.get("insider_triggered") is False


@pytest.mark.asyncio
async def test_damage_immunity_blocks_apt_damage(game_with_cards):
    """DamageImmunity should prevent SOC point loss from APT attack."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]
    apt = game_with_cards["apt"]

    stats = dict(gs.stats or {})
    stats["damage_immune"] = True
    gs.stats = stats
    await db.flush()

    apt_pgs = await _get_pgs(db, gs.id, apt.id)
    apt_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "apt_immune_test",
        "category": "APT_TOOLS",
        "title": "Test Attack",
        "cost": 8,
        "text": ["SOC verliert 8 Punkte."],
        "footer": "Kosten: 8",
        "tool_class": "RECON",
        "requires_target_stage": 0,
    }
    apt_pgs.hand = [*apt_pgs.hand, apt_card]
    await db.flush()

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    soc_before = soc_pgs.points

    await engine.play_card(gs.id, apt.id, apt_card["instance_id"])

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    assert soc_pgs.points == soc_before  # No damage


@pytest.mark.asyncio
async def test_damage_reduction_reduces_apt_damage(game_with_cards):
    """DamageReduction should reduce SOC point loss from APT attack."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]
    apt = game_with_cards["apt"]

    stats = dict(gs.stats or {})
    stats["damage_reduction"] = 5
    gs.stats = stats
    await db.flush()

    apt_pgs = await _get_pgs(db, gs.id, apt.id)
    apt_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "apt_reduce_test",
        "category": "APT_TOOLS",
        "title": "Test Attack",
        "cost": 8,
        "text": ["SOC verliert 8 Punkte."],
        "footer": "Kosten: 8",
        "tool_class": "RECON",
        "requires_target_stage": 0,
    }
    apt_pgs.hand = [*apt_pgs.hand, apt_card]
    await db.flush()

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    soc_before = soc_pgs.points

    await engine.play_card(gs.id, apt.id, apt_card["instance_id"])

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    # 8 cost - 5 reduction = 3 damage
    assert soc_pgs.points == soc_before - 3


@pytest.mark.asyncio
async def test_damage_reduction_percent(game_with_cards):
    """50% damage reduction should halve the damage."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]
    apt = game_with_cards["apt"]

    stats = dict(gs.stats or {})
    stats["damage_reduction_pct"] = 50
    gs.stats = stats
    await db.flush()

    apt_pgs = await _get_pgs(db, gs.id, apt.id)
    apt_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "apt_pct_test",
        "category": "APT_TOOLS",
        "title": "Test Attack",
        "cost": 10,
        "text": ["SOC verliert 10 Punkte."],
        "footer": "Kosten: 10",
        "tool_class": "RECON",
        "requires_target_stage": 0,
    }
    apt_pgs.hand = [*apt_pgs.hand, apt_card]
    await db.flush()

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    soc_before = soc_pgs.points

    await engine.play_card(gs.id, apt.id, apt_card["instance_id"])

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    # 10 * (100-50)/100 = 5
    assert soc_pgs.points == soc_before - 5


@pytest.mark.asyncio
async def test_tool_card_sets_negate_next(game_with_cards):
    """Playing a TOOL with negate_next effect should set the stat."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]

    # Switch to sub_phase c so SOC can play
    stats = dict(gs.stats or {})
    stats["sub_phase"] = "c"
    gs.stats = stats
    await db.flush()

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    tool_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "tool_negate_test",
        "category": "TOOL",
        "title": "Test Negate Tool",
        "cost": 8,
        "text": ["Neutralisiert die nächste APT-Tools-Karte."],
        "footer": "Kosten: 8",
        "effects": [{"type": "negate_next", "card_type": "APT_TOOLS"}],
    }
    soc_pgs.hand = [*soc_pgs.hand, tool_card]
    await db.flush()

    await engine.play_card(gs.id, soc.id, tool_card["instance_id"])

    assert gs.stats.get("negate_next") == "APT_TOOLS"


@pytest.mark.asyncio
async def test_tool_card_sets_damage_reduction(game_with_cards):
    """Playing a TOOL with damage_reduction should store in stats."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]

    stats = dict(gs.stats or {})
    stats["sub_phase"] = "c"
    gs.stats = stats
    await db.flush()

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    tool_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "tool_reduce_test",
        "category": "TOOL",
        "title": "Firewall Rule Optimizer",
        "cost": 7,
        "text": ["Reduziert Schaden der nächsten Karte um 5."],
        "footer": "Kosten: 7",
        "effects": [{"type": "damage_reduction", "amount": 5}],
    }
    soc_pgs.hand = [*soc_pgs.hand, tool_card]
    await db.flush()

    await engine.play_card(gs.id, soc.id, tool_card["instance_id"])

    assert gs.stats.get("damage_reduction") == 5


@pytest.mark.asyncio
async def test_tool_card_sets_prevent_card(game_with_cards):
    """Playing a TOOL with prevent_card should store in stats."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]

    stats = dict(gs.stats or {})
    stats["sub_phase"] = "c"
    gs.stats = stats
    await db.flush()

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    tool_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "tool_prevent_test",
        "category": "TOOL",
        "title": "Account Lockdown Script",
        "cost": 6,
        "text": ["Verhindert eine kommende Insider-Karte vollständig."],
        "footer": "Kosten: 6",
        "effects": [{"type": "prevent_card", "card_type": "INSIDER"}],
    }
    soc_pgs.hand = [*soc_pgs.hand, tool_card]
    await db.flush()

    await engine.play_card(gs.id, soc.id, tool_card["instance_id"])

    assert gs.stats.get("prevent_card_type") == "INSIDER"


@pytest.mark.asyncio
async def test_tool_card_sets_damage_immunity(game_with_cards):
    """Playing a TOOL with damage_immunity should store in stats."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]

    stats = dict(gs.stats or {})
    stats["sub_phase"] = "c"
    gs.stats = stats
    await db.flush()

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    tool_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "tool_immune_test",
        "category": "TOOL",
        "title": "Breach Detection Sensor",
        "cost": 12,
        "text": ["Der nächste Angriff verursacht keinen Punktverlust."],
        "footer": "Kosten: 12",
        "effects": [{"type": "damage_immunity"}],
    }
    soc_pgs.hand = [*soc_pgs.hand, tool_card]
    await db.flush()

    await engine.play_card(gs.id, soc.id, tool_card["instance_id"])

    assert gs.stats.get("damage_immune") is True


@pytest.mark.asyncio
async def test_management_verdreifacht(game_with_cards):
    """Management card with verdreifacht should set cost_multiplier to 3.0."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]

    stats = dict(gs.stats or {})
    stats["sub_phase"] = "c"
    gs.stats = stats
    await db.flush()

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    offsite_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "mgmt_offsite",
        "category": "MANAGEMENT",
        "title": "Offsite",
        "cost": 0,
        "text": ["Die Kosten der aktuellen Runde verdreifacht sich."],
        "footer": "Konter: Keine",
        "effects": [{"type": "cost_multiplier", "factor": 3.0}],
    }
    soc_pgs.hand = [*soc_pgs.hand, offsite_card]
    await db.flush()

    assert gs.cost_multiplier == 1.0
    await engine.play_card(gs.id, soc.id, offsite_card["instance_id"])
    assert gs.cost_multiplier == 3.0


@pytest.mark.asyncio
async def test_prevent_card_apt_tools(game_with_cards):
    """PreventCard APT_TOOLS should block the next APT_TOOLS card."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]
    apt = game_with_cards["apt"]

    stats = dict(gs.stats or {})
    stats["prevent_card_type"] = "APT_TOOLS"
    gs.stats = stats
    await db.flush()

    apt_pgs = await _get_pgs(db, gs.id, apt.id)
    apt_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "apt_prevent_test",
        "category": "APT_TOOLS",
        "title": "Test APT Tool",
        "cost": 6,
        "text": ["SOC verliert 6 Punkte."],
        "footer": "Kosten: 6",
        "tool_class": "RECON",
        "requires_target_stage": 0,
    }
    apt_pgs.hand = [*apt_pgs.hand, apt_card]
    await db.flush()

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    soc_before = soc_pgs.points

    result = await engine.play_card(gs.id, apt.id, apt_card["instance_id"])

    assert any(e.get("type") == "prevented" for e in result["effects"])
    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    assert soc_pgs.points == soc_before  # No damage

    # Prevention should be consumed
    assert gs.stats.get("prevent_card_type") is None


@pytest.mark.asyncio
async def test_no_bug_deck_created(game_with_cards):
    """BUG deck should not exist — merged into INSIDER."""
    db = game_with_cards["db"]
    gs = game_with_cards["gs"]

    result = await db.execute(
        select(Deck).where(
            Deck.game_state_id == gs.id,
            Deck.category == "BUG",
        )
    )
    bug_deck = result.scalar_one_or_none()
    assert bug_deck is None


@pytest.mark.asyncio
async def test_card_hand_item_includes_effects(game_with_cards):
    """Cards in hand should include the effects field."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]

    # Buy a DEFENSE card
    gs.phase = "SHOP"
    await db.flush()

    card = await engine.buy_card(gs.id, soc.id, "DEFENSE")
    # The card dict should have an effects key
    assert "effects" in card


@pytest.mark.asyncio
async def test_remove_card_from_deck(game_with_cards):
    """_apply_remove_card should remove cards from a deck permanently."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]

    deck = await engine._get_deck(gs.id, "INSIDER")
    size_before = len(deck.card_ids)

    removed = await engine._apply_remove_card(gs, "INSIDER", 1)
    assert removed == 1

    deck = await engine._get_deck(gs.id, "INSIDER")
    assert len(deck.card_ids) == size_before - 1


@pytest.mark.asyncio
async def test_peek_deck_returns_top_card(game_with_cards):
    """_apply_peek_deck should return top card without removing it."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]

    deck = await engine._get_deck(gs.id, "EVENT")
    size_before = len(deck.card_ids)
    top_id = deck.card_ids[0] if deck.card_ids else None

    result = await engine._apply_peek_deck(gs, "EVENT")

    deck = await engine._get_deck(gs.id, "EVENT")
    assert len(deck.card_ids) == size_before  # Not removed
    if top_id:
        assert result is not None
        assert result["id"] == top_id


# ── EVENT BASE COST ENFORCEMENT ──────────────────


@pytest.mark.asyncio
async def test_event_non_dice_applies_cost(game_with_cards):
    """Non-dice events should actually deduct cost from SOC points."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]
    apt = game_with_cards["apt"]

    apt_pgs = await _get_pgs(db, gs.id, apt.id)
    event_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "event_no_dice_test",
        "category": "EVENT",
        "title": "Test Event No Dice",
        "cost": 6,
        "text": ["SOC verliert 6 Punkte."],
        "footer": "Test",
    }
    apt_pgs.hand = [*apt_pgs.hand, event_card]
    await db.flush()

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    soc_before = soc_pgs.points

    result = await engine.play_card(gs.id, apt.id, event_card["instance_id"])

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    assert soc_pgs.points == soc_before - 6
    assert any(e.get("type") == "point_change" for e in result["effects"])


@pytest.mark.asyncio
async def test_event_negative_cost_gives_soc_points(game_with_cards):
    """Events with negative cost should give SOC points."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]
    apt = game_with_cards["apt"]

    apt_pgs = await _get_pgs(db, gs.id, apt.id)
    event_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "event_neg_cost_test",
        "category": "EVENT",
        "title": "Good Event",
        "cost": -3,
        "text": ["SOC gewinnt 3 Punkte."],
        "footer": "Test",
    }
    apt_pgs.hand = [*apt_pgs.hand, event_card]
    await db.flush()

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    soc_before = soc_pgs.points

    result = await engine.play_card(gs.id, apt.id, event_card["instance_id"])

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    assert soc_pgs.points == soc_before + 3


# ── SKIP TURN ENFORCEMENT ────────────────────────


@pytest.mark.asyncio
async def test_skip_turn_blocks_soc_play(game_with_cards):
    """When skip_turn=SOC is set, SOC should not be able to play cards."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]

    stats = dict(gs.stats or {})
    stats["skip_turn"] = "SOC"
    stats["sub_phase"] = "c"
    gs.stats = stats
    await db.flush()

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    tool_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "tool_skip_test",
        "category": "TOOL",
        "title": "Test Tool",
        "cost": 5,
        "text": ["Test"],
        "footer": "Test",
    }
    soc_pgs.hand = [*soc_pgs.hand, tool_card]
    await db.flush()

    with pytest.raises(ValueError, match="aussetzen"):
        await engine.play_card(gs.id, soc.id, tool_card["instance_id"])


@pytest.mark.asyncio
async def test_skip_turn_stored_by_management(game_with_cards):
    """Management SkipTurn effect should store skip_turn in gs.stats."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    soc = game_with_cards["soc"]

    stats = dict(gs.stats or {})
    stats["sub_phase"] = "c"
    gs.stats = stats
    await db.flush()

    soc_pgs = await _get_pgs(db, gs.id, soc.id)
    mgmt_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "mgmt_skip_test",
        "category": "MANAGEMENT",
        "title": "Red Team Exercise",
        "cost": 0,
        "text": ["SOC muss eine Runde aussetzen."],
        "footer": "Konter: Keine",
        "effects": [{"type": "skip_turn", "target": "SOC"}],
    }
    soc_pgs.hand = [*soc_pgs.hand, mgmt_card]
    await db.flush()

    await engine.play_card(gs.id, soc.id, mgmt_card["instance_id"])
    assert gs.stats.get("skip_turn") == "SOC"


@pytest.mark.asyncio
async def test_skip_turn_cleared_at_cleanup(game_with_cards):
    """skip_turn should be cleared during cleanup phase."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]

    stats = dict(gs.stats or {})
    stats["skip_turn"] = "SOC"
    gs.stats = stats
    await db.flush()

    await engine._start_cleanup_phase(gs)
    assert gs.stats.get("skip_turn") is None


# ── EXTRA PLAY ENFORCEMENT ───────────────────────


@pytest.mark.asyncio
async def test_extra_play_stays_in_sub_phase_b(game_with_cards):
    """When extra_play is set for APT, playing APT_TOOLS should stay in sub_phase b."""
    engine = game_with_cards["engine"]
    gs = game_with_cards["gs"]
    db = game_with_cards["db"]
    apt = game_with_cards["apt"]

    stats = dict(gs.stats or {})
    stats["extra_play"] = str(apt.id)
    stats["sub_phase"] = "b"
    gs.stats = stats
    await db.flush()

    apt_pgs = await _get_pgs(db, gs.id, apt.id)
    apt_card = {
        "instance_id": str(uuid.uuid4()),
        "id": "apt_extra_test",
        "category": "APT_TOOLS",
        "title": "Extra Play Test",
        "cost": 4,
        "text": ["SOC verliert 4 Punkte."],
        "footer": "Kosten: 4",
        "tool_class": "RECON",
        "requires_target_stage": 0,
    }
    apt_pgs.hand = [*apt_pgs.hand, apt_card]
    await db.flush()

    await engine.play_card(gs.id, apt.id, apt_card["instance_id"])

    # Should stay in sub_phase b (not advance to c)
    assert gs.stats.get("sub_phase") == "b"
    # extra_play should be consumed
    assert gs.stats.get("extra_play") is None
