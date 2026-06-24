<?php

declare(strict_types=1);

/**
 * Port of game-backend/app/engine/win_checker.py
 *
 * Player state arrays are expected to carry a 'role' key (the player's
 * role already joined in by the caller, since PHP has no ORM relationship
 * loading) in addition to 'points' and 'switched_to_apt'.
 */
final class WinChecker
{
    /** @param array<int,string> $cardText @return array<int,array{index:int,name:string,optional:bool}> */
    public static function parseStagesFromCard(array $cardText): array
    {
        $stages = [];
        foreach ($cardText as $line) {
            if (preg_match('/^Stage\s+(\d+):\s*(.+)$/iu', $line, $m)) {
                $stageIdx = (int)$m[1];
                $stageName = trim($m[2]);
                $optional = stripos($stageName, '(Optional)') !== false;
                $cleanName = trim((string)preg_replace('/\s*\(Optional\)\s*/iu', '', $stageName));
                $stages[] = ['index' => $stageIdx, 'name' => $cleanName, 'optional' => $optional];
            }
        }
        usort($stages, fn($a, $b) => $a['index'] <=> $b['index']);
        return $stages;
    }

    /** @param array<int,array{index:int,name:string,optional:bool}> $stages */
    public static function getFinalRequiredStage(array $stages): int
    {
        $required = array_values(array_filter($stages, fn($s) => !$s['optional']));
        if (!$required) {
            $indices = array_column($stages, 'index');
            return $indices ? max($indices) : 0;
        }
        return max(array_column($required, 'index'));
    }

    public static function parsePointsPerStage(?string $footer): int
    {
        if (!$footer) {
            return 5;
        }
        if (preg_match('/\+?(\d+)\s*Punkte?\s*\*?\s*Stage/u', $footer, $m)) {
            return (int)$m[1];
        }
        return 5;
    }

    /**
     * @param array<string,mixed> $gameState keys: round_number, max_rounds, phase, apt_target_stage, apt_target_card_id, stats
     * @param array<int,array<string,mixed>> $playerStates each: points, switched_to_apt, role
     * @param array<string,mixed>|null $targetCard keys: text (array of lines)
     * @param array<string,int>|null $decks category => remaining count
     * @return array{0:string,1:string}|null [winner, reason] or null
     */
    public static function checkWin(
        array $gameState,
        array $playerStates,
        ?array $targetCard = null,
        ?string $activePlayerRole = null,
        ?array $decks = null
    ): ?array {
        $socPlayers = array_values(array_filter(
            $playerStates,
            fn($ps) => !($ps['switched_to_apt'] ?? false) && self::baseRole($ps['role'] ?? '') !== 'APT'
        ));
        $aptPlayers = array_values(array_filter(
            $playerStates,
            fn($ps) => ($ps['switched_to_apt'] ?? false) || self::baseRole($ps['role'] ?? '') === 'APT'
        ));

        if ($targetCard && !empty($gameState['apt_target_card_id'])) {
            $stages = self::parseStagesFromCard($targetCard['text'] ?? []);
            $finalStage = self::getFinalRequiredStage($stages);
            if (($gameState['apt_target_stage'] ?? 0) >= $finalStage && $finalStage > 0) {
                return ['APT', 'target_completed'];
            }
        }

        $allSocZero = $socPlayers ? self::allLteZero($socPlayers) : false;
        $allAptZero = $aptPlayers ? self::allLteZero($aptPlayers) : false;

        if ($allSocZero && $allAptZero) {
            return $activePlayerRole === 'APT' ? ['SOC', 'apt_points_zero'] : ['APT', 'soc_points_zero'];
        }
        if ($allSocZero && $socPlayers) {
            return ['APT', 'soc_points_zero'];
        }
        if ($allAptZero && $aptPlayers) {
            return ['SOC', 'apt_points_zero'];
        }

        if ($decks !== null) {
            $socDeckCategories = ['DEFENSE', 'TOOL'];
            $aptDeckCategories = ['APT_TOOLS', 'INSIDER'];

            $socDecksEmpty = true;
            foreach ($socDeckCategories as $c) {
                if (($decks[$c] ?? 0) !== 0) {
                    $socDecksEmpty = false;
                    break;
                }
            }
            $aptDecksEmpty = true;
            foreach ($aptDeckCategories as $c) {
                if (($decks[$c] ?? 0) !== 0) {
                    $aptDecksEmpty = false;
                    break;
                }
            }

            if ($aptDecksEmpty && $aptPlayers) {
                return ['SOC', 'apt_decks_empty'];
            }
            if ($socDecksEmpty && $socPlayers) {
                return ['APT', 'soc_decks_empty'];
            }
        }

        $stats = $gameState['stats'] ?? [];
        $aptStalled = $stats['apt_stalled_rounds'] ?? 0;
        if ($aptStalled >= 3 && $socPlayers) {
            return ['SOC', 'apt_stalled'];
        }

        if (
            ($gameState['round_number'] ?? 0) >= ($gameState['max_rounds'] ?? Config::MAX_ROUNDS)
            && ($gameState['phase'] ?? '') === 'CLEANUP'
        ) {
            return ['SOC', 'survived_all_rounds'];
        }

        return null;
    }

    /** @param array<int,array<string,mixed>> $players */
    private static function allLteZero(array $players): bool
    {
        foreach ($players as $p) {
            if (($p['points'] ?? 0) > 0) {
                return false;
            }
        }
        return true;
    }

    private static function baseRole(string $role): string
    {
        if ($role === 'APT_LLM') {
            return 'APT';
        }
        if ($role === 'SOC_LLM') {
            return 'SOC';
        }
        return $role;
    }
}
