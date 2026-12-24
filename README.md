# Site cartes.archi pour Archicad

Un script pour la palette [Tapir](https://github.com/ENZYME-APD/tapir-archicad-automation) qui importe dans Archicad le site 3D d'une analyse [cartes.archi](https://cartes.archi) : un terrain modifiable et les bâtiments voisins en Formes fermées, avec leurs toits mesurés, et les photos par face là où un photomaillage ouvert existe.

Première version, testée sur Archicad 30 et macOS seulement.

## Installation

1. Installez Tapir, l'extension gratuite d'Archicad : téléchargez l'installeur sur [archicad-api.com](https://archicad-api.com/start/), lancez-le, puis redémarrez Archicad. Un menu **Tapir** apparaît.
2. Dans Archicad : menu **Tapir > Script Manager**, puis **Add scripts > A GitHub repository**. Collez ce lien et cliquez sur **OK** :

```text
https://github.com/sgzmiwa/cartes-archi-archicad/tree/main/tapir
```

3. **Site cartes.archi** apparaît dans vos scripts. Si Tapir propose d'installer uv, acceptez : c'est ce qui lui permet de lancer le script.

Sans le lien GitHub : bouton vert **Code > Download ZIP** en haut de cette page, décompressez, puis **Add scripts > A folder of scripts** et choisissez le dossier `tapir`.

## Mises à jour

Tapir vérifie les nouveautés une fois par jour, au démarrage d'Archicad. Pour les prendre tout de suite : palette Tapir, liste des scripts, **Reload scripts...** en bas de la liste.

## Utilisation

1. Sur cartes.archi, ouvrez votre analyse et téléchargez le site 3D pour Archicad (un fichier zip).
2. Dans Archicad, créez un projet vide.
3. Menu **Tapir > Script Manager** : sélectionnez **Site cartes.archi** et cliquez sur **Run**.
4. Choisissez le zip du site 3D.
5. Si le projet n'a jamais été enregistré, indiquez où l'enregistrer.

Si le projet était déjà enregistré, il reste intact : l'import se fait dans une copie à côté. Le script y crée les calques, les surfaces, les Formes et le terrain. Un journal `.import.json` relie chaque bâtiment à son identifiant de la BD TOPO.

Pour masquer les photos et travailler en maquette blanche : **Vue > Options de vue 3D > Maquette blanche**. Pour les retrouver : **Ombrage simple**.

Le guide illustré est dans [docs/Guide-site-3D-Archicad.pdf](docs/Guide-site-3D-Archicad.pdf).

## Ce que le script refuse

- un projet Teamwork ;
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

## Licence

MIT, Copyright (c) 2026 SHGZ SAS. Voir [LICENSE](LICENSE) et [NOTICE.md](NOTICE.md).

cartes.archi est édité par SHGZ SAS.
