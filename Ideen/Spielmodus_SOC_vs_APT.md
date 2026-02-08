# Spielmodus SOC vs APT
Der APT zieht hierbei aus dem Stapel der "Targets" zwei Zielaufgabenkarten heraus und wählt die für ihn interessantere, welche er verdeckt vor sich legt.

Weiterhin zieht der APT 5 Karten vom "APT Actions" Stapel.

Der Punktezähler des APT Spielers wird zum Start auf 10 gestellt, weitere Punkte erhält er durch Abschließen von Schritten in seiner Aufgabenkarte, oder durch Aktionskarten.

Jede der Zielaufgabenkarten besteht aus mehreren Schritten, wobei jeder Schritt Punkte bringt beim Erreichen. Einige der Schritte sind dabei Optional, bringen aber aufgrund ihres Schweregrades mehr Punkte.

Sollte der APT bis zum letzten Schritt kommen und diesen Abschließen, ist das Spiel zuende.


## Spielziel
Das SOC beendet das Spiel, wenn der APT identifiziert und abgewehrt, oder festgenommen wird, was als Gewinn für das SOC zählt, da er keine weiteren Züge machen kann.

Der APT beendet das Spiel, wenn er das Hauptziel erreicht. Auch wenn er dabei nicht alle Nebenziele erfüllen konnte.

Gewonnen hat dabei die Gruppe, welche mehr Punkte am Ende hat.

Dies bedeutet, dass der APT gezwungen ist auch die Nebenziele möglichst zu erfüllen, während das SOC Team seinerseits versucht ihn nicht nur abzuwehren, sondern auch zu identifizieren um ihn festnehmen zu lassen.


---

## Insider
Als zusätzliche Herausforderung, zieht jeder Spieler des SOC-Teams verdeckt eine Karte vom Stapel "Inside Job" und sieht sie sich so an, dass nur er weiß, was dort zu sehen ist und legt sie verdeckt vor sich auf den Tisch.

Der Insider **muss** dabei seine Karte ausspielen, sobald die darauf befindliche Situation eintritt.
Macht er dies nicht, so werden dem Team am Ende die Kartenkosten von den Gesamtpunkten abgezogen.


---

## SOC Player
Sehr gut, du bist ein ganz normaler SOC Mitarbeiter, der sich über die Vielzahl der Prozesse freut, welche seinen ruhigen und Ereignislosen 8 Stunden Job so schön übersichtlich macht.

Da jeder von euch seine Skills regelmässig durch Notfallübungen schult, steht ihm eine der folgenden Konter bei Angriffen zur Verfügung:

***Hinweis
Pro SOC Player Karte ist nur eine davon abgebildet!***

- **Rechenzentrumschwenk**
Da Stromausfälle leider vorkommen, hast du dies durch den Aufbau eines zweiten Rechenzentrums abgefedert.
Kosten 5 Punkte

- **WhiteHat Pentester**
Moment mal! Genau das hast du selbst schon in einem Pentest gemacht und weißt wie du den Angriff abwehren kannst.
Kosten 10 Punkte

- **Kein Backup, kein Mitleid**
Nichts geht über ein Backup, wo man die Wiederherstellung regelmässig auch geübt hat. Also her mit den Daten und weiter geht es.
Kosten 20 Punkte

- **CYREM**
Durch Regelmässige Übungen und Überarbeitung der Prozesse ist das Team gut vorbereitet, was aber leider nicht von selbst kommt und somit teuer ist.
Kosten 10 Punkte

- **PurpleTeam**
Die Bundesbank und SecondLine konnten sich im Vorfeld darauf verständigen, dass ein kleines Purple Team gebildet wird, wo eine Person des SOC-Teams mit eingebunden wurde und somit direkt intervenieren kann.
Kosten 10 Punkte

- **Hinter dir, ein Dreiköpfiger Affe**
Die Farbe Rot wird durch Orange ausgetauscht und das obere Management damit erst einmal beschäftigt.
Kosten 5 Punkte

- **MFA sei Dank**
Zum Glück hat das Management vor einer Weile eingesehen, dass für Hochprivilegierte Accounts bei **jeder** Anmeldung MFA notwendig ist, was nicht nur die Admins nervt, sondern Angreifern die Tür zuhält.
Kosten 10 Punkte

- **DevSecOP**
Es war ein langer Weg, mit vielen Hürden und heftigen Diskussionen, aber irgendwann hat auch der letzte Entwickler einsehen müssen, dass er nur das nutzen darf, was freigegeben wurde. Ist es nicht im Internen Repo, gibt es das auch nicht für ihn und damit er sich auch dran hält, kommt er nicht mehr ins Internet mit seiner Entwicklermaschine.
Kosten 10 Punkte

---

## Insider
Aha, du bist also die kleine Pestbeule, welche durch eine einmalige Aktion den APT unterstützt. Denk dran, du kannst die Karte nur einmal nutzen und eine der folgenden Aktionen auslösen, was deinem "Team" dann von den Punkten abgezogen wird. Danach wechselst du auf Seiten des APT und spielst an seiner Seite mit. Deine Karten legst du alle auf den Ablagestapel.

***Hinweis
Pro SOC Player Karte ist nur eine davon abgebildet!***

- **rm -rf /var/log/**
Die Logdatenquellen sind von dir korrumpiert worden und das SOC Team verliert 10 Punkte um von den Logdaten zu retten, was noch zu retten ist.
**Kontermöglichkeit: Kein Backup, kein Mitleid**

- **Licht aus!**
Da bist du doch versehentlich an den Hauptschalter im Rechenzentrum gekommen, was das SOC Team zwar keine Punkte kostet, dieses aber eine Runde aussetzen muss, damit die Server wieder alle hochgefahren werden können in der Zeit.
**Kontermöglichkeit: Kein Backup, kein Mitleid**

- **Prozessmuffel**
Prozesse sind doof und nerven, was dazu führt, dass du nicht weißt was zu tun ist und durch deine Untaten dein Team sogar ausbremst, welches dadurch in dieser Runde zu nichts kommt und zusätzlich 5 Punkte verliert.
**Kontermöglichkeit: CYREM**

- **RedTeam**
Der Bundesbank liegt viel daran, mal so ordentlich auf den Putz... Tschuldigung... die Prozesse und Zustand der gesamten Infratruktur einem RedTeam Pentest zu unterziehen und hat dich dafür gewinnen können. Mit deinen Aktionen wirbelst du so richtig Staub auf und lenkst dadurch das SOC Team vom echten Angriff an, welches dadurch diese Runde aussetzen muss um sich um dich zu kümmern.
**Kontermöglichkeit: Purple Team**

- **KPI Terror**
Das obere Management benötigt ganz dringend andere KPI, da die bisherigen nicht bunt genug sind und zu viel rot zu sehen ist. Und weil das so dringend ist, müssen alle dazu beitragen, wodurch das SOC Team nun zwar Daten analysiert, aber leider andere als für den Vorfall benötigt. Somit ist die Runde für das SOC Team beendet.
**Kontermöglichkeit: Hinter dir, ein Dreiköpfiger Affe**

- **Gebraucht Geräte**
Was würde wohl passieren, wenn man Flyer mit QR-Codes auslegt an stark frequentierten Stellen, wo man sich für Gebraucht Geräte Kauf anmelden kann? Huch... ein Admin Account der auch noch geht? Lass mal ausprobieren wie weit man damit in der Produktion kommt. Merkt ja keiner, da es nicht der eigene Account ist. Das ist so erfolgreich, dass das SOC Team vom eigentlichen Angreifer abgelenkt wird. Somit ist die Runde für das SOC Team beendet.
**Kontermöglichkeit: MFA sei Dank

- **NPM Wurm**
Ein Wurm in einem beliebten NPM Package müsste eigentlich zügig auffallen. Und da jeder Entwickler ins Internet kann, um sich von dort alles an NPM Packages ziehen zu können, was existiert, passiert waws passieren muss... er breitet sich im Unternehmensnetzwerk aus. Da das SOC Team nun an zwei Fronten tätig sein muss, erhöhen sich die Kosten im nächsten Zug einmalig um das Doppelte.
**Kontermöglichkeit: DevSecOP
