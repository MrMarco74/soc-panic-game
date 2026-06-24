<?php

declare(strict_types=1);

/**
 * Port of game-backend/app/engine/counter_system.py
 */
final class CounterSystem
{
    public const COUNTER_GROUP_NAMES = [
        'ENDPOINT_SEC' => 'Endpoint Security',
        'LOG_ANALYSIS' => 'Log & Event Analysis',
        'NETWORK_VIS' => 'Network Visibility',
        'IAM' => 'Identity & Access Management',
        'DATA_INTEGRITY' => 'Data & Backup Integrity',
        'VULN_MGMT' => 'Vulnerability & Asset Management',
        'AWARENESS' => 'Human Factor & Awareness',
        'HARDENING' => 'Infrastructure Hardening',
        'INCIDENT_RESP' => 'Incident Response & Forensics',
        'DECEPTION' => 'Active Defense & Deception',
    ];

    public const COUNTER_REQUIREMENT_TO_GROUP = [
        'endpoint security' => 'ENDPOINT_SEC',
        'log & event analysis' => 'LOG_ANALYSIS',
        'network visibility' => 'NETWORK_VIS',
        'identity & access management' => 'IAM',
        'data & backup integrity' => 'DATA_INTEGRITY',
        'vulnerability & asset management' => 'VULN_MGMT',
        'human factor & awareness' => 'AWARENESS',
        'infrastructure hardening' => 'HARDENING',
        'incident response & forensics' => 'INCIDENT_RESP',
        'active defense & deception' => 'DECEPTION',

        'edr' => 'ENDPOINT_SEC',
        'siem integration' => 'LOG_ANALYSIS',
        'network flow analyzer' => 'NETWORK_VIS',
    ];

    public const CARD_TO_COUNTER_GROUP = [
        'edr-endpoint-detection-response' => 'ENDPOINT_SEC',
        'endpoint-protection-suite' => 'ENDPOINT_SEC',

        'siem-integration' => 'LOG_ANALYSIS',
        'log-correlation-engine' => 'LOG_ANALYSIS',
        'log-normalizer' => 'LOG_ANALYSIS',

        'network-flow-analyzer' => 'NETWORK_VIS',
        'dns-monitoring-suite' => 'NETWORK_VIS',
        'packet-capture-pcap' => 'NETWORK_VIS',

        'mfa-enforcement-tool' => 'IAM',
        'ad-audit-tool' => 'IAM',
        'privilege-review-audit' => 'IAM',
        'access-review-platform' => 'IAM',
        'credential-manager' => 'IAM',
        'password-auditor' => 'IAM',
        'mfa-sei-dank' => 'IAM',

        'backup-integrity-checker' => 'DATA_INTEGRITY',
        'kein-backup-kein-mitleid' => 'DATA_INTEGRITY',
        'data-loss-prevention-dlp' => 'DATA_INTEGRITY',
        'secret-scanner' => 'DATA_INTEGRITY',
        'bitlocker-policy-enforcer' => 'DATA_INTEGRITY',

        'asset-inventory-scanner' => 'VULN_MGMT',
        'patch-automation' => 'VULN_MGMT',
        'vulnerability-scanner' => 'VULN_MGMT',

        'awareness-training-plattform' => 'AWARENESS',
        'defense_phishing_awareness_training' => 'AWARENESS',
        'soc_defense_awareness_campaign' => 'AWARENESS',
        'hinter-dir-ein-dreikoepfiger-affe' => 'AWARENESS',

        'hardening-guide' => 'HARDENING',
        'firewall-rule-optimizer' => 'HARDENING',
        'network-segmentation-manager' => 'HARDENING',
        'zero-trust-gateway' => 'HARDENING',
        'change-management-system' => 'HARDENING',
        'devsecop-pipeline' => 'HARDENING',
        'defense_network_segmentation' => 'HARDENING',

        'incident-response-playbooks' => 'INCIDENT_RESP',
        'soar-plattform' => 'INCIDENT_RESP',
        'memory-forensics-toolkit' => 'INCIDENT_RESP',
        'cyrem-krisenubung' => 'INCIDENT_RESP',
        'purple-team-assessment' => 'INCIDENT_RESP',
        'ich-kuemmere-mich-drum' => 'INCIDENT_RESP',

        'honeypot-netzwerk' => 'DECEPTION',
        'threat-intel-feed' => 'DECEPTION',
        'deception-engine' => 'DECEPTION',
    ];

    public static function parseCounterFromFooter(?string $footer): ?string
    {
        if (!$footer) {
            return null;
        }
        if (!preg_match('/Konter:\s*(.+?)(?:\s*$|\s*\|)/iu', $footer, $m)) {
            return null;
        }
        $counterName = trim($m[1]);
        if (in_array(mb_strtolower($counterName), ['keine', 'none', '-'], true)) {
            return null;
        }
        return $counterName;
    }

    public static function getCounterGroup(string $counterName): ?string
    {
        return self::COUNTER_REQUIREMENT_TO_GROUP[mb_strtolower(trim($counterName))] ?? null;
    }

    /** @param array<int,array<string,mixed>> $playerHand */
    public static function canCounter(array $playerHand, ?string $counterName): bool
    {
        if (!$counterName) {
            return false;
        }
        $requiredGroup = self::getCounterGroup($counterName);
        if (!$requiredGroup) {
            $counterLower = mb_strtolower(trim($counterName));
            foreach ($playerHand as $card) {
                if (str_contains(mb_strtolower($card['title'] ?? ''), $counterLower)) {
                    return true;
                }
            }
            return false;
        }
        foreach ($playerHand as $card) {
            $slug = mb_strtolower($card['slug'] ?? $card['id'] ?? '');
            if ((self::CARD_TO_COUNTER_GROUP[$slug] ?? null) === $requiredGroup) {
                return true;
            }
        }
        return false;
    }

    /**
     * @param array<int,array<string,mixed>> $playerHand
     * @return array<string,mixed>|null
     */
    public static function findCounterCard(array $playerHand, ?string $counterName): ?array
    {
        if (!$counterName) {
            return null;
        }
        $requiredGroup = self::getCounterGroup($counterName);
        if (!$requiredGroup) {
            $counterLower = mb_strtolower(trim($counterName));
            foreach ($playerHand as $card) {
                if (str_contains(mb_strtolower($card['title'] ?? ''), $counterLower)) {
                    return $card;
                }
            }
            return null;
        }
        foreach ($playerHand as $card) {
            $slug = mb_strtolower($card['slug'] ?? $card['id'] ?? '');
            if ((self::CARD_TO_COUNTER_GROUP[$slug] ?? null) === $requiredGroup) {
                return $card;
            }
        }
        return null;
    }
}
