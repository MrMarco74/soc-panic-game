<?php
declare(strict_types=1);

class EffectParserTest {
    public function testMain() {

        $effects = EffectParser::parseStructuredEffects([
            ['type' => 'point_change', 'target' => 'SOC', 'amount' => 13],
        ]);
        assertEqual($effects, [['type' => 'point_change', 'target' => 'SOC', 'amount' => 13]], 'structured point_change');

        $effects = EffectParser::parseStructuredEffects([
            ['type' => 'damage_reduction', 'amount' => 5, 'percent' => 0, 'ongoing' => true],
        ]);
        assertEqual($effects[0]['amount'], 5, 'structured damage_reduction amount');
        assertEqual($effects[0]['ongoing'], true, 'structured damage_reduction ongoing');

        $effects = EffectParser::parseStructuredEffects([['type' => 'unknown_thing', 'foo' => 'bar']]);
        assertEqual($effects[0]['type'], 'raw', 'unknown effect type falls back to raw');

        $effects = EffectParser::parseCardEffects(['SOC verliert 8 Punkte']);
        assertEqual($effects, [['type' => 'point_change', 'target' => 'SOC', 'amount' => -8]], 'regex SOC verliert');

        $effects = EffectParser::parseCardEffects(['APT gewinnt 5 Punkte']);
        assertEqual($effects, [['type' => 'point_change', 'target' => 'APT', 'amount' => 5]], 'regex APT gewinnt');

        $effects = EffectParser::parseCardEffects(['Reduziert den Schaden um 3']);
        assertEqual($effects, [['type' => 'damage_reduction', 'amount' => 3, 'percent' => 0, 'ongoing' => false]], 'regex damage reduction');

        $effects = EffectParser::parseCardEffects(['Verdoppelt die Kosten']);
        assertEqual($effects, [['type' => 'cost_multiplier', 'factor' => 2.0]], 'regex cost doubling');

        $effects = EffectParser::parseCardEffects(['Irrelevanter Text ohne Effekt'], -10);
        assertEqual($effects, [['type' => 'point_change', 'target' => 'SOC', 'amount' => 10]], 'fallback to negative cost');

        $effects = EffectParser::parseCardEffects(['Irrelevanter Text ohne Effekt'], 5);
        assertEqual($effects, [['type' => 'point_change', 'target' => 'SOC', 'amount' => -5]], 'fallback to positive cost');

        assertEqual(EffectParser::parsePointValueFromText(['SOC verliert 12 Punkte']), 12, 'parsePointValueFromText extracts number');
        assertEqual(EffectParser::parsePointValueFromText(['kein Punktwert hier']), null, 'parsePointValueFromText returns null when absent');

    }
}