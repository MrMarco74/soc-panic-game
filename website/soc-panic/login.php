<?php
// login.php
session_start();
header('Content-Type: text/html; charset=utf-8');

// Tokens laden
$tokens = require __DIR__ . '/tokens.php';

// Token aus URL
$token = $_GET['nfc'] ?? null;

$status = 200;
$message = '';
if (!$token) {
    // Kein Token → freundlicher Fehlerbildschirm (du kannst 400 lassen, aber 200 ist optisch entspannter)
    $status = 400;
    $message = 'DAFUQ?';
} elseif (array_key_exists($token, $tokens)) {
    // gültig → Session + Redirect
    $_SESSION['user'] = $tokens[$token];
    $_SESSION['token'] = $token;

    // Optionaler Szenario-Parameter aus QR / Link
    $scenario = $_GET['scenario'] ?? null;
    if ($scenario !== null && $scenario !== '') {
        $scenario = preg_replace('/[^a-zA-Z0-9_\-]/', '', $scenario);
        $_SESSION['scenario'] = $scenario;
    } else {
        unset($_SESSION['scenario']);
    }

    // Optionaler Tab-Parameter
    $tab = $_GET['tab'] ?? null;
    if ($tab !== null && $tab !== '') {
        // nur erlaubte Zeichen
        $tab = preg_replace('/[^a-zA-Z0-9_\-]/', '', $tab);
        $_SESSION['tab'] = $tab;
    } else {
        unset($_SESSION['tab']); // Standard wird später im Dashboard gesetzt
    }

    // ===============================================================
    //  Löscht eine Sperr-/Flag-Datei, damit Menüpunkte wieder sichtbar sind
    // ===============================================================

    // 🔒 Sicherheit: Einfacher Token, um unbefugtes Löschen zu verhindern
    $expectedToken = "CHANGE_ME_TOKEN";  // <-- anpassen!

    if (isset($_GET['nfc']) && $_GET['nfc'] === $expectedToken) {
        // 🔧 PATH zur Lock-Datei
        $lockFile = "flags/dashboard_lock.txt";

        // Datei löschen
        unlink($lockFile);
    }

    // Weiterleiten ins Dashboard
    header('Location: /dashboard');
    exit;

} else {
    // ungültig → Fehlerbildschirm
    $status = 403;
    $message = 'DAFUQ?';
}

http_response_code($status);
?>
<!DOCTYPE html>
<html lang="de">
<head>
  <meta charset="UTF-8" />
  <title>SOC-PANIC! Login</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <!-- absoluter Pfad → Rewrite-sicher -->
  <link rel="stylesheet" href="/css/base.css">
</head>
<body>
  <div class="content">
    <div>
      <h2><?php echo htmlspecialchars($message ?: ''); ?></h2>
    </div>
  </div>
</body>
</html>
