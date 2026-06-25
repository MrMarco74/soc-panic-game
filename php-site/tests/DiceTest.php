<?php
declare(strict_types=1);

class DiceTest {
    public function testMain() {

        assertEqual(Dice::parseDiceEffect('SOC -2 Punkte'), ['SOC', -2], 'SOC negative points');
        assertEqual(Dice::parseDiceEffect('Bonus +6 Punkte'), ['ACTIVE', 6], 'Bonus positive points');
        assertEqual(Dice::parseDiceEffect('Nichts'), [null, 0], 'Nichts means no effect');
        assertEqual(Dice::parseDiceEffect("SOC \u{2212}2 Punkte"), ['SOC', -2], 'unicode minus sign normalized');
        assertEqual(Dice::parseDiceEffect('APT -3 Punkte'), ['APT', -3], 'APT negative points');
        assertEqual(Dice::parseDiceEffect(null), [null, 0], 'null input means no effect');

        $resolved = Dice::resolveEventDice(['on_1' => 'SOC -2 Punkte', 'on_normal' => 'Nichts', 'on_6' => 'Bonus +6 Punkte'], 1);
        assertEqual($resolved, ['roll' => 1, 'effect_text' => 'SOC -2 Punkte', 'target' => 'SOC', 'points' => -2], 'resolves roll of 1');

        $resolved = Dice::resolveEventDice(['on_1' => 'SOC -2 Punkte', 'on_normal' => 'Nichts', 'on_6' => 'Bonus +6 Punkte'], 6);
        assertEqual($resolved, ['roll' => 6, 'effect_text' => 'Bonus +6 Punkte', 'target' => 'ACTIVE', 'points' => 6], 'resolves roll of 6');

        $resolved = Dice::resolveEventDice(['on_1' => 'SOC -2 Punkte', 'on_normal' => 'Nichts', 'on_6' => 'Bonus +6 Punkte'], 3);
        assertEqual($resolved, ['roll' => 3, 'effect_text' => 'Nichts', 'target' => null, 'points' => 0], 'resolves normal roll');

        $roll = Dice::rollD6();
        assertTrue($roll >= 1 && $roll <= 6, 'rollD6 stays within 1-6');

    }
}