<?php
declare(strict_types=1);

class CounterSystemTest {
    public function testMain() {

        assertEqual(CounterSystem::parseCounterFromFooter('Koordinierte Verteidigung | Konter: Endpoint Security'), 'Endpoint Security', 'parses counter name from footer');
        assertEqual(CounterSystem::parseCounterFromFooter('Konter: Keine'), null, 'Keine resolves to null');
        assertEqual(CounterSystem::parseCounterFromFooter(null), null, 'null footer returns null');
        assertEqual(CounterSystem::parseCounterFromFooter('Kein Konter hier'), null, 'no Konter: prefix returns null');

        assertEqual(CounterSystem::getCounterGroup('Endpoint Security'), 'ENDPOINT_SEC', 'maps requirement to group');
        assertEqual(CounterSystem::getCounterGroup('unknown thing'), null, 'unknown requirement has no group');

        $hand = [
            ['id' => 'edr-endpoint-detection-response', 'title' => 'EDR'],
            ['id' => 'some-other-card', 'title' => 'Other'],
        ];
        assertTrue(CounterSystem::canCounter($hand, 'Endpoint Security'), 'hand with matching counter group card can counter');
        assertFalse(CounterSystem::canCounter($hand, 'Identity & Access Management'), 'hand without matching group cannot counter');

        $found = CounterSystem::findCounterCard($hand, 'Endpoint Security');
        assertEqual($found['id'], 'edr-endpoint-detection-response', 'finds the matching counter card');

        assertEqual(CounterSystem::findCounterCard($hand, 'Identity & Access Management'), null, 'no match returns null');

        // Fallback to title substring match when no group mapping exists
        $titleHand = [['id' => 'random-card', 'title' => 'Special Custom Counter Card']];
        assertTrue(CounterSystem::canCounter($titleHand, 'Special Custom Counter Card'), 'falls back to title substring match');

    }
}