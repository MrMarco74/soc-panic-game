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
    header('Location: /dashboard'); // funktioniert mit deiner Clean-URL-Regel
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
