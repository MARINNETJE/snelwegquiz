# Snelwegquiz

Een spel waarmee Marin (woont in Rotterdam) spelenderwijs de Nederlandse snelwegnummers leert.
Het begint rond Rotterdam en breidt stap voor stap uit naar de rest van Nederland.
Taal van het spel: Nederlands. Het moet goed werken op een telefoon.

## Huidige stand
- `index.html`: speelbaar, één losse pagina zonder build-stap. Niveau 1 t/m 9 (zie Niveauplan).
- Kaart: Leaflet 1.9.4 (unpkg) met Esri Light/Dark Gray Base als ondergrond (geen labels, geen API-sleutel).
  CARTO `*_nolabels` vraagt inmiddels een API-sleutel, dus niet gebruiken.
- Wegvormen en knooppunten komen uit OpenStreetMap via `tools/osm_naar_geojson.py` (Overpass, rijbanen
  samengevoegd, Douglas-Peucker). Per niveau staat daar in `LEVELS`: gebied, quizwegen, contextwegen
  (grijze stippellijn, niet overhoord), plek van de A-schildjes en de knooppunten.
  Uitvoer per niveau: `data/niveauN.geojson` (bron) en `data/niveauN.js` (zelfde data als script, zodat de
  pagina ook zonder webserver werkt). Opnieuw draaien: `python tools/osm_naar_geojson.py` (alle niveaus) of
  `python tools/osm_naar_geojson.py 2` (één niveau) of `python tools/osm_naar_geojson.py 5 a.json b.json` (uit eerder
  opgeslagen Overpass-antwoorden; handig als Overpass overbelast is). `--opslaan nl.json` downloadt alleen.
  De download is alle A-snelwegen van heel Nederland (één keer voor alle niveaus). Python-urllib geeft hier soms een
  certificaatfout; dan met curl downloaden (query = `QUERY` uit het script) en het bestand meegeven.
- Quizwegen staan altijd helemaal op de kaart, ook ver buiten het gebied van het niveau (besloten met Marin: niet
  halverwege afsnijden). Alleen contextwegen worden bijgesneden tot de `bbox` van het niveau. Een stuk met twee
  nummers in OSM (`ref=A7;A8`) hoort bij beide wegen.
- `EXCLUDE_WAYS` in het script: OSM-wegdelen met een A-nummer die niet bij de Nederlandse weg horen (Belgische A12
  bij Putte, Duitse A30 bij Bad Bentheim). Staat er in OSM een buitenlands stuk in, voeg het daar toe.
- Geen schildplek in `labels` opgegeven: het schildje komt midden op het langste stuk van de weg (niveau 6 t/m 9).
- Knooppunt zoeken: punt waar de twee wegen elkaar het dichtst naderen binnen 2,5 km van de OSM-knooppuntnode, ook op
  tussenpunten (grove vereenvoudiging). Lopen twee wegen samen (A1/A35 Azelo–Buren), dan het punt het dichtst bij de node.
- In `index.html`: `FACTS` (weetje per weg, geldt in elk niveau) en `LEVELS` (naam, `short` voor de niveauknop, startbeeld,
  `minZoom`, plaatsnamen en `pos` = plek van knooppuntlabels: left/up/upleft/down, standaard rechts).
  `EXTRA_SHIELDS`: extra A-schildje voor een weg uit losse stukken (nu de A4 bij Bergen op Zoom, die na een gat
  waar je de A15 en A29 rijdt bij knooppunt Sabina weer begint); verschijnt alleen als dat stuk in het niveau op de kaart staat.
  Hoe ver je mag uitzoomen en schuiven rekent `limits()` uit de quizwegen: tot ze helemaal in beeld passen.
  Optioneel `jnZoom`: bij een knooppuntvraag zoomt de kaart in op het knooppunt, en in de leerkaart zie je
  knooppuntnamen pas vanaf dat zoomniveau (nodig waar knooppunten dicht op elkaar liggen, zoals rond Amsterdam).
- Het script trekt wegen door tot het knooppunt als ze in OSM ervoor ophouden (verbindingsbogen zijn in OSM
  `motorway_link`): eerst elk eind binnen 900 m, en als de weg het knooppunt dan nog niet raakt het dichtstbijzijnde eind binnen 1,5 km.
  Controleer de leerkaart op telefoonbreedte (375 px) na elke wijziging aan labels.
- Een nieuw niveau toevoegen: niveau in `LEVELS` van het script, script draaien, `<script src="data/niveauN.js">`
  toevoegen, niveau in `LEVELS` van `index.html`, weetjes voor nieuwe wegen in `FACTS`.
- Schermindeling past zich aan het browservenster aan (geen scrollen nodig om te spelen):
  breed scherm (≥ 640 px breed én liggend, ook een telefoon dwars) = kolom links met vraag en antwoorden, kaart rechts
  over de volle hoogte; bij lage schermen (≤ 540 px hoog) is die kolom compacter. Smal/staand scherm = alles onder
  elkaar, en `sizeFig()` geeft de kaart de hoogte die overblijft tussen vraag en antwoordknoppen. Na een antwoord
  komt op smalle schermen de uitleg op de plek van de knoppen. De Leerkaart-knop staat rechtsboven op de kaart.
  Test na wijzigingen op 360×640, 390×844, 768×1024, 812×375 (telefoon dwars) en 1440×860.
- Lokaal testen: `.claude/launch.json` start `python -m http.server 8765`.
- Online (sinds 2 december 2026): GitHub-repo `MARINNETJE/snelwegquiz` (publiek), via GitHub Pages op
  https://marinnetje.github.io/snelwegquiz/ (branch `main`, map `/`). Bijwerken = commit + `git push`; na ± een minuut live.
  Commits met het GitHub no-reply-adres (staat in de lokale git-config van deze repo). `gh` is ingelogd.
- Spelvormen (door elkaar, per niveau alleen wat er materiaal voor is): aanwijzen (tik de weg aan), benoemen (kies het
  nummer van de rode weg), knooppunten (welke twee wegen komen hier samen), tunnels en bruggen (`KUNST` in index.html,
  naam/weg/plek uit OSM), afritten A10 (`A10_AFRITTEN`, nummer 1–18 = stadsroute s101–s118), routes en richting.
- Routes en richting worden per niveau in `buildExtras()` uitgerekend: steden (`city` in LEVELS) hangen aan een weg
  als die binnen 4 km ligt; knooppunten, steden en uiteinden van lijnstukken (binnen 400 m van een ander stuk van dezelfde
  weg) vormen een wegennet. Route = kortste pad (Dijkstra op (punt, weg); overstappen kost 6 km extra). Ligt de startstad
  ook aan de tweede weg, dan valt de eerste weg weg (Eindhoven: A2/A67). Richting = drie steden na elkaar op één lijnstuk.
  Na wijzigingen aan steden of knooppunten de routes nalopen (console: niveau laden, veel `newQ()`, antwoorden lezen).
- Tijdrit (60 s): telt niet mee voor het halen van een niveau, wel voor wat vaak fout gaat; record in `snelweg-tijd-nN`.
- Voortgang-knop: alle wegen, knooppunten, kunstwerken en afritten van het niveau, slechtst gekende bovenaan;
  routes en richtingen alleen als ze al gevraagd zijn. Sleutels in `S.w`: weg, `j:`, `k:`, `x:`, `r:A>B`, `d:weg:stad`.
- Wegen die vaak fout gaan, komen vaker terug. Niveau gehaald bij 80% goed van de laatste 20 antwoorden.
- Voortgang in localStorage: `snelweg-nN` per niveau, `snelweg-vrij` = hoogste vrijgespeelde niveau (blijft
  vrij, ook als je een niveau opnieuw begint), `snelweg-niveau` = laatst gespeelde niveau.
- Leerkaart-knop toont alle nummers en knooppuntnamen.

## Opgeloste problemen (december 2026)
1. Wegvormen komen nu uit OSM in plaats van met de hand getekend (zie hierboven).
2. De A16 Rotterdam (Rottemerentunnel, Terbregseplein–Zestienhoven) staat op de kaart; Zestienhoven (A13/A16) is een knooppuntvraag.
   Voortgang per knooppunt wordt nu bewaard op naam (`j:Naam`) in plaats van op volgnummer.

## Niveauplan
Opzet (besloten met Marin, december 2026): eerst per gebied alles langs, en om de paar niveaus een
herhalingsniveau met alles samen op één kaart. Een nieuw niveau speel je vrij met 80% goed op het vorige.

1. Ring Rotterdam (klaar): A4, A13, A15, A16, A20, A24, A29 + knooppunten Kethelplein, Kleinpolderplein, Terbregseplein,
   Zestienhoven, Beneluxplein, Vaanplein, Ridderkerk, Vlaardingen, Rozenburg.
   (A24 Blankenburgverbinding, open sinds 7 december 2024.)
2. Zuid-Holland (klaar): alle wegen van niveau 1 plus A12, A27, A44 (en de A4 tot Burgerveen, A15 tot voorbij Gorinchem).
   Alleen nieuwe knooppunten: Prins Clausplein (A4/A12), Ypenburg (A4/A13), Gouwe (A12/A20), Gorinchem (A15/A27),
   Burgerveen (A4/A44). De A11 is in OSM geen `motorway` en zit er daarom niet in.
3. Amsterdam en omgeving (klaar): A1, A2, A4, A5, A6, A7, A8, A9, A10, A22, A200. Knooppunten Coenplein (A8/A10), Zaandam (A7/A8),
   Watergraafsmeer (A1/A10), Amstel (A2/A10), De Nieuwe Meer (A4/A10), Badhoevedorp (A4/A9), Holendrecht (A2/A9),
   Diemen (A1/A9), Raasdorp (A5/A9), De Hoek (A4/A5), Muiderberg (A1/A6), Rottepolderplein (A9/A200), Velsen en Beverwijk (A9/A22).
   De A208 niet: sinds 2009 geen snelweg meer (70 km/u).
4. Utrecht en het Gooi (klaar): A1, A2, A6, A12, A27, A28. Knooppunten Oudenrijn (A2/A12), Lunetten (A12/A27),
   Rijnsweerd (A27/A28), Everdingen (A2/A27), Eemnes (A1/A27), Hoevelaken (A1/A28), Almere (A6/A27).
5. Herhaling Randstad (klaar): alle wegen en alle 32 knooppunten van niveau 1 t/m 4 op één kaart, van Rotterdam tot Amersfoort.
   De A59 is in niveau 1, 2 en 5 contextweg (grijze stippellijn), zodat je ziet waar A4 en A29 erop aansluiten (Sabina).
6. Noord (klaar, 2 dec 2026): A6, A7, A28, A31, A32, A37. Knooppunten Joure (A6/A7), Zurich (A7/A31), Lankhorst (A28/A32),
   Hoogeveen (A28/A37). Julianaplein (A7/A28) zit er niet in: rond Groningen is de A7 in OSM geen `motorway`.
7. Oost (klaar): A1, A12, A15, A18, A30, A35, A50, A325, A326, A348. Knooppunten Beekbergen (A1/A50), Azelo en Buren (A1/A35),
   Grijsoord en Waterberg (A12/A50), Oud-Dijk (A12/A18), Maanderbroek (A12/A30), Valburg (A15/A50), Velperbroek (A12/A348),
   Ressen (A15/A325), Bankhoef (A50/A326).
8. Zuid (klaar): A2, A4, A16, A17, A27, A50, A58, A59, A65, A67, A73, A76, A77, A79, A256, A270. 28 knooppunten: Markiezaat,
   Sabina, De Stok, Zonzeel, Princeville, Sint Annabosch, Hooipolder, De Baars, Vught, Empel, Paalgraven, Ewijk, Ekkersweijer,
   Batadorp, Leenderheide, Zaarderheiken, Het Vonderen, Kerensheide, Kunderberg, Galder, Klaverpolder, Noordhoek, Zoomland,
   De Hogt, Hintham, Kruisdonk, Rijkevoort, De Poel.
9. Herhaling heel Nederland (klaar): alle quizwegen en knooppunten van niveau 1 t/m 8, plus Hattemerbroek (A28/A50) en
   Deil (A2/A15), die wegen uit twee gebieden verbinden (nodig voor routevragen). Hellegatsplein niet: volgens
   Rijkswaterstaat begint de A59 pas bij Sabina.
   Uitgezoomd staan de schildjes rond Amsterdam en Rotterdam dicht op elkaar; inzoomen helpt.
Weetjes van niveau 6–8, de korte wegen (A22, A200, A256, A270, A325, A326, A348, A77) en de A4/A29 zijn op 2 dec 2026 nagekeken op rijkswaterstaat.nl/wegen/wegenoverzicht/aNN, met
nl.wikipedia (Rijksweg NN) voor knooppunten en gedeelde stukken.

## Ideeën voor later
- Julianaplein (A7/A28) en de A11: staan in OSM niet als `motorway`; zouden met de hand toegevoegd moeten worden.
- Installeerbaar als app (PWA, ook offline), score delen, alle niveaus vrij spelen.
- Weetje na elk antwoord bestaat per weg; controleer feiten bij uitbreiding (bijv. bij Rijkswaterstaat).
