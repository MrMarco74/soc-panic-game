<?php
// dashboard.php
session_start();

// Nur mit gültigem Token erlauben
if (!isset($_SESSION['user']) || !isset($_SESSION['token'])) {
    http_response_code(403);
    echo "<h2>Zugriff verweigert.</h2><p>Bitte zuerst über dein NFC-Tag einloggen.</p>";
    exit;
}

$user = htmlspecialchars($_SESSION['user']);
$token = htmlspecialchars($_SESSION['token']);
?>



<!DOCTYPE html>
<html lang="de">
<head>
  <meta charset="UTF-8">
  <title>Willkommen bei SOC-PANIC</title>
  <link rel="stylesheet" href="/css/base.css">
</head>
<body>

<!-- Logout Button -->
<div class="logout">
	<form method="post" action="logout.php">
		<button type="submit">Logout</button>
	</form>
</div>

<!-- Begrüßung -->
<div class="header-block">
	<h1>👋 Willkommen, <?php echo $user; ?>!</h1>
</div>

<!-- Tab Navigation -->
<div class="tabs">
  <button class="tab-btn active" data-tab="anleitung">📘 Anleitung</button>
  <button class="tab-btn" data-tab="socvsapt">📘 SOC vs APT</button>
  <button class="tab-btn" data-tab="aptziele">📘 APT Ziele</button>
  <button class="tab-btn" data-tab="event">⚡ Event / Glitch</button>
  <button class="tab-btn" data-tab="soc">🛡️ SOC Player</button>
  <button class="tab-btn" data-tab="apt">💀 Insider (APT)</button>
  <button class="tab-btn" data-tab="tool">💀 Tool</button>
  <button class="tab-btn" data-tab="management">💀 Management</button>
</div>

<div class="tab-content active" id="anleitung">
</div>

<div class="tab-content" id="socvsapt">
	<h2>SOC vs APT</h2>
	<p>Hierzu teilt man sich in ein SOC Team und einen Angreifer (APT) auf. Ziel des APT Spielers ist es ein vorher ausgewähltes Ziel zu erreichen, was vom SOC Team versucht wird zu verhindern, oder ihn sogar zu identifizieren und festnehmen zu lassen.</p>
	<p>Der APT zieht hierbei aus dem Stapel der &quot;Targets&quot; zwei Zielaufgabenkarten heraus und wählt die für ihn interessantere, welche er verdeckt vor sich legt.</p>
	<p>Weiterhin zieht der APT 5 Karten vom &quot;APT Actions&quot; Stapel.</p>
	<p>Der Punktezähler des APT Spielers wird zum Start auf 10 gestellt, weitere Punkte erhält er durch Abschließen von Schritten in seiner Aufgabenkarte, oder durch Aktionskarten.</p>
	<p>Jede der Zielaufgabenkarten besteht aus mehreren Schritten, wobei jeder Schritt Punkte bringt beim Erreichen. Einige der Schritte sind dabei Optional, bringen aber aufgrund ihres Schweregrades mehr Punkte.</p>
	<p>Sollte der APT bis zum letzten Schritt kommen und diesen Abschließen, ist das Spiel zuende.</p>
	<p>Gewonnen hat dabei die Gruppe, welche mehr Punkte am Ende hat.</p>

	<h3>Inside Job</h3>
	<p>Als zusätzliche Herausforderung, zieht jeder Spieler des SOC-Teams verdeckt eine Karte vom Stapel &quot;Inside Job&quot; und sieht sie sich so an, dass nur er weiß, was dort zu sehen ist und legt sie verdeckt vor sich auf den Tisch.</p>
</div>

<div class="tab-content" id="aptziele">
  <p>Der APT hat die Option, aus drei gezogenen Karten die für ihn attraktivere zu wählen. Jede dieser Karten beinhaltet ein Hauptziel und verschiedene Nebenziele.</p>

  <h3>Beispiel:</h3>

  <article>
    <h4>Smash and Grab</h4>
    <ol>
      <li><strong>Stage 5:</strong> Lösegeld (Optional)</li>
      <li><strong>Stage 4:</strong> Cryptotrojaner</li>
      <li><strong>Stage 3:</strong> Exfil</li>
      <li><strong>Stage 2:</strong> Backdoor (Optional)</li>
      <li><strong>Stage 1:</strong> Recon</li>
      <li><strong>Stage 0:</strong> Infiltration</li>
    </ol>
  </article>

  <article>
    <h4>Money Laundering</h4>
    <ol>
      <li><strong>Stage 5:</strong> Licht aus (Optional)
        <p>Nach erfolgreichem Überweisen von mehreren Millionen auf das eigene Konto sorgt der APT jetzt noch für Verwirrung und verwischt nebenbei seine Spuren.</p>
      </li>
      <li><strong>Stage 4:</strong> Data Manipulation
        <p>Nun noch die notwendigen Systeme finden und so viel rausholen wie möglich.</p>
      </li>
      <li><strong>Stage 3:</strong> Lateral Movement
        <p>Da Banksysteme oftmals nach dem 4-Augen-Prinzip bei größeren Beträgen arbeiten, wird es Zeit, sich um einen weiteren Account zu kümmern.</p>
      </li>
      <li><strong>Stage 2:</strong> Backdoor (Optional)</li>
      <li><strong>Stage 1:</strong> Recon</li>
      <li><strong>Stage 0:</strong> Phishing</li>
    </ol>
  </article>

  <p>Der APT zieht hierbei aus dem Stapel der "Targets" zwei Zielaufgabenkarten heraus und wählt die für ihn interessantere, welche er verdeckt vor sich legt.</p>

  <p>Weiterhin zieht der APT 5 Karten vom "APT Actions" Stapel.</p>

  <p>Der Punktezähler des APT Spielers wird zum Start auf 10 gestellt, weitere Punkte erhält er durch Abschließen von Schritten in seiner Aufgabenkarte oder durch Aktionskarten.</p>

  <p>Jede der Zielaufgabenkarten besteht aus mehreren Schritten, wobei jeder Schritt Punkte bringt beim Erreichen. Einige der Schritte sind dabei optional und bringen aufgrund ihres Schweregrades mehr Punkte.</p>

  <p>Sollte der APT bis zum letzten Schritt kommen und diesen abschließen, ist das Spiel zu Ende.</p>

  <h2>Spielziel</h2>
  <p>Das SOC beendet das Spiel, wenn der APT identifiziert und abgewehrt oder festgenommen wird, was als Gewinn für das SOC zählt, da er keine weiteren Züge machen kann.</p>
  <p>Der APT beendet das Spiel, wenn er das Hauptziel erreicht. Auch wenn er dabei nicht alle Nebenziele erfüllen konnte.</p>
  <p>Gewonnen hat dabei die Gruppe, welche mehr Punkte am Ende hat.</p>
  <p>Dies bedeutet, dass der APT gezwungen ist, auch die Nebenziele möglichst zu erfüllen, während das SOC-Team seinerseits versucht, ihn nicht nur abzuwehren, sondern auch zu identifizieren, um ihn festnehmen zu lassen.</p>

  <hr />

  <h2>Insider</h2>
  <p>Als zusätzliche Herausforderung zieht jeder Spieler des SOC-Teams verdeckt eine Karte vom Stapel "Inside Job" und sieht sie sich so an, dass nur er weiß, was dort zu sehen ist. Die Karte wird verdeckt vor sich auf den Tisch gelegt.</p>
  <p>Der Insider <strong>muss</strong> seine Karte ausspielen, sobald die darauf befindliche Situation eintritt. Macht er dies nicht, werden dem Team am Ende die Kartenkosten von den Gesamtpunkten abgezogen.</p>

  <hr />

  <h2>SOC Player</h2>
  <p>Sehr gut, du bist ein ganz normaler SOC-Mitarbeiter, der sich über die Vielzahl der Prozesse freut, welche seinen ruhigen und ereignislosen 8-Stunden-Job so schön übersichtlich machen.</p>
  <p>Da jeder von euch seine Skills regelmäßig durch Notfallübungen schult, steht ihm eine der folgenden Konter bei Angriffen zur Verfügung:</p>

  <p><em>Hinweis: Pro SOC Player Karte ist nur eine der untenstehenden Optionen abgebildet.</em></p>

  <hr />

  <h2>Insider (APT-Seite)</h2>
  <p>Aha, du bist also die kleine Pestbeule, welche durch eine einmalige Aktion den APT unterstützt. Denk dran: Du kannst die Karte nur einmal nutzen und eine der folgenden Aktionen auslösen, was deinem "Team" dann von den Punkten abgezogen wird. Danach wechselst du auf Seiten des APT und spielst an seiner Seite mit. Deine Karten legst du alle auf den Ablagestapel.</p>
  <p><em>Hinweis: Pro SOC Player Karte ist nur eine davon abgebildet!</em></p>
</div>

<!-- Tab Inhalte -->
<div class="tab-content" id="event">
  <!-- ⚡ Inhalt: Event / Glitch Karten -->
  <div class="card-grid">
    <div class="card card-event">
      <h3>Ich bin wichtig!</h3>
      <p>Ein User hat nach seinem Urlaub festgestellt, dass sein Passwort abgelaufen ist und macht sowohl Incident auf, als auch Stress ...</p>
      <p><strong>-2 Punkte</strong></p>
    </div>

    <div class="card card-event">
      <h3>Private Hardware</h3>
      <p>Da es gerade neue Tastaturen, Webcams und Co. eines bekannten Herstellers gibt, will gefühlt jeder zweite User hier eine Freigabe ...</p>
      <p><strong>-2 Punkte</strong></p>
    </div>

    <div class="card card-event">
      <h3>Katzenvideos und Heimatfilme</h3>
      <p>Bei einer Prüfung wurden einzelne User dabei erwischt, sich stundenlang Katzenvideos und „Heimatfilme“ angesehen zu haben ...</p>
      <p><strong>-2 Punkte</strong></p>
    </div>

    <div class="card card-event">
      <h3>Verlust privater Hardware</h3>
      <p>Einem User ist seine private Hardware abhanden gekommen und er fragt nun treudoof an, ob vielleicht Firmendaten davon betroffen ...</p>
      <p><strong>-2 Punkte</strong></p>
    </div>

    <div class="card card-event">
      <h3>Bastler</h3>
      <p>Da es dem User mit dem Support-Ticket nicht schnell genug ging, hat er selbst an der Hardware herumgeschraubt und wundert sich nun ...</p>
      <p><strong>-2 Punkte</strong></p>
    </div>
  </div>
</div>

<div class="tab-content" id="soc">
  <!-- 🛡️ Inhalt: SOC Player -->
  <div class="card-grid">
    <div class="card card-soc">
      <h3>Rechenzentrumschwenk</h3>
      <p>Da Stromausfälle leider vorkommen, hast du dies durch den Aufbau eines zweiten Rechenzentrums abgefedert.</p>
      <p><strong>Kosten:</strong> 5 Punkte</p>
    </div>

    <div class="card card-soc">
      <h3>WhiteHat Pentester</h3>
      <p>Moment mal! Genau das hast du selbst schon in einem Pentest gemacht und weißt, wie du den Angriff abwehren kannst.</p>
      <p><strong>Kosten:</strong> 10 Punkte</p>
    </div>

    <div class="card card-soc">
      <h3>Kein Backup, kein Mitleid</h3>
      <p>Nichts geht über ein Backup, wo man die Wiederherstellung regelmäßig auch geübt hat. Also her mit den Daten und weiter geht es.</p>
      <p><strong>Kosten:</strong> 20 Punkte</p>
    </div>

    <div class="card card-soc">
      <h3>CYREM</h3>
      <p>Durch regelmäßige Übungen und Überarbeitung der Prozesse ist das Team gut vorbereitet – was aber leider teuer ist.</p>
      <p><strong>Kosten:</strong> 10 Punkte</p>
    </div>

    <div class="card card-soc">
      <h3>PurpleTeam</h3>
      <p>Ein kleines Purple Team wurde gebildet, wo eine Person des SOC-Teams direkt eingebunden ist und intervenieren kann.</p>
      <p><strong>Kosten:</strong> 10 Punkte</p>
    </div>

    <div class="card card-soc">
      <h3>Hinter dir, ein Dreiköpfiger Affe</h3>
      <p>Die Farbe Rot wird durch Orange ausgetauscht und das obere Management damit erst einmal beschäftigt.</p>
      <p><strong>Kosten:</strong> 5 Punkte</p>
    </div>
  </div>
</div>

<div class="tab-content" id="apt">
  <!-- 💀 Inhalt: Insider / APT -->
  <div class="card-grid">
    <div class="card card-apt">
      <h3>rm -rf /var/log/</h3>
      <p>Die Logdatenquellen sind von dir korrumpiert worden und das SOC-Team verliert 10 Punkte, um von den Logdaten zu retten, was noch zu retten ist.</p>
      <p><strong>Kontermöglichkeit:</strong> Kein Backup, kein Mitleid</p>
    </div>

    <div class="card card-apt">
      <h3>Licht aus!</h3>
      <p>Da bist du doch versehentlich an den Hauptschalter im Rechenzentrum gekommen ... das SOC-Team muss eine Runde aussetzen.</p>
      <p><strong>Kontermöglichkeit:</strong> Kein Backup, kein Mitleid</p>
    </div>

    <div class="card card-apt">
      <h3>Prozessmuffel</h3>
      <p>Prozesse sind doof und nerven – dadurch bremst du dein Team aus, welches dadurch in dieser Runde zu nichts kommt.</p>
      <p><strong>Kontermöglichkeit:</strong> CYREM</p>
    </div>

    <div class="card card-apt">
      <h3>RedTeam</h3>
      <p>Der Bundesbank liegt viel daran, mal so richtig auf den Putz zu hauen … du sorgst für Chaos und Ablenkung.</p>
      <p><strong>Kontermöglichkeit:</strong> Purple Team</p>
    </div>

    <div class="card card-apt">
      <h3>KPI Terror</h3>
      <p>Das obere Management verlangt neue KPIs. Das SOC-Team analysiert nun Daten, die für den Vorfall nutzlos sind.</p>
      <p><strong>Kontermöglichkeit:</strong> Hinter dir, ein Dreiköpfiger Affe</p>
    </div>

    <div class="card card-apt">
      <h3>Gebraucht Geräte</h3>
      <p>Flyer mit QR-Codes führen zu einem „Gebrauchtgeräte-Kauf“ – plötzlich hat jemand einen Admin-Account.</p>
      <p><strong>Kontermöglichkeit:</strong> MFA sei Dank</p>
    </div>

    <div class="card card-apt">
      <h3>NPM Wurm</h3>
      <p>Ein infiziertes NPM-Package breitet sich im Netzwerk aus. Das SOC-Team muss nun doppelt reagieren.</p>
      <p><strong>Kontermöglichkeit:</strong> DevSecOP</p>
    </div>
  </div>
</div>

<div class="tab-content" id="tool">
  <p>Von diesem Kartenstapel werden zu Anfang die ersten 3 Karten verdeckt vom SOC-Lead gezogen. Die darauf befindlichen Tools stellen das Basisset seiner Spielkarten dar.</p>
  <p>Jede weitere Karte, die im Rahmen des Spielverlaufs gezogen wird, muss entweder mit Punkten gekauft werden oder endet auf dem Ablagestapel.</p>
</div>

<div class="tab-content" id="management">
  <p>Ein kleiner, aber durchaus gemeiner Kartenstapel, welcher von beiden Seiten genutzt werden kann. Für den APT sind die Karten sehr teuer — stellen sie doch oftmals ein kurzfristiges disruptives Element dar, welches geschickt eingesetzt, vom SOC-Team sich aber zu einem Vorteil entwickeln könnte.</p>
</div>

<!-- Tabs Script -->
<script>
document.addEventListener("DOMContentLoaded", () => {
  const btns = document.querySelectorAll(".tab-btn");
  const tabs = document.querySelectorAll(".tab-content");

  function activate(id) {
    btns.forEach(b => b.classList.toggle("active", b.dataset.tab === id));
    tabs.forEach(t => {
      t.classList.toggle("active", t.id === id);
      t.style.display = (t.id === id) ? "block" : "none";
      t.style.visibility = (t.id === id) ? "visible" : "hidden";
    });
    history.replaceState(null, "", "#" + id);
  }

  btns.forEach(b => b.addEventListener("click", () => activate(b.dataset.tab)));

  const fromHash = location.hash && document.getElementById(location.hash.substring(1));
  activate(fromHash ? fromHash.id : (btns[0]?.dataset.tab || "tab-event"));
});
</script>

</body>
</html>
