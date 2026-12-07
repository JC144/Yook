# Yook — Spécification Game Boy Color

## Accueil et campagne

Deux cuisiniers apparaissent derrière l’enseigne Yook. Le bouton START pulse sous le titre. Start ouvre le menu principal. À chaque écran, la croix fait défiler un seul choix à la fois. Une flèche indique chaque direction disponible. A valide et B revient à l’écran précédent.

**Campaign** ouvre le choix du restaurant, puis celui du niveau. Le Phare est ouvert dès le début. Les Halles ouvrent une fois les trois services du Phare terminés. Les niveaux d’un restaurant ouvert sont tous accessibles. Chaque fiche affiche le nombre de plats à livrer, la durée du service et les étoiles déjà obtenues.

Le tableau indique le temps de réalisation maximal pour chaque note. Tout service terminé dans le temps imparti rapporte au moins une étoile. Seul le meilleur résultat de chaque niveau est conservé sur la cartouche.

| Restaurant | Niveau | Plats | Durée | ★★★ | ★★ |
|---|---|---:|---:|---:|---:|
| Le Phare | 1 | 6 | 2 min | 1 min 20 s | 1 min 40 s |
| Le Phare | 2 | 5 | 1 min 35 s | 55 s | 1 min 15 s |
| Le Phare | 3 | 7 | 2 min 05 s | 1 min 25 s | 1 min 45 s |
| Les Halles | 1 | 6 | 1 min 40 s | 1 min | 1 min 20 s |
| Les Halles | 2 | 7 | 1 min 50 s | 1 min 15 s | 1 min 35 s |
| Les Halles | 3 | 8 | 2 min 15 s | 1 min 35 s | 1 min 55 s |

**Settings** contient une seule entrée pour effacer les données. La confirmation s’ouvre sur « Annuler ». Confirmer « Effacer » remet les étoiles à zéro et verrouille de nouveau les Halles.

## Une cuisine, un service, un joueur

Le dernier ferry repart dans deux minutes. À la cantine du phare, un seul cuisinier doit servir **six commandes en 120 secondes**. La cuisine tient sur un écran. Depuis la planche à découper, on voit à la fois les tickets au guichet et la vapeur qui s’échappe de la marmite.

Ce premier service introduit une décision simple. Une soupe cuit toute seule pendant que le joueur travaille. A-t-il le temps de finir une salade avant de revenir la chercher ?

## Déroulement d’une partie

- **Avant le service.** Valider un niveau lance le chrono et révèle les deux premiers tickets.
- **Pendant le service.** Au premier niveau du Phare, les six tickets suivent l’ordre soupe, salade, soupe, salade, salade, soupe. Deux sont visibles à la fois. Le joueur peut servir l’un ou l’autre. Une livraison valide retire le plus ancien ticket correspondant, avance le compteur d’un plat et révèle le ticket suivant s’il en reste un.
- **Fin du service.** La dernière livraison déclenche aussitôt la victoire. Une livraison effectuée sur le dernier instant de jeu compte avant l’évaluation du chrono. Le bilan indique le nombre de plats servis et, en cas de victoire, les étoiles obtenues sur cet essai et le temps restant.
- **Nouvelle tentative.** Depuis le bilan, A relance le même niveau avec ses tickets et son chrono initial, les mains et les postes vides. B revient au choix du niveau.

## Commandes

| Touche | Effet en cuisine |
|---|---|
| Croix | Se déplacer dans quatre directions, sur une grille de 16 × 16 px. Viser initialement un pas en 0,15 s. Appuyer vers un poste oriente le cuisinier face à lui, même si le poste bloque le déplacement. |
| A | Prendre, déposer ou servir au poste situé dans la case immédiatement devant soi. Une pression effectue un seul transfert. Le cuisinier transporte un objet à la fois. |
| B maintenu | Couper un légume posé sur la planche, mains vides et face à elle. Après 1 s cumulée, le légume est prêt. Relâcher B ou s’éloigner conserve l’avancement sur la planche. |
| Start | Mettre en pause et reprendre. Le chrono, la découpe et la marmite s’arrêtent ensemble. |

Une action incompatible laisse les objets en place et produit un son bref. C’est notamment le cas si la planche est occupée, si le saladier contient déjà le même légume ou si le plat présenté au guichet ne correspond à aucun ticket visible.

## Recettes et postes

| Plat | Préparation | Retrait |
|---|---|---|
| Soupe de tomate | Couper une tomate et la déposer dans la marmite vide. La cuisson démarre immédiatement et dure 8 s. | À partir de 8 s, A avec les mains vides retire un bol de soupe et libère la marmite. À 20 s après le dépôt, la soupe brûle. A avec les mains vides vide alors la marmite sur place. |
| Salade du jardin | Couper une tomate et un concombre, puis les déposer dans le saladier, dans l’ordre voulu. Le premier ingrédient reste visible pendant la préparation du second. | Dès le second dépôt, la salade est prête. Une nouvelle pression sur A, mains vides, prend le plat et libère le saladier. |

Les bacs fournissent les légumes crus à volonté. Sur la planche, A dépose le légume cru puis, après découpe, récupère le légume coupé. Les bols et assiettes sont fournis au retrait du plat. Le guichet accepte uniquement les plats terminés. La poubelle détruit l’objet tenu, y compris un plat complet, sans modifier les tickets. Le joueur peut donc corriger une erreur de prise sans attendre la fin de la manche.

## Plan du niveau

Chaque caractère représente une case de 16 × 16 px. Les dix colonnes et sept rangées occupent les 160 × 112 px supérieurs. Les 32 px du bas sont réservés aux informations de service.

```text
##T#D#C###
#........#
M........G
#...##...#
S........X
#...@....#
##########
```

| Repère | Signification |
|---|---|
| T · D · C | Bac de tomates, planche à découper, bac de concombres |
| M · S | Marmite, saladier |
| G · X | Guichet de livraison, poubelle |
| @ · . · # | Départ du cuisinier face au nord, sol praticable, obstacle fixe |

Les postes sont solides et s’utilisent depuis une case de sol adjacente. Le passage au nord de l’îlot central relie les réserves à la marmite. Le passage au sud relie le saladier au guichet. Pour essayer les deux recettes dès l’ouverture, lancer la première soupe, couper un concombre et le déposer dans le saladier, puis revenir à la marmite. Le concombre attendra pendant la livraison.

## Image et son

Le bandeau inférieur se lit sur deux lignes de 16 px. La première montre les deux tickets de gauche à droite, avec une silhouette de bol fumant ou d’assiette garnie. La seconde affiche le temps en `M:SS`, le nombre de plats livrés sur l’objectif du niveau et l’icône de l’objet tenu. Une case de ticket libérée en fin de file reste vide.

La planche montre trois étapes de découpe. La marmite bouillonne pendant la cuisson, laisse monter un panache de vapeur dès que la soupe est prête, puis montre une croûte noire si elle brûle. Un tintement à 8 s et un crépitement à 17 s signalent qu’il faut revenir. Pendant les trois dernières secondes avant de brûler, le panache accélère aussi. Chaque signal sonore a ainsi un indice visible à l’échelle réelle de l’écran.

## Réalisation

Utiliser **GB Studio 4.3.2**, référencé dans [l’inventaire local](.tools/TOOLS.md), avec une scène de cuisine en vue de dessus, une caméra fixe et le mode *Color Only*. Composer le décor en tuiles de 8 × 8 px, quatre tuiles par case de jeu. Dessiner les postes dans le décor et mettre à jour leurs tuiles quand leur état change. Réserver les sprites au cuisinier. L’écran de 160 × 144 px et les palettes de quatre couleurs par tuile guident la production des graphismes. [Documentation des décors de GB Studio](https://www.gbstudio.dev/docs/assets/backgrounds/)

Commencer par le trajet tomate → planche → marmite → guichet. Dès qu’il fonctionne dans une ROM, ajouter le saladier, les deux tickets et le chrono. Piloter le service et la marmite avec la même horloge de jeu afin que la cuisson continue pendant les déplacements et s’arrête en pause. Le livrable de **l’implémentation** sera le projet GB Studio éditable et une ROM `.gbc` jouable dans [BGB](.tools/bgb/bgb.exe). Les sources de [PyBoy 2.7.0](.tools/PyBoy-2.7.0/) sont disponibles pour automatiser ensuite des séquences d’entrées.

## Critères d’acceptation de l’alpha

| Essai sur la ROM en mode Game Boy Color | Résultat attendu |
|---|---|
| Lancer le service depuis le titre et préparer chaque recette avec la seule manette. | Tous les postes sont accessibles. Les deux plats peuvent être livrés et le compteur avance exactement une fois par livraison. |
| Servir la salade avant la soupe d’ouverture, puis présenter une autre salade. | La première salade fait apparaître le troisième ticket, une soupe. La seconde salade est refusée et reste en main. |
| Laisser une soupe dans la marmite pendant 20 s de jeu, vider la marmite et relancer une cuisson. | Les états prêt et brûlé se distinguent sans le son. Une nouvelle soupe peut être cuite et livrée dans la même partie. |
| Mettre en pause à mi-cuisson pendant 10 s réelles, puis reprendre. | Le chrono retrouve sa valeur et la soupe demande encore environ 4 s de jeu pour être prête. |
| Jouer à vitesse normale dans BGB, une fois jusqu’à six livraisons et une fois en laissant expirer le temps. | Un joueur seul peut gagner avec les réglages initiaux. Chaque issue affiche le bon bilan. A permet de rejouer immédiatement dans l’état initial. |

Les 120 s de service et la fenêtre de retrait de 12 s sont les premières valeurs à éprouver en jeu. Lors du premier essai solo, relever le temps de la sixième livraison et le nombre de soupes brûlées pour ajuster la difficulté.
