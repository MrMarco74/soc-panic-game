# Dev-Blog: Die Anatomie eines Cyber-Angriffs – KI-Balancing in SOC-PANIC

In diesem Post werfen wir einen Blick hinter die Kulissen unserer neuesten Simulations-Reihe. Wir haben eine lokale KI (Qwen 2.5 14B) in 25 automatisierten Matches gegeneinander antreten lassen (APT vs. SOC). Das Ziel: Die Spielmechanik auf Herz und Nieren prüfen.

## Die Statistik: David gegen Goliath?
Nach 25 intensiven Matches sieht die Bilanz wie folgt aus:
- **APT-Siege**: 64% (16 Spiele)
- **SOC-Siege**: 36% (9 Spiele)

**Das Ergebnis**: Die Angreifer (APT) haben aktuell die Oberhand. Aber warum?

## Das Phänomen der "Blitz-Siege"
Einige Spiele waren bereits nach **einer einzigen Runde** vorbei. In der Cybersicherheit nennen wir das einen "Full Compromise". Die Analyse der Logs zeigt ein spannendes Muster:

### 1. Der "Insider-Rush"
APT hat die Strategie entwickelt, in der ersten Runde massiv "Insider"-Karten zu kaufen. Da diese Karten aktuell noch keine Budget-Kosten verursachen (ein Bug im Backend, den wir "Gratis-Shop" getauft haben), konnte die KI ihr Hand-Limit sofort mit Hochkarätigen Schadenskarten füllen.

### 2. Die Glaskinn-Problematik
SOC startete mit 50 Punkten. Ein APT-Angreifer, der Karten wie *„Abgelaufene Zertifikate“* oder *„Datenbank ohne Passwort“* kombiniert, kann pro Karte bis zu 7 Punkte Schaden anrichten. Bei 7 Handkarten summiert sich das auf über 40 Punkte Schaden in nur einem Zug. SOC hat kaum Zeit, eine "Defense-in-Depth" Strategie aufzubauen.

## Wie SOC dennoch gewinnt: Das "Stalling"
Interessant ist, wie SOC seine 36% Siege einfährt. Fast alle Siege von SOC passierten durch **Stalling**. 
SOC gewinnt nicht, indem es APT besiegt, sondern indem es den Angriff so weit verlangsamt (durch Karten abwerfen oder Phasen blockieren), dass APT drei Runden lang keinen Fortschritt macht. Das ist eine sehr realistische Darstellung von moderner Cyber-Abwehr: Es geht oft nicht darum, den Angreifer zu "vernichten", sondern den Angriff so teuer und mühsam zu machen, dass er aufgegeben wird.

## Geplante Optimierungen (Vorschläge für das nächste Update)
Um ein faires 50/50 Balancing zu erreichen, planen wir folgende Anpassungen:
- **Resilienz-Boost**: Erhöhung der SOC-Startpunkte von 50 auf 100.
- **Wirtschafts-Reform**: Aktivierung der Kartenkosten im Shop. Wer "Insider" nutzt, muss dafür an anderer Stelle (Tools/Targets) sparen.
- **Kauf-Limit**: Ein Deckel von maximal 3 Käufen pro Runde verhindert, dass eine Seite das Spiel in Runde 1 mit Glückstreffern überrollt.

## Fazit der Simulation
Die KI hat uns gnadenlos gezeigt, wo die Löcher in unserer Engine sind. Ohne diese 25 automatisierten Runden hätten menschliche Spieler diesen "Exploit" erst nach Wochen gefunden. Das lokale LLM (Qwen 2.5 14B) hat sich als hervorragender "Stress-Tester" erwiesen, der taktisch klug (und manchmal hinterhältig) agiert.

*Stay tuned für das nächste Balancing-Update!*
