# CONTEXT

**Current Task**: Handy-Bughunting auf game.soc-panic.de. Endgame, Kopfbereich,
Anleitung und Einladungs-Overlay sind erledigt, deployed und gepusht.

## Key Decisions
- Testaufbau: Bot-vs-Bot per ActionDispatcher bis zum gewuenschten Zustand
  treiben, Session in sessionStorage setzen, im 390px-iframe pruefen.
  Chrome laesst das Fenster nicht unter ~800px verkleinern.
- Ein nicht fokussierter Tab pausiert requestAnimationFrame UND scrollt
  nicht (scrollTop-Zuweisung bleibt wirkungslos). Beides sind
  Testartefakte, die wie App-Fehler aussehen — beim Testen rAF patchen.
- `.overlay-close { display: none }` gilt absichtlich weiter fuer das
  card-overlay: Wuerfelwurf und Konter duerfen nicht weggetippt werden.
  Nur #invite-overlay bekam sein Kreuz zurueck.

## Next Steps
- Ankersprung der Anleitung (?-Knopf) ist auf echtem Geraet ungeprueft.
- Anleitungstext inhaltlich gegenlesen — aus dem Code abgeleitet.
- CLAUDE.md ist veraltet: game_rules_llm.md gibt es nicht mehr, BUG wird
  auf INSIDER normalisiert (7 statt 8 Kategorien), Mockups/game-backend
  beschreiben nicht mehr die laufende App.

Live-Stand: Cache-Version `20260910-07`.
