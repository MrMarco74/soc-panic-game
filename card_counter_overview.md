# SOC-PANIC Card & Counter Overview

This document lists the 10 counter groups and the cards associated with them.

## Account Lockdown Script

| Type | Card Title | Description |
| :--- | :--- | :--- |

---

## Active Defense & Deception

| Type | Card Title | Description |
| :--- | :--- | :--- |
| 🔴 Victim | **Honey-Token Bypass** | Erkennt und umgeht Deception-Elemente. Effekt: +10 Punkte. |
| 🔵 Counter | **Decoy Network (Shadow Infrastructure)** | Bietet dem Angreifer falsche Ziele an. Deckt APT auf. |
| 🔴 Victim | **Decoy Scanning** | Scannt das Netzwerk mit gefälschten IPs. Effekt: +5 Punkte. |
| 🔵 Counter | **Canary Tokens (Web & PDF)** | Stille Alarme bei Zugriff auf Köder-Dateien. Deckt APT auf. |
| 🔴 Victim | **Sandbox Detection Routine** | Stoppt die Ausführung bei Analyse-Verdacht. Effekt: Karte kann nicht gekontert werden. |
| 🔵 Counter | **Deception-as-a-Service** | Verwaltet komplexe Köder-Netze. Deckt APT auf. |
| 🔴 Victim | **Beacon Tracking Bypass** | Erkennt Canary-Tokens. +8 Punkte. |
| 🔵 Counter | **High-Interaction Honeypot** | Simuliert echtes System. Deckt APT auf. |
| 🔴 Victim | **Honeypot Poisoning** | Müllt Köder-Systeme zu. SOC verliert 5 Punkte. |
| 🔴 Victim | **Anti-Deception AI** | Erkennt Honeypots autom. +12 Punkte. |

---

## Application Whitelisting

| Type | Card Title | Description |
| :--- | :--- | :--- |
| 🔴 Victim | **Mitarbeiter installiert eigene Software** | Die 'super nützliche Toolbar' war leider Malware. Effekt: Ziehe eine zusätzliche Bug-Karte. |

---

## Data & Backup Integrity

| Type | Card Title | Description |
| :--- | :--- | :--- |
| 🔴 Victim | **Data Exfiltration Script** | Stiehlt vertrauliche Dokumente. Effekt: SOC verliert 15 Punkte. |
| 🔵 Counter | **DLP Appliance** | Blockiert den Abfluss von Geheimnissen. Konter gegen: Data & Backup Integrity Angriffe. |
| 🔴 Victim | **Database Dump** | Extrahiert die komplette Kundendatenbank. Effekt: SOC verliert 20 Punkte. |
| 🔵 Counter | **Cloud CASB (Access Security Broker)** | Überwacht Datenflüsse in Cloud-Services. Konter gegen: Data & Backup Integrity Angriffe. |
| 🔴 Victim | **Database Poisoning** | Manipuliert Datenbestände unbemerkt. Effekt: SOC verliert 10 Punkte. |
| 🔵 Counter | **Data Classification Suite** | Markiert sensible Daten. Reduziert Schaden um 10. |
| 🔴 Victim | **Double Extortion Ransomware** | Verschlüsselt UND stiehlt Daten. SOC verliert 15 Punkte. |
| 🔵 Counter | **Air-Gapped Tape Backup** | Physisch getrennte Sicherung. Schützt vor Totalverlust. |
| 🔴 Victim | **Automated Backup Deletion** | Löscht Schattenkopien. SOC verliert 10 Punkte. |
| 🔵 Counter | **WORM (Write Once Read Many)** | Speicher kann nicht gelöscht werden. Schutz vor Ransomware. |
| 🔴 Victim | **Mitarbeiter nimmt Daten mit** | Ein USB-Stick und eine Kündigung – keine gute Kombination. Effekt: Ziehe eine weitere Insider/Bug-Karte. |
| 🔴 Victim | **Offenes Git Repository** | Ein kompletter Code-Stand öffentlich zugänglich – inklusive Secrets. Effekt: SOC verliert 5 Punkte. |
| 🔴 Victim | **Fehlkonfig. Backup-Job** | Backups wurden zwar durchgeführt, aber nie überprüft. Effekt: Nächste APT Target wirkt doppelt. |
| 🔴 Victim | **Festplatten Verschlüsselung deaktiviert** | "Wegen Performance" deaktiviert. Effekt: Nächster Datenverlust-Event +5 Punkte Schaden. |

---

## Email Threat Scanner

| Type | Card Title | Description |
| :--- | :--- | :--- |

---

## Endpoint Security

| Type | Card Title | Description |
| :--- | :--- | :--- |
| 🔴 Victim | **Process Hollowing** | Injeziert Code in einen legitimen Prozess. Effekt: +12 Punkte. |
| 🔵 Counter | **AI Behavioral EDR** | Erkennt bösartige Prozessmuster. Konter gegen: Endpoint Security Angriffe. |
| 🔴 Victim | **Ransomware Encryption** | Verschlüsselt lokale Dateien. Effekt: SOC verliert 10 Punkte. |
| 🔵 Counter | **Automated Malware Sandboxing** | Führt verdächtige Dateien in isolierter Umgebung aus. Konter gegen: Endpoint Security Angriffe. |
| 🔴 Victim | **AMSI Bypass Technique** | Umgeht das Antimalware Scan Interface. Effekt: +8 Punkte. |
| 🔵 Counter | **Host-IDS** | Überwacht System-Calls. Negiert APT_TOOLS. |
| 🔴 Victim | **Fileless PowerShell Attack** | Führt Skripte direkt im Arbeitsspeicher aus. Effekt: +10 Punkte. |
| 🔵 Counter | **Advanced Sysmon Configuration** | Detaillierte Prozesslogs. SOC +5 Punkte. |
| 🔴 Victim | **UEFI Bootkit** | Infiziert den Boot-Prozess. +15 Punkte. |
| 🔴 Victim | **Malicious Kernel Driver** | Lädt unsignierten Treiber. +18 Punkte. |
| 🔴 Victim | **Vergessenes Admin Konto** | Ein längst abgeschriebener Account ist noch aktiv – mit Admin-Rechten. Effekt: SOC verliert 5 Punkte und muss die nächste Toolkarte abwerfen. |
| 🔴 Victim | **Heimatfilme** | Ein Kollege bildet sich mittels Heimatfilmen weiter, was zu Beschwerden seiner Kolleginnen führt, welche sich über die Frage aufregen "wieso liegt hier Stroh?". Durch die Vielzahl der Ausgelösten Incidents wird das SOC behindert, was die Kosten der nächsten Karte verdoppeln wird. |
| 🔴 Victim | **Fehlender Virenscanner** | Ein Server ohne AV – der APT bedankt sich. Effekt: SOC verliert 3 Punkte. |

---

## Human Factor & Awareness

| Type | Card Title | Description |
| :--- | :--- | :--- |
| 🔴 Victim | **Spear Phishing Campaign** | Gezielte Täuschung von Mitarbeitern. Effekt: SOC verliert 8 Punkte. |
| 🔵 Counter | **Security Champion Program** | Multiplikatoren in den Teams stärken die Awareness. SOC erhält +6 Punkte. |
| 🔴 Victim | **Baiting (Leftover USB)** | Ein präparierter USB-Stick auf dem Parkplatz. Effekt: +10 Punkte. |
| 🔵 Counter | **One-Click Phishing Report** | Mitarbeiter können verdächtige Mails sofort melden. SOC erhält +4 Punkte. |
| 🔴 Victim | **Vishing (Voice Phishing)** | Täuscht Mitarbeiter am Telefon. Effekt: SOC verliert 7 Punkte. |
| 🔵 Counter | **Mobile Incident Reporting** | Schnelle Meldung von Vorfällen. SOC +5 Punkte. |
| 🔴 Victim | **Deepfake CEO Video** | Gefälschter Video-Call. SOC verliert 20 Punkte. |
| 🔵 Counter | **Security Culture Survey** | Misst und verbessert Mindset. SOC +3 Punkte. |
| 🔴 Victim | **Tailgating (Physical Breach)** | Schleicht sich ins Büro. +12 Punkte. |
| 🔵 Counter | **VR Security Training** | Interaktives Training. SOC +6 Punkte. |
| 🔴 Victim | **Kollege öffnet verdächtige Mail** | Natürlich klickt wieder jemand auf den Anhang namens 'Rechnung123.zip'. Effekt: SOC verliert 3 Punkte; APT erhält +2 Punkte. |

---

## Identity & Access Management

| Type | Card Title | Description |
| :--- | :--- | :--- |
| 🔴 Victim | **Pass-the-Hash Attack** | Nutzt NTLM-Hashes zur Authentifizierung. Effekt: +10 Punkte. |
| 🔵 Counter | **FIDO2 Hardware Keys** | Physische Absicherung der Logins. Verhindert nächste IAM-Angriffe. |
| 🔴 Victim | **Password Spraying** | Probiert gängige Passwörter bei vielen Accounts. Effekt: SOC verliert 5 Punkte. |
| 🔵 Counter | **Privileged Access Management (PAM)** | Sichert Admin-Accounts mit Just-in-Time Access. Verhindert nächste Insider-Karte. |
| 🔴 Victim | **Kerberos Golden Ticket** | Erstellt ein zeitlich unbegrenztes Admin-Ticket. Effekt: Nächste Insider-Karte ist kostenlos. |
| 🔵 Counter | **Conditional Access Policies** | Prüft Standort und Gerät. Verhindert Insider. |
| 🔴 Victim | **MFA Fatigue Attack** | Spamt den User mit MFA-Requests. +8 Punkte. |
| 🔵 Counter | **Biometric Face/Fingerprint** | Login nur mit Körpermerkmal. Verhindert Insider. |
| 🔴 Victim | **Session Hijacking** | Stiehlt Browser-Cookies. SOC verliert 10 Punkte. |
| 🔴 Victim | **Credential Harvesting** | Fischt Passwörter ab. SOC verliert 8 Punkte. |
| 🔴 Victim | **Sharing is Caring** | Ein Mitarbeiter teilt Passwörter über einen ungesicherten Chat. Effekt: SOC verliert 6 Punkte. |
| 🔴 Victim | **Versehentlich gesetzte Everyone-Rechte** | Jeder im Unternehmen kann die Finanzdatenbank sehen. Ups. Effekt: APT erhält +4 Punkte. |
| 🔴 Victim | **Admin vergisst Logout** | Offene Sessions sind ein Traum für jeden Angreifer. Effekt: APT erhält +3 Punkte. |
| 🔴 Victim | **Unbekannte Admin Gruppe** | Eine mysteriöse AD-Gruppe besitzt volle Rechte – niemand weiß warum. Effekt: SOC verliert 3 Punkte. |
| 🔴 Victim | **Datenbank ohne Passwort** | "Wir sind doch intern!" – berühmte letzte Worte. Effekt: SOC verliert 7 Punkte. |
| 🔴 Victim | **Service Account mit Domain Admin** | Ein Dienstaccount hat mehr Rechte als dein SOC-Lead. Effekt: APT erhält +6 Punkte. |
| 🔴 Victim | **MFA nur für manche** | Einige Benutzer haben kein MFA – rat mal, wen der Angreifer wählt. Effekt: APT erhält +4 Punkte. |

---

## Incident Response & Forensics

| Type | Card Title | Description |
| :--- | :--- | :--- |
| 🔴 Victim | **Anti-Forensics Rootkit** | Versteckt Dateien vor der Forensik. Effekt: +10 Punkte. |
| 🔵 Counter | **Automated IR Playbooks** | Reagiert in Sekunden auf Incidents. Deckt APT-Karten auf. |
| 🔴 Victim | **Timestomping** | Manipuliert Dateizeitstempel zur Täuschung. Effekt: +5 Punkte. |
| 🔵 Counter | **Memory Dump & Analysis Tool** | Sichert flüchtigen Speicher zur Analyse. Deckt APT-Karten auf. |
| 🔴 Victim | **Forensic Artifact Deletion** | Löscht Pre-Fetch und Registry-Spuren. Effekt: +8 Punkte. |
| 🔵 Counter | **EnCase Endpoint Agent** | Remote-Forensik in Echtzeit. Deckt APT auf. |
| 🔴 Victim | **Disk Wiper (Destructive)** | Vernichtet forensische Daten. SOC verliert 15 Punkte. |
| 🔵 Counter | **SOAR Automation Bot** | Übernimmt Routine-Reaktionen. SOC +10 Punkte. |
| 🔴 Victim | **Kernel Evasion Rootkit** | Unsichtbar für IR-Tools. +15 Punkte. |
| 🔵 Counter | **24/7 Fast Response Team** | Immer einsatzbereit. SOC +12 Punkte. |

---

## Infrastructure Hardening

| Type | Card Title | Description |
| :--- | :--- | :--- |
| 🔴 Victim | **Configuration Tampering** | Deaktiviert Sicherheitsfeatures. Effekt: Nächste SOC-Karten-Kosten x2. |
| 🔵 Counter | **Hardened OS Baseline** | Deaktiviert unnötige Dienste. Reduziert erlittenen Schaden um 5. |
| 🔴 Victim | **Shadow IT Server** | Ein vergessener Server ohne Updates. Effekt: SOC verliert 5 Punkte. |
| 🔵 Counter | **Microsegmentation Gateway** | Isoliert Workloads voneinander. Reduziert erlittenen Schaden um 7. |
| 🔴 Victim | **Firewall Rule Bypass** | Findet Lücken im Regelwerk. Effekt: +10 Punkte. |
| 🔵 Counter | **Automated Config Compliance** | Prüft gegen CIS Benchmarks. SOC +8 Punkte. |
| 🔴 Victim | **VLAN Hopping** | Springt über Netzwerk-Grenzen. +10 Punkte. |
| 🔵 Counter | **Network Switch Hardening** | Deaktiviert ungenutzte Ports. Schaden -5. |
| 🔴 Victim | **SNMP Vulnerability** | Liest Router-Configs aus. +7 Punkte. |
| 🔴 Victim | **Default Credentials found** | Admin:Admin auf Switch. +10 Punkte. |
| 🔴 Victim | **Fehlerhafte Firewall Regel** | Eine kleine Regel – ein großes Loch. Effekt: APT kann sofort eine zweite Karte spielen. |
| 🔴 Victim | **Altes SMB1 aktiviert** | Ein Überbleibsel aus alten Zeiten – perfekt für Angreifer. Effekt: SOC verliert 4 Punkte. |
| 🔴 Victim | **Externer Zugriff ohne VPN** | Ein offener Port bringt die APT strahlend ins Netzwerk. Effekt: SOC verliert 6 Punkte. |
| 🔴 Victim | **Druckserver außer Kontrolle** | Ein alter Druckserver öffnet unerwartet neue Türen. Effekt: APT erhält +3 Punkte. |
| 🔴 Victim | **Ungetestete Änderung im Produktivsystem** | Eine Änderung ging live – ohne Test. Effekt: SOC verliert 5 Punkte. |

---

## Log & Event Analysis

| Type | Card Title | Description |
| :--- | :--- | :--- |
| 🔴 Victim | **Log Wiper Malware** | Löscht Spuren im Event Log. Effekt: Verhindert nächste SOC-Karten-Punkte. |
| 🔵 Counter | **Immutable Syslog Server** | Logs können nicht nachträglich verändert werden. SOC erhält +5 Punkte. |
| 🔴 Victim | **Log Bomb (Denial of Visibility)** | Flutet das SIEM mit Junk-Events. Effekt: Nächste SOC-Karten-Kosten x2. |
| 🔵 Counter | **UEBA Engine (User Entity Behavior)** | Erkennt abweichendes Nutzerverhalten. SOC erhält +7 Punkte. |
| 🔴 Victim | **SIEM Event Flooding** | Überlastet die Log-Korrelation. Effekt: SOC verliert 5 Punkte. |
| 🔵 Counter | **Central Log Aggregator** | Bündelt alle Streams. SOC +4 Punkte. |
| 🔴 Victim | **Log Sampling Bypass** | Nutzt Lücken im Sampling. +10 Punkte. |
| 🔵 Counter | **SIEM Resource Clustering** | Mehr Power für Analysen. SOC +8 Punkte. |
| 🔴 Victim | **SIEM DoS** | Überlastet die SIEM-CPU. SOC verliert 8 Punkte. |
| 🔴 Victim | **Log Redirection** | Leitet Logs ins Leere. +10 Punkte. |
| 🔴 Victim | **Monitoring falsch konfiguriert** | "Temporär" deaktivierte Alarme – seit 6 Monaten. Effekt: Nächster Event/Glitch doppelt. |

---

## Network Visibility

| Type | Card Title | Description |
| :--- | :--- | :--- |
| 🔴 Victim | **DNS Tunneling C2** | Kommuniziert über DNS-Anfragen. Effekt: +8 Punkte. |
| 🔵 Counter | **Zeek Network Monitor** | Analysiert Protokoll-Metadaten. Konter gegen: Network Visibility Angriffe. |
| 🔴 Victim | **SSH Tunneling** | Tunnelt Traffic durch verschlüsselte Verbindungen. Effekt: +10 Punkte. |
| 🔵 Counter | **NetFlow Aggregator** | Sammelt und visualisiert IP-Datenströme. Konter gegen: Network Visibility Angriffe. |
| 🔴 Victim | **Protocol Obfuscation** | Verdeckt Traffic als HTTPS oder HTTP/2. Effekt: +12 Punkte. |
| 🔵 Counter | **TLS Decryption Proxy** | Blickt in verschlüsselten Traffic. Negiert APT_TOOLS. |
| 🔴 Victim | **Steganographic C2** | Versteckt Befehle in Bildern. +12 Punkte. |
| 🔵 Counter | **Autonomous Network AI** | Lernt normalen Traffic. SOC +10 Punkte. |
| 🔴 Victim | **ICMP Exfiltration** | Schleust Daten über Pings aus. +8 Punkte. |
| 🔵 Counter | **NDR Deep Sensor** | Erkennt C2-Beacons. Negiert APT_TOOLS. |
| 🔴 Victim | **DNS Rekonfiguration falsch** | Ein Copy-Paste-Fehler leitet Traffic um – wohin auch immer. Effekt: SOC verliert 3 Punkte. |

---

## Pentest

| Type | Card Title | Description |
| :--- | :--- | :--- |
| 🔴 Victim | **Developer Debug Port offen** | Der Port war 'nur ganz kurz' offen – niemand weiß wofür. Effekt: SOC verliert 4 Punkte. |

---

## Vulnerability & Asset Management

| Type | Card Title | Description |
| :--- | :--- | :--- |
| 🔴 Victim | **Zero-Day Exploit** | Nutzt eine unbekannte Schwachstelle. Effekt: +25 Punkte. |
| 🔵 Counter | **Vulnerability Scanner Pro** | Findet Schwachstellen vor dem Angreifer. SOC erhält +8 Punkte. |
| 🔴 Victim | **Web Shell Injection** | Installiert eine persistente Hintertür auf dem Webserver. Effekt: +15 Punkte. |
| 🔵 Counter | **SBOM Analyzer** | Prüft Software-Bestandteile auf bekannte Lücken. SOC erhält +5 Punkte. |
| 🔴 Victim | **RCE Exploit on Legacy Server** | Remote Code Execution auf Altsystem. Effekt: +20 Punkte. |
| 🔵 Counter | **SAST/DAST Pipeline** | Prüft Code beim Build. SOC +6 Punkte. |
| 🔴 Victim | **Supply Chain Compromise** | Infiziert eine genutzte Library. +20 Punkte. |
| 🔵 Counter | **Premium WAF Ruleset** | Blockiert SQLi und XSS. SOC +5 Punkte. |
| 🔴 Victim | **Zero-Day SQL Injection** | Lücke in der Haupt-App. SOC verliert 12 Punkte. |
| 🔴 Victim | **Vulnerable WordPress Plugin** | Lücke im Firmenblog. +10 Punkte. |
| 🔴 Victim | **Shadow IT Gerät** | Ein privater Router wird im Büro angeschlossen – 'für besseres WLAN'. Effekt: Deckt die nächste APT-Karte automatisch auf. |
| 🔴 Victim | **Abgelaufene Zertifikate** | Plötzlich funktioniert nichts mehr – außer der APT mit frischem Zugang. Effekt: SOC verliert 7 Punkte. |
| 🔴 Victim | **System bleibt ungepatcht** | "Weil es stabil läuft." Effekt: SOC verliert 5 Punkte. |

---

