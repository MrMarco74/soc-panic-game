<?php
// ===============================================================
//  clear_flag.php
//  Löscht eine Sperr-/Flag-Datei, damit Menüpunkte wieder sichtbar sind
// ===============================================================

// 🔒 Sicherheit: Einfacher Token, um unbefugtes Löschen zu verhindern
$expectedToken = "CHANGE_ME_TOKEN";  // <-- anpassen!

if (!isset($_GET['token']) || $_GET['token'] !== $expectedToken) {
    http_response_code(403);
    echo "❌ Zugriff verweigert.";
    exit;
}

// 🔧 PATH zur Lock-Datei
$lockFile = "flags/dashboard_lock.txt";

// Prüfen ob die Datei existiert
if (!file_exists($lockFile)) {
    echo "✔ Datei existiert nicht mehr (oder war nie da).";
    exit;
}

// Datei löschen
if (unlink($lockFile)) {
    echo "✔ Datei wurde erfolgreich gelöscht.";
} else {
    echo "❌ Datei konnte nicht gelöscht werden.";
}

