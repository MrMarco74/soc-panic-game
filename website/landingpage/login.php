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
  // Kein Token → Normaler Portal-Modus
  if (isset($_SESSION['user'])) {
    $message = '👋 Willkommen zurück, ' . htmlspecialchars($_SESSION['user']) . '!';
  }
} elseif (array_key_exists($token, $tokens)) {
  // gültig → Session setzen, aber KEIN Redirect mehr
  $_SESSION['user'] = $tokens[$token];
  $_SESSION['token'] = $token;
  $message = '✅ Login erfolgreich! Willkommen, ' . htmlspecialchars($tokens[$token]) . '.';
} else {
  // ungültig → Fehlerbildschirm
  $status = 403;
  $message = '❌ DAFUQ? Ungültiger Token.';
}

http_response_code($status);
?>
<!DOCTYPE html>
<html lang="de">

<head>
  <meta charset="UTF-8" />
  <title>SOC-PANIC! Portal</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <link rel="stylesheet" href="/css/base.css">
  <style>
    /* Mobile Redesign Overrides */
    body {
      background: #000 url("/images/buttons/background.png") no-repeat center center fixed !important;
      background-size: cover !important;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      align-items: center;
      min-height: 100vh;
    }

    body::before {
      display: none !important;
    }

    .portal-container {
      width: 100%;
      max-width: 500px;
      padding: 20px;
      box-sizing: border-box;
    }

    .portal-header {
      text-align: center;
      margin-bottom: 30px;
    }

    .portal-header h1 {
      font-size: 1.8rem;
      color: #fff;
      text-shadow: 0 0 15px rgba(255, 68, 68, 0.8);
      margin: 0;
    }

    .status-msg {
      margin-top: 10px;
      font-size: 0.9rem;
      font-weight: bold;
    }

    .tile-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 20px;
    }

    .tile {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      background: #0a0a0a;
      border: 2px solid #333;
      border-radius: 20px;
      padding: 15px;
      text-decoration: none;
      transition: all 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275);
      aspect-ratio: 1 / 1;
      box-shadow: 0 4px 15px rgba(0, 0, 0, 0.5);
      width: 100%;
      box-sizing: border-box;
      overflow: hidden;
    }

    .tile:active {
      transform: scale(0.92);
      background: #111;
    }

    .tile img {
      width: 90%;
      height: 50%;
      object-fit: contain;
      margin-bottom: 8px;
    }

    .tile span {
      color: #ccc;
      font-size: 0.75rem;
      text-align: center;
      font-weight: 600;
      line-height: 1.2;
      display: block;
      padding: 0 5px;
    }

    .section-title {
      grid-column: span 2;
      color: #aaa;
      text-transform: uppercase;
      font-size: 0.75rem;
      letter-spacing: 2px;
      margin: 20px 0 10px 0;
      text-align: center;
      border-bottom: 1px solid #333;
      padding-bottom: 5px;
    }

    /* Accent Colors */
    .tile-homepage {
      border-color: #ff4444;
    }

    .tile-digital {
      border-color: #00f2ff;
    }

    .tile-yads {
      border-color: #ff8800;
    }

    .tile-llm {
      border-color: #9d00ff;
    }

    .tile:hover {
      border-color: #fff;
      box-shadow: 0 0 20px rgba(255, 255, 255, 0.1);
    }
  </style>
</head>

<body>
  <div class="portal-container">
    <div class="portal-header">
      <?php if ($message): ?>
        <div class="status-msg" style="color: <?php echo ($status === 200 ? '#00ff00' : '#ff4444'); ?>;">
          <?php echo $message; ?>
        </div>
      <?php endif; ?>
    </div>

    <?php if (isset($_SESSION['user'])): ?>
      <div class="tile-grid">
        <a href="https://soc-panic.de/dashboard?tab=tab-news" class="tile tile-homepage" target="_blank">
          <img src="/images/buttons/soc-panic_spielanleitung_logo.png" alt="Icon">
          <span>Homepage & Regeln</span>
        </a>

        <a href="https://digital.soc-panic.de" class="tile tile-digital" target="_blank">
          <img src="/images/buttons/soc-panic_logo.png" alt="Icon">
          <span>Digital Edition</span>
        </a>

        <div class="section-title">ITDS Staff Member</div>

        <a href="https://security-geraffel.de/marco/REDACTED/" class="tile tile-yads" target="_blank">
          <img src="/images/buttons/yads_logo.png" alt="Icon">
          <span>YADS Security Hub</span>
        </a>

        <a href="https://security-geraffel.de/games/index.php?token=<?php echo $_SESSION['token'] ?? $token; ?>" class="tile tile-llm"
          target="_blank">
          <img src="/images/buttons/bullshit_buzzword_bingo_logo.png" alt="Icon">
          <span>LLM Deep Dive</span>
        </a>
      </div>
    <?php else: ?>
      <div style="text-align: center; margin-top: 50px;">
        <p style="color: #666;">Zugriff verweigert. Bitte authentifiziere dich über dein NFC-Tag.</p>
      </div>
    <?php endif; ?>
  </div>
</body>

</html>