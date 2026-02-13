import re
from typing import Optional


COUNTER_SLUG_MAP = {
    # Existing mappings
    "edr": "edr-endpoint-detection-response",
    "awareness": "awareness-training-plattform",
    "inventory scanner": "asset-inventory-scanner",
    "asset inventory scanner": "asset-inventory-scanner",
    "privilege review": "privilege-review-audit",
    "purple team": "purple-team-assessment",
    "hinter dir, ein dreiköpfiger affe": "hinter-dir-ein-dreikoepfiger-affe",
    "hinter dir, ein dreikopfiger affe": "hinter-dir-ein-dreikoepfiger-affe",
    "hinter dir ein dreikopfiger affe": "hinter-dir-ein-dreikoepfiger-affe",
    "kein backup, kein mitleid": "kein-backup-kein-mitleid",
    "kein backup kein mitleid": "kein-backup-kein-mitleid",
    "cyrem": "cyrem-krisenubung",
    "mfa sei dank": "mfa-sei-dank",
    "devsecop": "devsecop-pipeline",
    "ich kümmere mich drum": "ich-kuemmere-mich-drum",
    "ich kummere mich drum": "ich-kuemmere-mich-drum",
    "keine": None,
    # Tool cards that exist but were missing from map
    "password auditor": "password-auditor",
    "patch automation": "patch-automation",
    "siem integration": "siem-integration",
    "dns monitoring": "dns-monitoring-suite",
    "backup integrity checker": "backup-integrity-checker",
    "firewall optimizer": "firewall-rule-optimizer",
    "network segmentation": "network-segmentation-manager",
    # New tool cards added for these counters
    "ad audit": "ad-audit-tool",
    "access review": "access-review-platform",
    "application whitelisting": "application-whitelisting",
    "bitlocker policy": "bitlocker-policy-enforcer",
    "change management": "change-management-system",
    "credential manager": "credential-manager",
    "dlp": "data-loss-prevention-dlp",
    "endpoint protection": "endpoint-protection-suite",
    "hardening guide": "hardening-guide",
    "mfa enforcement": "mfa-enforcement-tool",
    "pentest": "pentest-as-a-service",
    "secret scanner": "secret-scanner",
    "zero trust gateway": "zero-trust-gateway",
    # Special mechanic counters (fallback to title matching)
    "emergency-fund (falls vorhanden)": None,
}


def parse_counter_from_footer(footer: str) -> Optional[str]:
    """Extract counter name from card footer.

    Examples:
        'Konter: EDR' -> 'EDR'
        'Konter: Purple Team' -> 'Purple Team'
        'Konter: Keine' -> None
        'Kosten: 10 Punkte' -> None
    """
    if not footer:
        return None

    match = re.search(r"Konter:\s*(.+?)(?:\s*$|\s*\|)", footer, re.IGNORECASE)
    if not match:
        return None

    counter_name = match.group(1).strip()
    if counter_name.lower() in ("keine", "none", "-"):
        return None

    return counter_name


def get_counter_slug(counter_name: str) -> Optional[str]:
    """Map a counter name to a tool card slug."""
    return COUNTER_SLUG_MAP.get(counter_name.lower().strip())


def can_counter(player_hand: list[dict], counter_name: str) -> bool:
    """Check if player has a card that matches the counter requirement.

    Args:
        player_hand: list of card dicts in player's hand
        counter_name: the counter name from the card footer
    """
    if not counter_name:
        return False

    slug = get_counter_slug(counter_name)
    counter_lower = counter_name.lower().strip()

    for card in player_hand:
        card_slug = (card.get("slug") or card.get("id", "")).lower()
        card_title = card.get("title", "").lower()

        if slug and card_slug == slug:
            return True
        if counter_lower in card_title:
            return True
        if counter_lower in card_slug.replace("-", " "):
            return True

    return False


def find_counter_card(player_hand: list[dict], counter_name: str) -> Optional[dict]:
    """Find the matching counter card in player's hand."""
    if not counter_name:
        return None

    slug = get_counter_slug(counter_name)
    counter_lower = counter_name.lower().strip()

    for card in player_hand:
        card_slug = (card.get("slug") or card.get("id", "")).lower()
        card_title = card.get("title", "").lower()

        if slug and card_slug == slug:
            return card
        if counter_lower in card_title:
            return card
        if counter_lower in card_slug.replace("-", " "):
            return card

    return None
