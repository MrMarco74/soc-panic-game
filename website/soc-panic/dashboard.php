<?php
// dashboard.php
session_start();

if (!isset($_SESSION['user']) || !isset($_SESSION['token'])) {
  http_response_code(403);
  echo "<h2>Zugriff verweigert.</h2><p>Bitte zuerst über dein NFC-Tag einloggen.</p>";
  exit;
}

$user = htmlspecialchars($_SESSION['user'], ENT_QUOTES, 'UTF-8');
$token = htmlspecialchars($_SESSION['token'], ENT_QUOTES, 'UTF-8');
$scenarioId = $_GET['cyrem'] ?? ($_SESSION['scenario'] ?? null);

// Security: Nur erlaubte Zeichen, verhindert XSS / Code Injection
if ($scenarioId !== null) {
  // CYREM-IDs bestehen aus Buchstaben, Zahlen und Unterstrichen
  $scenarioId = preg_replace('/[^a-zA-Z0-9_\-]/', '', $scenarioId);

  // zusätzlich HTML-Escaping für Ausgabe
  $scenarioId = htmlspecialchars($scenarioId, ENT_QUOTES, 'UTF-8');
}

if (isset($_GET['clear_scenario'])) {
  unset($_SESSION['scenario']);
}

$tab = $_GET['tab'] ?? ($_SESSION['tab'] ?? 'tab-news');
$tab = preg_replace('/[^a-zA-Z0-9_\-]/', '', $tab);
?>

<?php
// Anti-Caching HTTP Header
header("Cache-Control: no-store, no-cache, must-revalidate, max-age=0");
header("Cache-Control: post-check=0, pre-check=0", false);
header("Pragma: no-cache");
header("Expires: 0");
?>

<!DOCTYPE html>
<html lang="de">

<head>
  <meta charset="UTF-8" />
  <title>Willkommen bei SOC-PANIC</title>
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <!-- No Cache / Always Fresh -->
  <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
  <meta http-equiv="Pragma" content="no-cache">
  <meta http-equiv="Expires" content="0">
  <meta http-equiv="X-UA-Compatible" content="IE=edge">
  <link rel="stylesheet" href="/css/base.css?v=<?php echo time(); ?>" />
  <link rel="stylesheet" href="/css/rules.css?v=<?php echo time(); ?>" />
  <link rel="stylesheet" href="/css/cards.css?v=<?php echo time(); ?>" />
</head>

<body id='top'>
  <div class="logout">
    <form method="post" action="logout.php">
      <button type="submit">Logout</button>
    </form>
  </div>

  <div class="header-block">
    <img src="/images/socpanic_logo_small.png" class="header-logo header-logo-left" alt="SOC PANIC Logo">

    <h1>👋 Willkommen, <?php echo $user; ?>!</h1>

    <img src="/images/socpanic_logo_small.png" class="header-logo header-logo-right" alt="SOC PANIC Logo">
  </div>

  <div class="tabs">
    <button class="tab-btn active" data-tab="tab-news">📡 News</button>
    <button class="tab-btn" data-tab="tab-rules">📜 Regeln</button>
    <button class="tab-btn" data-tab="tab-cheatsheet">📝 Cheat Sheet</button>
    <span class="tab-sep-glow"></span>
    <button class="tab-btn" data-tab="tab-apt">💀 APT</button>
    <button class="tab-btn" data-tab="tab-apttarget">🎯 APT Target</button>
    <span class="tab-sep-glow"></span>
    <button class="tab-btn" data-tab="tab-apttools">💣 APT Tools</button>
    <button class="tab-btn" data-tab="tab-event">⚡ Event / Glitch</button>
    <button class="tab-btn" data-tab="tab-soc">🛡️ Defense</button>
    <button class="tab-btn" data-tab="tab-insider">🕵️ Insider / Bug</button>
    <button class="tab-btn" data-tab="tab-tool">🔧 Tool</button>
    <button class="tab-btn" data-tab="tab-management">👔 Management</button>
    <span class="tab-sep-glow"></span>
    <button class="tab-btn" data-tab="tab-cyrem-overview">📚 CYREM Übersicht</button>
    <button class="tab-btn" data-tab="tab-cyrem-detail">🎓 CYREM Training</button>
    <span class="tab-sep-glow"></span>
    <button class="tab-btn" data-tab="tab-about">ℹ️ About</button>
  </div>

  <div class="tab-content active" id="tab-news">
    <?php include "news.html"; ?>
  </div>

  <div class="tab-content" id="tab-apt">
    <p>Der APT hat die Option, aus zwei gezogenen Karten die für ihn attraktivere zu wählen, welche er verdeckt vor sich
      legt.</p>
    <p>Jede dieser Karten beinhaltet ein Hauptziel und verschiedene Nebenziele.</p>
    <p>Weiterhin zieht der APT 5 Karten vom "APT Actions" Stapel.</p>
    <p>Der Punktezähler des APT Spielers wird zum Start auf 10 gestellt, weitere Punkte erhält er durch Abschließen von
      Schritten in seiner Aufgabenkarte oder durch Aktionskarten.</p>
    <p>Jede der Zielaufgabenkarten besteht aus mehreren Schritten, wobei jeder Schritt Punkte bringt beim Erreichen.
      Einige der Schritte sind dabei optional und bringen aufgrund ihres Schweregrades mehr Punkte.</p>
    <p>Sollte der APT bis zum letzten Schritt kommen und diesen abschließen, ist das Spiel zu Ende.</p>
  </div>

  <div class="tab-content" id="tab-rules">
    <?php include "rules.html"; ?>
  </div>


  <div class="tab-content" id="tab-cheatsheet">
    <?php include "cheatsheet.html"; ?>
  </div>

  <div class="tab-content" id="tab-apttarget">
    <?php include "categories_output/apt_targets.html"; ?>
  </div>

  <div class="tab-content" id="tab-apttools">
    <?php include "categories_output/apt_tools.html"; ?>
  </div>

  <div class="tab-content" id="tab-event">
    <?php include "categories_output/event.html"; ?>
  </div>

  <div class="tab-content" id="tab-soc">
    <p>Sehr gut, du bist ein ganz normaler SOC-Mitarbeiter, der sich über die Vielzahl der Prozesse freut, welche seinen
      ruhigen und ereignislosen 8-Stunden-Job so schön übersichtlich machen.</p>
    <p>Da jeder von euch seine Skills regelmäßig durch Notfallübungen schult, steht ihm eine der folgenden Konter bei
      Angriffen zur Verfügung:</p>

    <p><em>Hinweis: Pro SOC Player Karte ist nur eine der untenstehenden Optionen abgebildet.</em></p>

    <?php include "categories_output/defense.html"; ?>
  </div>

  <div class="tab-content" id="tab-insider">
    <p>Aha, du bist also die kleine Wanze, welche durch eine einmalige Aktion den APT unterstützt. Denk dran: Du kannst
      die Karte nur einmal nutzen und eine der folgenden Aktionen auslösen, was deinem "Team" dann von den Punkten
      abgezogen wird. Danach wechselst du auf Seiten des APT und spielst an seiner Seite mit. Deine Karten legst du alle
      auf den Ablagestapel.</p>
    <p><em>Hinweis: Pro SOC Player Karte ist nur eine davon abgebildet!</em></p>

    <?php include "categories_output/insider.html"; ?>
  </div>

  <div class="tab-content" id="tab-tool">
    <p>Von diesem Kartenstapel werden zu Anfang die ersten 3 Karten verdeckt vom SOC-Lead gezogen. Die darauf
      befindlichen Tools stellen das Basisset seiner Spielkarten dar.</p>
    <p>Jede weitere Karte, die im Rahmen des Spielverlaufs gezogen wird, muss entweder mit Punkten gekauft werden oder
      endet auf dem Ablagestapel.</p>

    <?php include "categories_output/tools.html"; ?>
  </div>

  <div class="tab-content" id="tab-management">
    <p>Ein kleiner, aber durchaus gemeiner Kartenstapel, welcher von beiden Seiten genutzt werden kann. Für den APT sind
      die Karten sehr teuer — stellen sie doch oftmals ein kurzfristiges disruptives Element dar, welches geschickt
      eingesetzt, vom SOC-Team sich aber zu einem Vorteil entwickeln könnte.</p>

    <?php include "categories_output/management.html"; ?>
  </div>

  <div class="tab-content" id="tab-cyrem-overview">
    <?php include "categories_output/cyrem_overview.html"; ?>
  </div>

  <div id="tab-cyrem-detail" class="tab-content">
    <?php
    if ($scenarioId) {
      $file = __DIR__ . "/categories_output/cyrem_detail_" . $scenarioId . ".html";

      if (file_exists($file)) {
        echo '<a href="#tab-cyrem-overview" class="back-btn">← Zur Übersicht</a>';
        include $file;
      } else {
        echo "<p>Unbekanntes Training.</p>";
      }
    }
    ?>
  </div>


  <div class="tab-content" id="tab-about">
    <div class="about-container">
      <img src="/images/stresserbse_big.png" alt="Stresserbse" class="about-image">
      <div class="about-text">
        <p>Initiale Umsetzung durch Marco Frischkorn in 2025.</p>
        <p>Mein Dank geht an:</p>
        <ul>
          <li>Die Kollegen:innen von ITDS.</br>Ohne euch wäre der Job nur halb so schön und dank eurem Verständnis und
            Beistand, komme ich mit meiner Parkinson Erkrankung besser zurecht.</li>
          <li>Insbesondere die Kollegen:innen vom Vuln-Team,</br>welche mich auffangen wenn ich in einer Downphase bin
            und mir dann in den Hintern treten, damit ich aufhöre Mimimi zu singen.</li>
          <li>Meiner Familie die mir den notwendig Halt gibt.</li>
          <li>Meinem Sohn, der mir alten Hasen beim Webdesign noch was zeigen konnte.</li>
          <li>Meinen Brö, der für mich mehr als nur ein Freund ist.</br>Ey du Berliner Zecke, mach nen Portal, beweg
            deinen Arsch hierher und bring Bier mit!</li>
        </ul>
      </div>
    </div>
  </div>

  <div id="imageModal" class="lightbox-modal">
    <span class="lightbox-close">&times;</span>
    <img class="lightbox-content" id="modalImg" alt="Großansicht">
  </div>

  <script>
    document.addEventListener("DOMContentLoaded", () => {
      const modal = document.getElementById("imageModal");
      const modalImg = document.getElementById("modalImg");
      const closeBtn = document.querySelector(".lightbox-close");

      // Event Delegation: Überwacht Klicks auf der ganzen Seite
      document.body.addEventListener('click', function (e) {
        // Prüfen: Hat das geklickte Element die Klasse 'zoomable'?
        if (e.target && e.target.classList.contains('zoomable')) {
          console.log("Bild geklickt:", e.target.src); // Debugging für F12 Konsole

          modal.style.display = "block";

          // Nimmt das große Bild aus 'data-full' oder als Fallback das kleine 'src'
          modalImg.src = e.target.getAttribute('data-full') || e.target.src;
        }

        // Schließen, wenn man neben das Bild (auf den dunklen Hintergrund) klickt
        if (e.target === modal) {
          modal.style.display = "none";
        }
      });

      // Schließen per X-Button
      if (closeBtn) {
        closeBtn.onclick = function () {
          modal.style.display = "none";
        }
      }

      // Schließen per ESC-Taste (Tastatur-Support)
      document.addEventListener('keydown', function (event) {
        if (event.key === "Escape") {
          modal.style.display = "none";
        }
      });
    });
  </script>
  <script>
    document.addEventListener("DOMContentLoaded", () => {
      const btns = document.querySelectorAll(".tab-btn");
      const tabs = document.querySelectorAll(".tab-content");

      function activate(id) {
        btns.forEach(b => b.classList.toggle("active", b.dataset.tab === id));
        tabs.forEach(t => t.classList.toggle("active", t.id === id));
        try { history.replaceState(null, "", "?tab=" + id); } catch (e) { }
      }

      // PHP übergibt den Tab-Wert
      const phpTab = "<?php echo $tab; ?>";

      // Falls ein Szenario übergeben wurde → CYREM Detail Tab im Hintergrund bevorzugen
      const hasScenario = "<?php echo (!empty($scenarioId) ? '1' : '0'); ?>";

      // Logik:
      // 1. Falls explizit ?tab= gesetzt → immer bevorzugt
      // 2. Wenn kein ?tab= aber scenario gesetzt → tab-cyrem-detail
      // 3. Falls weder noch → Default tab-news
      let initialTab = "tab-news";

      if (phpTab !== "" && document.getElementById(phpTab)) {
        initialTab = phpTab;
      } else if (hasScenario === "1") {
        initialTab = "tab-cyrem-detail";
      }

      activate(initialTab);

      // Klick auf Buttons
      btns.forEach(b => b.addEventListener("click", () => activate(b.dataset.tab)));
    });
  </script>



</body>

</html>