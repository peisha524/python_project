# Jeu de course 2D — Projet Python

Projet universitaire de programmation orientée objet réalisé en groupe de trois, en Python avec Pygame. Le jeu propose une course automobile en vue de dessus, pour deux joueurs sur un même ordinateur, avec un modèle de conduite tenant compte de l'inertie et de l'adhérence du terrain.

## Fonctionnalités

- Deux joueurs en local, avec une voiture rouge et une voiture bleue.
- Deux circuits sélectionnables : **Circuit classique** et **Circuit mixte** (terre et glace).
- Accélération, freinage, marche arrière, direction progressive et dérapage.
- Adhérence et résistance au roulement variables selon le terrain.
- Zone de boost temporaire et retour au dernier point de réapparition en cas de sortie des limites du circuit.
- Trois points de passage (checkpoints) à franchir dans l'ordre et trois tours à terminer.
- Affichage du temps, de la vitesse en pixels par seconde, des tours et des checkpoints.
- Écran de résultats : victoire du premier joueur à terminer la course ou égalité en cas d'arrivée au même sous-pas de simulation.

## Installation et lancement

### Prérequis

- Python 3.10 ou supérieur (Python 3.12 conseillé).
- Pygame 2.6.1.
- Un clavier permettant de jouer à deux.

Cloner le dépôt :

```bash
git clone https://github.com/peisha524/python_project.git
cd python_project
```

Il est également possible de télécharger le dépôt au format ZIP et de l'extraire.

Depuis la racine du projet, installer la dépendance :

```bash
python -m pip install -r requirements.txt
```

Lancer le jeu :

```bash
cd marioo_kart
python main.py
```

Sous Windows, avec le lanceur Python, on peut utiliser `py -3.12` à la place de `python`.

## Commandes

| Action | Joueur 1 (rouge) | Joueur 2 (bleu) |
| --- | --- | --- |
| Accélérer | Z ou W | ↑ |
| Freiner / reculer | S | ↓ |
| Tourner à gauche | Q ou A | ← |
| Tourner à droite | D | → |

Les touches ZQSD et WASD sont prises en charge pour le joueur 1.

| Menu | Commandes |
| --- | --- |
| Menu principal | Entrée : jouer ; Échap : quitter |
| Choix du circuit | ↑ / ↓ : sélectionner ; Entrée : confirmer ; Échap : retour |
| Pendant la course | Échap : revenir au choix du circuit |
| Résultats | Entrée : rejouer ; Échap : choisir un circuit |

Pour valider un tour, chaque joueur doit quitter sa cellule de départ, passer les trois checkpoints dans l'ordre, puis franchir la ligne d'arrivée. Le premier à terminer trois tours remporte la course.

## Architecture du projet

Le projet suit une organisation inspirée du modèle **MVC (Modèle–Vue–Contrôleur)**.

```text
python_project/
├── README.md
├── requirements.txt
└── marioo_kart/
    ├── main.py
    ├── constants.py
    ├── assets/
    │   └── cars/
    │       ├── racing_red.png
    │       └── racing_blue.png
    ├── controller/
    │   ├── game_controller.py
    │   └── input_handler.py
    ├── model/
    │   ├── car.py
    │   ├── physics.py
    │   ├── terrain.py
    │   ├── circuit.py
    │   ├── road_tile.py
    │   ├── race_progress.py
    │   └── game_model.py
    └── view/
        └── game_view.py
```

| Module | Rôle |
| --- | --- |
| `main.py` | Initialisation de Pygame et lancement du contrôleur |
| `constants.py` | Dimensions de la fenêtre, paramètres graphiques et états du jeu |
| `car.py` | État des véhicules, commandes, dynamique, boost, réapparition et sprites |
| `physics.py` | Constantes du modèle physique |
| `terrain.py` | Paramètres physiques associés aux différents terrains |
| `circuit.py` | Construction du circuit et recherche des cellules |
| `road_tile.py` | Types de terrain, marqueurs et représentation graphique des cellules |
| `race_progress.py` | Validation des checkpoints, comptage des tours et chronométrage |
| `game_model.py` | État de la partie, gestion des deux joueurs et coordination de la simulation |
| `input_handler.py` | Lecture des commandes clavier |
| `game_controller.py` | Boucle principale, événements et transmission des commandes |
| `game_view.py` | Menus, affichage de la course, HUD et résultats |

La boucle principale vise 60 images par seconde. Le modèle subdivise le pas de temps en sous-pas d'au plus 1/120 s afin de limiter les effets des variations de fréquence d'affichage sur la simulation.

## Modèle physique des véhicules

Chaque véhicule possède une position, une orientation et un vecteur vitesse bidimensionnel (`pygame.math.Vector2`). La vitesse est décomposée dans le repère du véhicule :

- **Composante longitudinale** : accélération, freinage, marche arrière, résistance au roulement et limitation de la vitesse.
- **Composante latérale** : glissement transversal, amorti en fonction de l'adhérence du terrain.

La direction est progressive et dépend de la vitesse longitudinale. Le dérapage est déclenché lorsque la valeur absolue de la vitesse latérale dépasse un seuil propre au terrain. Une hystérésis (seuil de sortie égal à 55 % du seuil d'entrée) évite les changements d'état trop fréquents. Relâcher la direction rétablit l'adhérence normale.

La résistance de l'air atténue le vecteur vitesse en fonction de sa norme. La position est ensuite mise à jour par intégration numérique : `position += vitesse * dt`.

Quelques paramètres du moteur physique :

| Paramètre | Valeur |
| --- | ---: |
| Accélération moteur nominale | 330 px/s² |
| Décélération de freinage nominale | 540 px/s² |
| Limite de vitesse longitudinale avant | 520 px/s |
| Limite de vitesse longitudinale arrière | 170 px/s |
| Accélération supplémentaire du boost | 300 px/s² |
| Durée du boost | 1,2 s |
| Délai de réactivation du boost | 0,45 s |

Les accélérations effectives dépendent notamment de la traction du terrain. Le moteur prend en charge la route, l'herbe, la terre, le sable, la glace, les barrières et le vide. Tous ces types ne sont pas nécessairement présents dans les deux circuits proposés par le menu.

## Répartition du travail

Le travail a été réparti entre les trois membres du groupe :


| Membre | Contributions principales |
| --- | --- |
| Yutong Tian | Développement de l’interface graphique et du contrôleur du jeu, menus et sélection du circuit, gestion des événements et des états du jeu, commandes clavier des deux joueurs, affichage des véhicules, des informations de course et des résultats, création des images des voitures, intégration des modules, correction des erreurs et préparation du README. |
| Peisha Lin | Conception et développement des circuits, gestion de la grille et des cellules du circuit, types de terrain et marqueurs, identification des cellules occupées par les véhicules, gestion des lignes de départ et d’arrivée, validation des checkpoints, comptage des tours, chronométrage et suivi de la progression de la course. |
| Tiantian Yuan | Conception et développement du moteur physique et du modèle dynamique des véhicules, accélération, freinage et marche arrière, direction progressive, inertie, dynamique longitudinale et latérale, adhérence selon le terrain, dérapage, résistances au mouvement, intégration numérique, limitation de vitesse, boost, réapparition des véhicules et paramétrage physique. |

Le groupe a travaillé ensemble pour intégrer les différentes parties et tester le jeu. Les contributions individuelles sont également consultables dans l’historique Git.

L'intégration des modules et l'adaptation des interfaces ont permis de réunir les contributions dans la branche `main`. Git et GitHub ont été utilisés pour le développement collaboratif.

## Technologies utilisées

- Python : programmation orientée objet, classes, dataclasses, énumérations et annotations de types.
- Pygame : fenêtre, clavier, graphismes 2D, sprites et vecteurs.
- Git et GitHub : gestion des versions et collaboration.

## Utilisation de l’IA

ChatGPT a été utilisé pour aider à comprendre le code, proposer et générer certaines portions de code, corriger des erreurs et intégrer les différentes parties du projet.

Les images des voitures rouge et bleue ont été générées avec une assistance d’IA. ChatGPT a également aidé à traduire les consignes et les textes liés au projet, ainsi qu’à organiser et rédiger ce README.

Le projet s’appuie sur le code initial fourni pour le cours, complété par le travail du groupe et une assistance d’IA.