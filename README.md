# Site cartes.archi pour Archicad

Un script pour la palette [Tapir](https://github.com/ENZYME-APD/tapir-archicad-automation) qui importe dans Archicad le site 3D d'une analyse [cartes.archi](https://cartes.archi) : un terrain modifiable et les bâtiments voisins en Formes fermées, avec leurs toits mesurés, et les photos par face là où un photomaillage ouvert existe.

Première version, testée sur Archicad 30 et macOS seulement.

## Installation

1. Installez l'extension Tapir dans Archicad.
2. Dans Archicad, menu Tapir > Script Manager > Add scripts > A GitHub repository, puis indiquez le dépôt `sgzmiwa/cartes-archi-archicad` et le dossier `tapir`.
3. Dans la palette Tapir, choisissez « Reload scripts... ». Le script `SiteCartesArchi.py` apparaît dans la liste.

Tapir installe seul ce dont le script a besoin.

## Utilisation

1. Ouvrez un projet Archicad vide et enregistrez-le.
2. Lancez `SiteCartesArchi.py` depuis la palette.
3. Choisissez d'importer depuis votre compte cartes.archi, ou depuis un fichier zip déjà téléchargé sur la page de l'analyse.

Le script n'écrit jamais dans le projet ouvert. Il en enregistre une copie à côté, puis y crée les calques, les surfaces, les Formes et le terrain. Un journal `.import.json` relie chaque bâtiment à son identifiant de la BD TOPO.

Pour masquer les photos et travailler en maquette blanche : Vue > Options de vue 3D > Maquette blanche.

## Ce que le script refuse

- un projet non enregistré ou un projet Teamwork ;
- un projet qui contient déjà des éléments 3D ;
- un paquet incomplet, ou dont une image manque.

## Limites

- Les volumes sont des Formes, pas des murs ni des dalles. Une fenêtre visible sur une photo reste une image.
- Une face sans photo reste d'une teinte neutre : rien n'est inventé.
- Les photos ne sont disponibles que là où une collectivité publie un photomaillage ouvert.
- Ce n'est ni un relevé ni un document d'exécution.

## Données

Le script ne contient aucune donnée. Chaque paquet importé affiche ses sources à la fin de l'import : IGN (BD TOPO, LiDAR HD), DGFiP (cadastre) et, selon le lieu, le photomaillage de la collectivité, sous Licence Ouverte 2.0.

## Connexion au compte

La connexion passe par un code validé dans votre navigateur. Aucun mot de passe n'est saisi dans Archicad. Le jeton est gardé sur votre poste, dans `~/.cartes-archi/jeton`, lisible par vous seul. `SiteCartesArchi.py --deconnecter` l'efface.

cartes.archi est édité par SHGZ SAS.
