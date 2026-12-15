# Yook — Spécification Game Boy Color

## Accueil et campagne

Deux cuisiniers apparaissent derrière l’enseigne Yook. Le bouton START pulse sous le titre. Start ouvre le menu principal. À chaque écran, la croix fait défiler un seul choix à la fois. Une flèche indique chaque direction disponible. A valide et B revient à l’écran précédent.

**HISTOIRE** ouvre le choix du restaurant, puis celui du niveau. Le Fast-food est ouvert dès le début. Les trois services de chaque restaurant débloquent le suivant, dans l’ordre Fast-food, Food Truck, Le Phare, Les Halles. Les niveaux d’un restaurant ouvert sont tous accessibles. Chaque fiche affiche le nombre de plats à livrer, la durée du service et les étoiles déjà obtenues.

Le tableau indique le temps de réalisation maximal pour chaque note. Tout service terminé dans le temps imparti rapporte au moins une étoile. Seul le meilleur résultat de chaque niveau est conservé sur la cartouche. La livraison de la dernière image précède l’expiration. Le temps réalisé est arrondi à la seconde supérieure et plafonné à la durée du niveau, y compris à 255 secondes.

La sauvegarde de campagne v3 conserve les 64 emplacements de deux bits et le réglage de musique à leurs adresses historiques. Chaque emplacement possède une empreinte de 32 bits entre `0xB100` et `0xB1FF` en banque 0, après les deux révisions de l’atelier. Les anciennes sauvegardes sont lues avec les empreintes figées des douze niveaux d’origine. Le jeu les migre lors de la première écriture des médailles. Un niveau remplacé n’hérite pas du record précédent. Renommer, déplacer ou redécorer un niveau conserve son record si son emplacement reste identique.

| Restaurant | Niveau | Plats | Durée | ★★★ | ★★ |
|---|---|---:|---:|---:|---:|
| Fast-food | 1 | 5 | 1 min 50 s | 1 min 15 s | 1 min 35 s |
| Fast-food | 2 | 6 | 2 min 05 s | 1 min 25 s | 1 min 45 s |
| Fast-food | 3 | 8 | 2 min 25 s | 1 min 45 s | 2 min 05 s |
| Food Truck | 1 | 5 | 1 min 15 s | 44 s | 1 min |
| Food Truck | 2 | 6 | 1 min 25 s | 55 s | 1 min 10 s |
| Food Truck | 3 | 8 | 1 min 40 s | 1 min 08 s | 1 min 24 s |
| Le Phare | 1 | 6 | 2 min | 1 min 20 s | 1 min 40 s |
| Le Phare | 2 | 5 | 1 min 35 s | 55 s | 1 min 15 s |
| Le Phare | 3 | 7 | 2 min 05 s | 1 min 25 s | 1 min 45 s |
| Les Halles | 1 | 6 | 1 min 40 s | 1 min | 1 min 20 s |
| Les Halles | 2 | 7 | 1 min 50 s | 1 min 15 s | 1 min 35 s |
| Les Halles | 3 | 8 | 2 min 15 s | 1 min 35 s | 1 min 55 s |

**PARAMÈTRES** s’ouvre sur **MUSIQUE**. A active ou désactive le thème du titre, des menus et des services. Chaque cartouche mémorise son réglage. La musique est active par défaut, y compris avec une ancienne sauvegarde. Les effets sonores restent audibles dans les deux cas.

La flèche droite affiche **EFFACER** avec le libellé **TOUTES LES DONNÉES**. La confirmation s’ouvre sur « Annuler ». Confirmer « Effacer » remet les étoiles à zéro et ramène la campagne au Fast-food. Le réglage musical est conservé.

## Coopération à deux

**MULTI** se trouve entre **HISTOIRE** et **ÉDITEUR**. L’hôte choisit l’un des douze services d’origine, y compris sur une cartouche vierge. L’invité rejoint le niveau choisi via le câble Link. Les deux chefs peuvent se croiser dans l’allée du Food Truck. Chaque console affiche les deux tabliers et l’objet tenu par son joueur. Les appareils, la file, les livraisons, la pause et le bilan sont communs.

L’hôte fournit l’horloge série standard. Le protocole 4 utilise les quatre octets disponibles dans la demande de connexion pour transmettre les 32 premiers bits du SHA-256 de la suite ordonnée des niveaux. Chaque niveau est décrit par `rulesVersion`, ses sept lignes de cases logiques, les commandes, la durée et les deux seuils. Une évolution incompatible des règles de jeu doit incrémenter `rulesVersion` dans `kitchens.json`. Les traductions, les textures, les emplacements de sauvegarde et la signature GB Studio restent hors de l’empreinte. Une incompatibilité bloque le départ et s’affiche sur les deux consoles. Les consoles numérotent les blocs de commandes, contrôlent leur CRC-16 et répètent le bloc précédent avec le bloc courant. Chaque bloc accepté une fois fait avancer la simulation des deux côtés dans le même ordre, J1 puis J2. Une interruption suspend la simulation à la prochaine commande manquante. Les mêmes consoles peuvent reprendre après reconnexion ou quitter depuis l’écran d’attente.

## Éditeur

Le menu principal donne accès à huit créations sauvegardées. Une création contient un nom de douze caractères au maximum, un plan de 10 × 7 cases, une sélection parmi les six recettes, une file de huit tickets au maximum, la durée et les seuils d’étoiles. Le plan, les collisions et les interactions du service utilisent les mêmes cases. Le départ du chef, le guichet, les appareils et chacun des deux rangements se déplacent individuellement. Les bacs et piles de vaisselle peuvent occuper plusieurs cases.

Les écrans de l’éditeur reprennent les illustrations et la typographie du menu principal. Les commandes sont décrites dans le guide de jeu. Sous le plan, deux colonnes affichent le nom et le dessin de chaque élément. **OUTIL** à gauche prévisualise la pose et **CASE** à droite montre le contenu actuel sous le curseur.

Une cuisine incomplète peut rester en brouillon. Pour la tester ou l’ajouter à la campagne, elle doit proposer au moins un ticket, un départ de chef et un guichet accessible. Pour chaque plat commandé, le chef doit pouvoir atteindre une case de sol adjacente à chaque poste nécessaire, y compris les contenants. Face à un poste bloqué, la commande de correction place le curseur sur la case concernée. Le test en temps réel permet à l’auteur d’évaluer la durée choisie.

Les créations publiées figurent dans **MES RESTOS**, à la suite des quatre restaurants et dans l’ordre choisi dans l’éditeur. Les deux accès partagent le même enregistrement et les mêmes étoiles. Tester un niveau ouvre le service avec ses deux premiers tickets, ou un seul pour une file d’un plat. Le bilan d’essai donne le temps écoulé. On peut ensuite régler le chrono ou retrouver le curseur du plan. Une modification de difficulté remet la création en brouillon. Permuter deux tickets identiques déplace uniquement le curseur. La publication et le record restent inchangés. La remise à zéro de la campagne d’origine préserve la bibliothèque.

## Une cuisine, un service, un joueur

Le dernier ferry repart dans deux minutes. À la cantine du phare, un seul cuisinier doit servir **six commandes en 120 secondes**. La cuisine tient sur un écran. Depuis la planche à découper, on voit à la fois les tickets au guichet et la vapeur qui s’échappe de la marmite.

Ce premier service introduit une décision simple. Une soupe cuit toute seule pendant que le joueur travaille. A-t-il le temps de finir une salade avant de revenir la chercher ?

## Déroulement d’une partie

- **Avant le service.** Valider un niveau lance le chrono et révèle les deux premiers tickets.
- **Pause.** START affiche REPRENDRE, RECETTES et QUITTER, dans cet ordre. La spatule commence sur REPRENDRE. Haut et bas la déplacent d’une ligne, A valide. QUITTER abandonne le service et ramène au choix du niveau. START reprend directement le service, y compris depuis une fiche ouverte en cuisine.
- **Fiches recettes.** SELECT ouvre le carnet depuis le choix du niveau, pendant le service ou en pause. Il présente chaque plat commandé une seule fois, dans son ordre d’apparition. Chaque fiche illustre les ingrédients et décrit les trois étapes de préparation. Gauche et droite changent de fiche. B ou SELECT ramène à l’écran précédent. Le chrono, la découpe et la cuisson restent suspendus pendant toute la lecture.
- **Pendant le service.** Au premier niveau du Phare, les six tickets suivent l’ordre soupe, salade, soupe, salade, salade, soupe. Deux sont visibles à la fois. Le joueur peut servir l’un ou l’autre. Une livraison valide retire le plus ancien ticket correspondant, avance le compteur d’un plat et révèle le ticket suivant s’il en reste un.
- **Fin du service.** La dernière livraison déclenche aussitôt la victoire. Une livraison effectuée sur le dernier instant de jeu compte avant l’évaluation du chrono. Le bilan indique le nombre de plats servis et, en cas de victoire, les étoiles obtenues sur cet essai et le temps restant.
- **Retour en Histoire.** Le bilan revient au choix du niveau après quatre secondes ou dès que le joueur appuie sur A ou B. Après une victoire, la sélection avance jusqu’au prochain niveau sans étoile. Elle reprend au début du restaurant s’il reste un niveau à terminer, puis passe aux restaurants suivants une fois celui-ci terminé. Dans MES RESTOS, la recherche suit uniquement l’ordre des créations publiées. Si tous les niveaux sont terminés ou si le temps est écoulé, la sélection reste sur le dernier niveau joué.

## Commandes

| Touche | Effet en cuisine |
|---|---|
| Croix | Se déplacer dans quatre directions, sur une grille de 16 × 16 px. Viser initialement un pas en 0,15 s. Appuyer vers un poste oriente le cuisinier face à lui, même si le poste bloque le déplacement. |
| A | Prendre, déposer ou servir au poste situé dans la case immédiatement devant soi. Une pression effectue un seul transfert. Le cuisinier transporte un objet à la fois. |
| B maintenu | Couper un légume posé sur la planche, mains vides et face à elle. Après 1 s cumulée, le légume est prêt. Relâcher B ou s’éloigner conserve l’avancement sur la planche. |
| Start | Mettre en pause et reprendre. Le chrono, la découpe et la marmite s’arrêtent ensemble. |
| Select | Ouvrir ou fermer les fiches recettes. |

Une action incompatible laisse les objets en place et produit un son bref. C’est notamment le cas si le joueur tente de dresser sur le plan de travail nu, d’ajouter deux fois le même légume ou de retirer la soupe cuite les mains vides.

## Recettes et postes

| Plat | Préparation | Retrait |
|---|---|---|
| Soupe de tomate | Couper une tomate et la déposer dans la marmite vide. La cuisson démarre immédiatement et dure 8 s. | Dès que la vapeur apparaît, prendre un bol vide sur la pile. Face à la marmite, A remplit le bol et libère la marmite. À 20 s après le dépôt, la soupe brûle. A avec les mains vides permet alors de nettoyer la marmite. |
| Salade du jardin | Prendre une assiette vide sur la pile et la poser sur le plan de travail. Y déposer une tomate et un concombre coupés, dans l’ordre voulu. Le premier légume reste sur l’assiette pendant la préparation du second. | Après le second dépôt, A avec les mains vides prend l’assiette garnie et libère le plan de travail. Il faut une nouvelle assiette pour la salade suivante. |

Les bacs fournissent les légumes crus à volonté. Sur la planche, A dépose le légume cru puis, après découpe, récupère le légume coupé. Les piles de vaisselle fournissent un bol ou une assiette par pression sur A, les mains vides. Le guichet accepte uniquement les plats terminés correspondant à un ticket visible. La poubelle détruit l’objet tenu, y compris un plat complet, sans modifier les tickets.

### Fast-food et Food Truck

| Plat | Préparation | Cuisson et retrait |
|---|---|---|
| Burger | Poser un pain sur le poste burger. Ajouter une tomate coupée et un steak haché cuit, dans l’ordre voulu. | Le steak haché cuit sur le gril en 6 s et brûle à 18 s. Reprendre le steak, puis le burger assemblé, avec A les mains vides. |
| Salade de laitue | Poser une assiette au poste salade. Ajouter une tomate coupée et de la laitue crue. | A les mains vides prend la salade. |
| Panini chaud | Déposer un panini de la réserve dans la presse. | Prêt à 4 s, brûlé à 14 s. A les mains vides retire le panini. |
| Gaufre | Poser un sachet dans le bol. Tenir B pendant 1 s pour mélanger, puis prendre la pâte avec A et la verser dans le gaufrier. | Prête à 6 s, brûlée à 16 s. A les mains vides retire la gaufre. |

Le Food Truck comporte une allée horizontale de huit cases. La réserve de paninis, le bol et le gaufrier sont au nord. La presse, le bac à sachets, les deux emplacements de stockage et la poubelle sont au sud. Le guichet occupe l’extrémité est. Chaque appareil gère sa cuisson et émet un avertissement trois secondes avant de brûler. A les mains vides nettoie un appareil brûlé.

## Plan du Phare

Chaque caractère représente une case de 16 × 16 px. Les dix colonnes et sept rangées occupent les 160 × 112 px supérieurs. Les 32 px du bas sont réservés aux informations de service.

```text
##T#D#C###
B........#
M........G
#...IJ...#
S........X
A...@....#
##########
```

| Repère | Signification |
|---|---|
| T · D · C | Bac de tomates, planche à découper, bac de concombres |
| B · M | Pile de bols, marmite |
| S · A | Plan de travail pour la salade, pile d’assiettes |
| I · J | Deux emplacements indépendants de l’îlot central, chacun pour un plat prêt |
| G · X | Guichet de livraison, poubelle |
| @ · . · # | Départ du cuisinier face au nord, sol praticable, obstacle fixe |

Les postes sont solides et s’utilisent depuis une case de sol adjacente. Pour avancer les deux recettes en parallèle, lancer la première soupe, poser une assiette sur le plan de travail, puis y déposer un concombre coupé. Dès que la vapeur apparaît, prendre un bol et servir la soupe. Le concombre attend sur l’assiette jusqu’au retour du cuisinier.

## Image et son

En cuisine, les deux mélodies et la basse de *Deux tabliers* se poursuivent. La découpe, le mélange, le gril et les alertes de cuisson disposent du canal de bruit. Une livraison ou un refus prend brièvement la place de l’une des mélodies. Le tempo augmente d’un tiers dès que le chrono affiche 0:10, ou dès le début d’un service de dix secondes ou moins. La pause et les recettes suspendent la musique en cuisine. Le bilan interrompt le morceau et le menu retrouve le tempo normal.

Chaque équipement et chaque réserve occupe une case de 16 × 16 px. Au-dessus du sol, du départ du chef ou du bord inférieur de la carte, le symbole et ses états occupent les douze rangées supérieures. Les quatre rangées du bas montrent un tiroir à la couleur du meuble. Au-dessus d’un autre meuble ou d’un mur, chaque état dispose d’un dessin pleine case dans la palette de l’objet. Les chants latéraux se raccordent aux cases solides voisines. Les deux dessins du gril montrent la viande crue, les marques de cuisson, la fumée d’avertissement et la viande brûlée.

Le restaurant fournit les styles du meuble, des murs et du sol que le niveau peut remplacer individuellement. Les motifs locaux se posent sur le terrain. Un hublot et une roue restent des murs solides. Les réparations, les rayures et la route sont des motifs de sol praticables, y compris au départ du chef. Dans les trois services du Food Truck, la route passe sous les roues et reste séparée de l’allée par la carrosserie.

Le bandeau inférieur se lit sur deux lignes de 16 px. La première montre les deux tickets de gauche à droite, avec une silhouette de bol fumant ou d’assiette garnie. La seconde affiche le temps en `M:SS`, le nombre de plats livrés sur l’objectif du niveau et l’icône de l’objet tenu. Une case de ticket libérée en fin de file reste vide.

La planche montre trois étapes de découpe. La marmite bouillonne pendant la cuisson. À 8 s, un panache de vapeur indique en silence que la soupe est prête. À 17 s, un crépitement retentit et la vapeur accélère. Trois secondes plus tard, la soupe brûle et une croûte noire apparaît.

## Réalisation

Utiliser **GB Studio 4.3.2**, référencé dans [l’inventaire local](.tools/TOOLS.md), avec une scène de cuisine en vue de dessus, une caméra fixe et le mode *Color Only*. Composer le décor en tuiles de 8 × 8 px, quatre tuiles par case de jeu. Dessiner les postes dans le décor et mettre à jour leurs tuiles quand leur état change. Réserver les sprites au cuisinier. L’écran de 160 × 144 px et les palettes de quatre couleurs par tuile guident la production des graphismes. [Documentation des décors de GB Studio](https://www.gbstudio.dev/docs/assets/backgrounds/)

Dessiner dans le décor les deux piles de vaisselle et les états du plan de travail (nu, assiette vide, premier légume, salade prête). Piloter le service et la marmite avec la même horloge de jeu afin que la cuisson continue pendant les déplacements et s’arrête en pause. Le livrable de **l’implémentation** sera le projet GB Studio éditable et une ROM `.gbc` jouable dans [BGB](.tools/bgb/bgb.exe). Les sources de [PyBoy 2.7.0](.tools/PyBoy-2.7.0/) sont disponibles pour automatiser ensuite des séquences d’entrées.

## Critères d’acceptation de l’alpha

| Essai sur la ROM en mode Game Boy Color | Résultat attendu |
|---|---|
| Lancer le service depuis le titre et préparer chaque recette avec la seule manette. | Tous les postes sont accessibles. Les deux plats peuvent être livrés et le compteur avance exactement une fois par livraison. |
| Présenter un légume coupé au plan de travail nu, puis dresser la salade sur une assiette. | Le premier essai laisse le légume en main. Une fois l’assiette posée, chaque légume peut y être déposé et le retrait de la salade libère le poste. |
| Essayer de retirer une soupe prête les mains vides, puis avec un bol. | La soupe reste dans la marmite au premier essai. Au second, le bol rempli peut être livré au guichet. |
| Poser une soupe sur une case de l’îlot central et une salade sur l’autre, puis les reprendre dans l’ordre voulu. | Chaque case conserve un seul plat prêt. A dépose sur une case libre ou reprend le plat visé les mains vides. Seule la livraison au guichet fait avancer le compteur. |
| Servir la salade avant la soupe d’ouverture, puis présenter une autre salade. | La première salade fait apparaître le troisième ticket, une soupe. La seconde salade est refusée et reste en main. |
| Laisser une soupe dans la marmite pendant 20 s de jeu, vider la marmite et relancer une cuisson. | Les états prêt et brûlé se distinguent sans le son. Une nouvelle soupe peut être cuite et livrée dans la même partie. |
| Mettre en pause à mi-cuisson pendant 10 s réelles, puis reprendre. | Le chrono retrouve sa valeur et la soupe demande encore environ 4 s de jeu pour être prête. |
| Jouer à vitesse normale dans BGB, une fois jusqu’à six livraisons et une fois en laissant expirer le temps. | Chaque issue affiche le bon bilan puis le choix du niveau. A lance le service sélectionné avec son chrono initial, les mains et les postes vides. |

Les 120 s de service et la fenêtre de retrait de 12 s sont les premières valeurs à éprouver en jeu. Lors du premier essai solo, relever le temps de la sixième livraison et le nombre de soupes brûlées pour ajuster la difficulté.
