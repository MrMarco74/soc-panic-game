import re
from typing import Optional


# Mapping of internal group names to human-readable names
# These are the strings that will now appear in card footers as 'Konter: ...'
COUNTER_GROUP_NAMES = {
    "ENDPOINT_SEC": "Endpoint Security",
    "LOG_ANALYSIS": "Log & Event Analysis",
    "NETWORK_VIS": "Network Visibility",
    "IAM": "Identity & Access Management",
    "DATA_INTEGRITY": "Data & Backup Integrity",
    "VULN_MGMT": "Vulnerability & Asset Management",
    "AWARENESS": "Human Factor & Awareness",
    "HARDENING": "Infrastructure Hardening",
    "INCIDENT_RESP": "Incident Response & Forensics",
    "DECEPTION": "Active Defense & Deception",
}

# Mapping of counter requirements (from card footers) to their assigned group
# Now using the normalized group names
COUNTER_REQUIREMENT_TO_GROUP = {
    "endpoint security": "ENDPOINT_SEC",
    "log & event analysis": "LOG_ANALYSIS",
    "network visibility": "NETWORK_VIS",
    "identity & access management": "IAM",
    "data & backup integrity": "DATA_INTEGRITY",
    "vulnerability & asset management": "VULN_MGMT",
    "human factor & awareness": "AWARENESS",
    "infrastructure hardening": "HARDENING",
    "incident response & forensics": "INCIDENT_RESP",
    "active defense & deception": "DECEPTION",
    
    # Fallbacks for any missed during migration
    "edr": "ENDPOINT_SEC",
    "siem integration": "LOG_ANALYSIS",
    "network flow analyzer": "NETWORK_VIS",
}

# Mapping of card slugs to their counter group
# Any card in this list can act as a counter for ANY requirement in that group
CARD_TO_COUNTER_GROUP = {
    "edr-endpoint-detection-response": "ENDPOINT_SEC",
    "endpoint-protection-suite": "ENDPOINT_SEC",
    
    "siem-integration": "LOG_ANALYSIS",
    "log-correlation-engine": "LOG_ANALYSIS",
    "log-normalizer": "LOG_ANALYSIS",
    
    "network-flow-analyzer": "NETWORK_VIS",
    "dns-monitoring-suite": "NETWORK_VIS",
    "packet-capture-pcap": "NETWORK_VIS",
    
    "mfa-enforcement-tool": "IAM",
    "ad-audit-tool": "IAM",
    "privilege-review-audit": "IAM",
    "access-review-platform": "IAM",
    "credential-manager": "IAM",
    "password-auditor": "IAM",
    "mfa-sei-dank": "IAM",
    
    "backup-integrity-checker": "DATA_INTEGRITY",
    "kein-backup-kein-mitleid": "DATA_INTEGRITY",
    "data-loss-prevention-dlp": "DATA_INTEGRITY",
    "secret-scanner": "DATA_INTEGRITY",
    "bitlocker-policy-enforcer": "DATA_INTEGRITY",
    
    "asset-inventory-scanner": "VULN_MGMT",
    "patch-automation": "VULN_MGMT",
    "vulnerability-scanner": "VULN_MGMT",
    
    "awareness-training-plattform": "AWARENESS",
    "defense_phishing_awareness_training": "AWARENESS",
    "soc_defense_awareness_campaign": "AWARENESS",
    "hinter-dir-ein-dreikoepfiger-affe": "AWARENESS",
    
    "hardening-guide": "HARDENING",
    "firewall-rule-optimizer": "HARDENING",
    "network-segmentation-manager": "HARDENING",
    "zero-trust-gateway": "HARDENING",
    "change-management-system": "HARDENING",
    "devsecop-pipeline": "HARDENING",
    "defense_network_segmentation": "HARDENING",
    
    "incident-response-playbooks": "INCIDENT_RESP",
    "soar-plattform": "INCIDENT_RESP",
    "memory-forensics-toolkit": "INCIDENT_RESP",
    "cyrem-krisenubung": "INCIDENT_RESP",
    "purple-team-assessment": "INCIDENT_RESP",
    "ich-kuemmere-mich-drum": "INCIDENT_RESP",
    
    "honeypot-netzwerk": "DECEPTION",
    "threat-intel-feed": "DECEPTION",
    "deception-engine": "DECEPTION",
}


def parse_counter_from_footer(footer: str) -> Optional[str]:
    """Extract counter name from card footer."""
    if not footer:
        return None

    match = re.search(r"Konter:\s*(.+?)(?:\s*$|\s*\|)", footer, re.IGNORECASE)
    if not match:
        return None

    counter_name = match.group(1).strip()
    if counter_name.lower() in ("keine", "none", "-"):
        return None

    return counter_name


def get_counter_group(counter_name: str) -> Optional[str]:
    """Map a counter name to a counter group."""
    return COUNTER_REQUIREMENT_TO_GROUP.get(counter_name.lower().strip())


def can_counter(player_hand: list[dict], counter_name: str) -> bool:
    """Check if player has a card that belongs to the same counter group."""
    if not counter_name:
        return False

    required_group = get_counter_group(counter_name)
    if not required_group:
        # Fallback to direct title match
        counter_lower = counter_name.lower().strip()
        for card in player_hand:
            card_title = card.get("title", "").lower()
            if counter_lower in card_title:
                return True
        return False

    for card in player_hand:
        card_slug = (card.get("slug") or card.get("id", "")).lower()
        if CARD_TO_COUNTER_GROUP.get(card_slug) == required_group:
            return True

    return False


def find_counter_card(player_hand: list[dict], counter_name: str) -> Optional[dict]:
    """Find the matching counter card in player's hand."""
    if not counter_name:
        return None

    required_group = get_counter_group(counter_name)
    if not required_group:
        counter_lower = counter_name.lower().strip()
        for card in player_hand:
            card_title = card.get("title", "").lower()
            if counter_lower in card_title:
                return card
        return None

    for card in player_hand:
        card_slug = (card.get("slug") or card.get("id", "")).lower()
        if CARD_TO_COUNTER_GROUP.get(card_slug) == required_group:
            return card

    return None
