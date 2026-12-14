<?php

declare(strict_types=1);

/**
 * Port of game-backend/app/engine/heuristic_bot.py
 *
 * Pure decision logic — takes the same shaped game_state/player_state
 * views the engine already builds for clients and returns an action dict
 * {'type' => ..., 'data' => [...]}, exactly mirroring the Python version.
 */
final class HeuristicBot
{
    private string $difficulty;

    public function __construct(string $difficulty = 'standard')
    {
        $this->difficulty = mb_strtolower($difficulty);
    }

    /**
     * @param array<string,mixed> $gameState
     * @param array<string,mixed> $playerState
     * @return array{type:string,data:array<string,mixed>}
     */
    public function decideAction(array $gameState, array $playerState): array
    {
        if (!empty($gameState['pending_dice_roll'])) {
            return ['type' => 'dice_roll', 'data' => []];
        }

        $pendingCounter = $gameState['pending_counter'] ?? null;
        if ($pendingCounter && !empty($pendingCounter['is_my_turn'])) {
            return $this->decideCounterAction($playerState, $pendingCounter);
        }

        $phase = $gameState['phase'] ?? null;

        if ($phase === 'SETUP') {
            return $this->decideSetupAction($gameState, $playerState);
        }

        if ($this->difficulty === 'hard') {
            return $this->decideHardAction($gameState, $playerState);
        }

        if ($this->difficulty === 'insane') {
            return $this->decideInsaneAction($gameState, $playerState);
        }

        if ($phase === 'BUDGET') {
            return $this->decideBudgetAction($gameState, $playerState);
        }
        if ($phase === 'ACTION') {
            $subPhase = $gameState['stats']['sub_phase'] ?? 'a';
            return $this->decideActionPhaseAction($gameState, $playerState, $subPhase);
        }
        if ($phase === 'CLEANUP') {
            return ['type' => 'advance_phase', 'data' => []];
        }

        return ['type' => 'advance_phase', 'data' => []];
    }

    private function decideCounterAction(array $playerState, array $counterInfo): array
    {
        $hand = $playerState['hand'] ?? [];
        $counterName = $counterInfo['counter_name'] ?? null;

        if (!$counterName) {
            return ['type' => 'decline_counter', 'data' => []];
        }

        $counterLower = mb_strtolower($counterName);
        foreach ($hand as $card) {
            $title = mb_strtolower($card['title'] ?? '');
            $slug = mb_strtolower($card['slug'] ?? '');
            if (str_contains($title, $counterLower) || str_contains(str_replace('-', ' ', $slug), $counterLower)) {
                return ['type' => 'counter', 'data' => ['card_instance_id' => $card['instance_id']]];
            }
        }

        return ['type' => 'decline_counter', 'data' => []];
    }

    private function decideBudgetAction(array $gameState, array $playerState): array
    {
        $points = $playerState['points'] ?? 0;
        $hand = $playerState['hand'] ?? [];
        $role = $playerState['role'] ?? null;

        if (count($hand) >= 7) {
            return ['type' => 'advance_phase', 'data' => []];
        }

        $playerId = (string)($playerState['player_id'] ?? '');
        $buysThisRound = $gameState['stats']['buys_this_round'][$playerId] ?? 0;
        if ($buysThisRound >= Config::MAX_BUYS_PER_ROUND) {
            return ['type' => 'advance_phase', 'data' => []];
        }

        if (in_array($role, ['APT', 'APT_LLM'], true)) {
            if ($points >= 10) {
                return mt_rand() / mt_getrandmax() < 0.6
                    ? ['type' => 'buy_card', 'data' => ['category' => 'APT_TOOLS']]
                    : ['type' => 'buy_card', 'data' => ['category' => 'INSIDER']];
            }
        } else {
            if ($points >= 15) {
                $rand = mt_rand() / mt_getrandmax();
                return ($points < 40 || $rand < 0.5)
                    ? ['type' => 'buy_card', 'data' => ['category' => 'DEFENSE']]
                    : ['type' => 'buy_card', 'data' => ['category' => 'TOOL']];
            }
        }

        return ['type' => 'advance_phase', 'data' => []];
    }

    private function decideActionPhaseAction(array $gameState, array $playerState, string $subPhase): array
    {
        $role = $playerState['role'] ?? null;
        $hand = $playerState['hand'] ?? [];

        if ($subPhase === 'a') {
            if (in_array($role, ['SOC', 'SOC_LLM'], true)) {
                $defenseCards = array_values(array_filter($hand, fn($c) => ($c['category'] ?? null) === 'DEFENSE'));
                if ($defenseCards && mt_rand() / mt_getrandmax() < 0.7) {
                    return ['type' => 'play_card_facedown', 'data' => ['card_instance_id' => $defenseCards[0]['instance_id']]];
                }
            }
            return ['type' => 'advance_phase', 'data' => []];
        }

        if ($subPhase === 'b') {
            if (in_array($role, ['APT', 'APT_LLM'], true)) {
                $currentStage = $gameState['apt_target_stage'] ?? 0;
                if (empty($gameState['stats']['stage_advanced_this_round']) && mt_rand() / mt_getrandmax() < 0.4) {
                    return ['type' => 'advance_stage', 'data' => ['target_stage' => $currentStage + 1]];
                }
                $attackCards = array_values(array_filter($hand, fn($c) => in_array($c['category'] ?? null, ['APT_TOOLS', 'INSIDER'], true)));
                if ($attackCards) {
                    return ['type' => 'play_card', 'data' => ['card_instance_id' => $attackCards[0]['instance_id']]];
                }
            }
            return ['type' => 'advance_phase', 'data' => []];
        }

        if ($subPhase === 'c') {
            if (in_array($role, ['SOC', 'SOC_LLM'], true)) {
                $playerId = (string)($playerState['player_id'] ?? '');
                $facedown = $gameState['stats']['facedown_cards'][$playerId] ?? [];
                if ($facedown) {
                    return ['type' => 'activate_facedown_card', 'data' => ['card_instance_id' => $facedown[0]['instance_id']]];
                }
                $defenseCards = array_values(array_filter($hand, fn($c) => ($c['category'] ?? null) === 'DEFENSE'));
                if ($defenseCards) {
                    return ['type' => 'play_card', 'data' => ['card_instance_id' => $defenseCards[0]['instance_id']]];
                }
            }
            return ['type' => 'advance_phase', 'data' => []];
        }

        return ['type' => 'advance_phase', 'data' => []];
    }

    private function decideSetupAction(array $gameState, array $playerState): array
    {
        $role = $playerState['role'] ?? null;
        if (in_array($role, ['APT', 'APT_LLM'], true)) {
            $choices = $gameState['apt_target_choices'] ?? [];
            if ($choices) {
                $target = $choices[array_rand($choices)];
                return ['type' => 'apt_choose_target', 'data' => ['target_card_id' => $target['id']]];
            }
        }
        return ['type' => 'advance_phase', 'data' => []];
    }

    private function decideHardAction(array $gameState, array $playerState): array
    {
        $phase = $gameState['phase'] ?? null;
        $role = $playerState['role'] ?? 'APT';
        $playerId = (string)($playerState['player_id'] ?? '');
        $points = $playerState['points'] ?? 0;
        $hand = $playerState['hand'] ?? [];
        $isSoc = in_array($role, ['SOC', 'SOC_LLM'], true);

        if ($phase === 'BUDGET') {
            if (count($hand) >= 5 && $points < 30) {
                return ['type' => 'advance_phase', 'data' => []];
            }
            $buysThisRound = $gameState['stats']['buys_this_round'][$playerId] ?? 0;
            if ($buysThisRound >= Config::MAX_BUYS_PER_ROUND) {
                return ['type' => 'advance_phase', 'data' => []];
            }
            if ($isSoc) {
                if ($points >= 30) {
                    return ['type' => 'buy_card', 'data' => ['category' => 'TOOL']];
                }
                if ($points >= 15) {
                    return ['type' => 'buy_card', 'data' => ['category' => 'DEFENSE']];
                }
            } else {
                if ($points >= 35) {
                    return ['type' => 'buy_card', 'data' => ['category' => 'APT_TOOLS']];
                }
                if ($points >= 20) {
                    return ['type' => 'buy_card', 'data' => ['category' => 'INSIDER']];
                }
                if ($points >= 10) {
                    return ['type' => 'buy_card', 'data' => ['category' => 'APT_TOOLS']];
                }
            }
            return ['type' => 'advance_phase', 'data' => []];
        }

        if ($phase === 'ACTION') {
            $subPhase = $gameState['stats']['sub_phase'] ?? 'a';

            if ($subPhase === 'a' && $isSoc) {
                foreach ($hand as $card) {
                    $title = mb_strtolower($card['title'] ?? '');
                    if (str_contains($title, 'deception') || str_contains($title, 'active defense')) {
                        return ['type' => 'play_card_facedown', 'data' => ['card_instance_id' => $card['instance_id']]];
                    }
                }
                $defenseCards = array_values(array_filter($hand, fn($c) => ($c['category'] ?? null) === 'DEFENSE'));
                if ($defenseCards) {
                    return ['type' => 'play_card_facedown', 'data' => ['card_instance_id' => $defenseCards[0]['instance_id']]];
                }
            }

            if ($subPhase === 'b' && !$isSoc) {
                foreach ($hand as $card) {
                    $id = mb_strtolower($card['id'] ?? '');
                    if (str_contains($id, 'zeroday') && ($gameState['apt_target_stage'] ?? 0) < 5) {
                        return ['type' => 'play_card', 'data' => ['card_instance_id' => $card['instance_id']]];
                    }
                }
                $currentStage = $gameState['apt_target_stage'] ?? 0;
                if (empty($gameState['stats']['stage_advanced_this_round'])) {
                    if ($points > 20 || count($hand) > 3) {
                        return ['type' => 'advance_stage', 'data' => ['target_stage' => $currentStage + 1]];
                    }
                }
                $attackCards = array_values(array_filter($hand, fn($c) => in_array($c['category'] ?? null, ['APT_TOOLS', 'INSIDER'], true)));
                if ($attackCards) {
                    return ['type' => 'play_card', 'data' => ['card_instance_id' => $attackCards[0]['instance_id']]];
                }
            }

            if ($subPhase === 'c' && $isSoc) {
                $facedown = $gameState['stats']['facedown_cards'][$playerId] ?? [];
                if ($facedown) {
                    return ['type' => 'activate_facedown_card', 'data' => ['card_instance_id' => $facedown[0]['instance_id']]];
                }
                $reactiveTools = array_values(array_filter($hand, function ($c) {
                    if (($c['category'] ?? null) !== 'TOOL') {
                        return false;
                    }
                    $title = mb_strtolower($c['title'] ?? '');
                    return str_contains($title, 'response') || str_contains($title, 'forensics');
                }));
                if ($reactiveTools) {
                    return ['type' => 'play_card', 'data' => ['card_instance_id' => $reactiveTools[0]['instance_id']]];
                }
                $defenseCards = array_values(array_filter($hand, fn($c) => ($c['category'] ?? null) === 'DEFENSE'));
                if ($defenseCards) {
                    return ['type' => 'play_card', 'data' => ['card_instance_id' => $defenseCards[0]['instance_id']]];
                }
            }

            return ['type' => 'advance_phase', 'data' => []];
        }

        return ['type' => 'advance_phase', 'data' => []];
    }

    private function decideInsaneAction(array $gameState, array $playerState): array
    {
        $phase = $gameState['phase'] ?? null;
        $playerId = (string)($playerState['player_id'] ?? '');
        $role = $playerState['role'] ?? 'APT';
        $points = $playerState['points'] ?? 0;
        $hand = $playerState['hand'] ?? [];
        $isSoc = in_array($role, ['SOC', 'SOC_LLM'], true);

        if ($phase === 'BUDGET') {
            $buysThisRound = $gameState['stats']['buys_this_round'][$playerId] ?? 0;
            if ($buysThisRound >= 3 || count($hand) >= 7) {
                return ['type' => 'advance_phase', 'data' => []];
            }
            $rand = mt_rand() / mt_getrandmax();
            $cat = $isSoc
                ? ($rand < 0.6 ? 'TOOL' : 'DEFENSE')
                : ($rand < 0.7 ? 'APT_TOOLS' : 'INSIDER');
            if ($points >= 5) {
                return ['type' => 'buy_card', 'data' => ['category' => $cat]];
            }
            return ['type' => 'advance_phase', 'data' => []];
        }

        if ($phase === 'ACTION') {
            $subPhase = $gameState['stats']['sub_phase'] ?? 'a';
            if ($subPhase === 'b' && !$isSoc) {
                $currentStage = $gameState['apt_target_stage'] ?? 0;
                if (empty($gameState['stats']['stage_advanced_this_round']) && $currentStage < 5) {
                    return ['type' => 'advance_stage', 'data' => ['target_stage' => $currentStage + 1]];
                }
            }
            return $this->decideHardAction($gameState, $playerState);
        }

        return ['type' => 'advance_phase', 'data' => []];
    }
}
