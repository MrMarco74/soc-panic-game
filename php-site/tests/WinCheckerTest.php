<?php
declare(strict_types=1);

class WinCheckerTest {
    public function testMain() {

        // target_completed
        $targetCard = ['text' => ['Stage 0: Initial Access', 'Stage 1: Persistence', 'Stage 2: Exfiltration']];
        $gameState = ['apt_target_card_id' => 'apt_target_x', 'apt_target_stage' => 2, 'round_number' => 3, 'max_rounds' => 8, 'phase' => 'ACTION', 'stats' => []];
        $playerStates = [
            ['role' => 'SOC', 'points' => 50, 'switched_to_apt' => false],
            ['role' => 'APT', 'points' => 20, 'switched_to_apt' => false],
        ];
        $result = WinChecker::checkWin($gameState, $playerStates, $targetCard, 'SOC', ['DEFENSE' => 3, 'TOOL' => 2, 'APT_TOOLS' => 1, 'INSIDER' => 1]);
        assertEqual($result, ['APT', 'target_completed'], 'APT wins when final required stage reached');

        // soc_points_zero
        $gameState2 = ['apt_target_card_id' => null, 'round_number' => 1, 'max_rounds' => 8, 'phase' => 'ACTION', 'stats' => []];
        $playerStates2 = [
            ['role' => 'SOC', 'points' => 0, 'switched_to_apt' => false],
            ['role' => 'APT', 'points' => 10, 'switched_to_apt' => false],
        ];
        $result2 = WinChecker::checkWin($gameState2, $playerStates2, null, 'APT', null);
        assertEqual($result2, ['APT', 'soc_points_zero'], 'APT wins when all SOC points hit zero');

        // apt_points_zero
        $playerStates3 = [
            ['role' => 'SOC', 'points' => 10, 'switched_to_apt' => false],
            ['role' => 'APT', 'points' => 0, 'switched_to_apt' => false],
        ];
        $result3 = WinChecker::checkWin($gameState2, $playerStates3, null, 'SOC', null);
        assertEqual($result3, ['SOC', 'apt_points_zero'], 'SOC wins when all APT points hit zero');

        // apt_decks_empty -> SOC wins
        $playerStates4 = [
            ['role' => 'SOC', 'points' => 10, 'switched_to_apt' => false],
            ['role' => 'APT', 'points' => 10, 'switched_to_apt' => false],
        ];
        $result4 = WinChecker::checkWin($gameState2, $playerStates4, null, 'SOC', ['APT_TOOLS' => 0, 'INSIDER' => 0, 'DEFENSE' => 5, 'TOOL' => 5]);
        assertEqual($result4, ['SOC', 'apt_decks_empty'], 'SOC wins when APT decks empty');

        // apt_stalled
        $gameState5 = ['apt_target_card_id' => null, 'round_number' => 4, 'max_rounds' => 8, 'phase' => 'ACTION', 'stats' => ['apt_stalled_rounds' => 3]];
        $result5 = WinChecker::checkWin($gameState5, $playerStates4, null, 'SOC', ['DEFENSE' => 5, 'TOOL' => 5, 'APT_TOOLS' => 5, 'INSIDER' => 5]);
        assertEqual($result5, ['SOC', 'apt_stalled'], 'SOC wins after APT stalled 3 rounds');

        // survived_all_rounds
        $gameState6 = ['apt_target_card_id' => null, 'round_number' => 8, 'max_rounds' => 8, 'phase' => 'CLEANUP', 'stats' => []];
        $result6 = WinChecker::checkWin($gameState6, $playerStates4, null, 'SOC', ['DEFENSE' => 5, 'TOOL' => 5, 'APT_TOOLS' => 5, 'INSIDER' => 5]);
        assertEqual($result6, ['SOC', 'survived_all_rounds'], 'SOC wins by surviving all rounds');

        // no win condition yet
        $gameState7 = ['apt_target_card_id' => null, 'round_number' => 2, 'max_rounds' => 8, 'phase' => 'ACTION', 'stats' => []];
        $result7 = WinChecker::checkWin($gameState7, $playerStates4, null, 'SOC', ['DEFENSE' => 5, 'TOOL' => 5, 'APT_TOOLS' => 5, 'INSIDER' => 5]);
        assertEqual($result7, null, 'game continues when no win condition met');

        // stage parsing helpers
        $stages = WinChecker::parseStagesFromCard(['Stage 0: Initial Access', 'Stage 1: Persistence (Optional)', 'Stage 2: Exfiltration']);
        assertEqual(count($stages), 3, 'parses three stages');
        assertEqual($stages[1]['optional'], true, 'detects optional stage');
        assertEqual($stages[1]['name'], 'Persistence', 'strips (Optional) marker from name');
        assertEqual(WinChecker::getFinalRequiredStage($stages), 2, 'final required stage skips optional ones');

        assertEqual(WinChecker::parsePointsPerStage('+6 Punkte * Stage'), 6, 'parses points per stage from footer');
        assertEqual(WinChecker::parsePointsPerStage(null), 5, 'defaults to 5 when footer missing');

    }
}