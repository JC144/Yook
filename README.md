# Yook

Ouvrez la ROM Game Boy Color [en français](build/rom/Yook-fr.gbc) ou [en anglais](build/rom/Yook-en.gbc) dans BGB. Appuyez sur **START**, choisissez **HISTOIRE**, puis un restaurant et un niveau. Utilisez **← / →** pour parcourir les choix, **A** pour valider et **B** pour revenir.

[**Deux tabliers**](assets/music/deux_tabliers.mp3), le thème de Yook, accompagne l’écran titre, les menus et le service. En cuisine, les bruits de découpe et de cuisson remplacent les percussions. Quand le chrono passe au rouge à **0:10**, la musique accélère d’un tiers. La pause et le carnet de recettes suspendent le morceau pendant le service. Pour modifier la boucle de 56 secondes, ouvrez [la partition](assets/music/deux_tabliers.uge) dans l’éditeur de musique de GB Studio.

Dans **PARAMÈTRES → MUSIQUE**, appuyez sur **A** pour couper ou réactiver la musique sur toute la cartouche. Les effets sonores restent actifs. Le jeu mémorise ce choix, y compris après une remise à zéro des étoiles.

La campagne compte **douze niveaux d’origine**. Le Fast-food ouvre en premier, suivi du Food Truck, du Phare et des Halles. Terminez les trois services d’un restaurant pour ouvrir le suivant. Chaque service réussi rapporte une à trois étoiles selon le temps de réalisation. Le jeu sauvegarde automatiquement le meilleur résultat de chaque niveau. Pour remettre la campagne d’origine à zéro, ouvrez **PARAMÈTRES** et appuyez sur **→** pour afficher **EFFACER**. Appuyez sur **A**, puis sur **→** et **A** pour confirmer.

## Multijoueur au câble Link

Reliez deux instances de la ROM avec le câble Link de votre émulateur. Les joueurs peuvent utiliser des langues différentes pour une même version du jeu. Dans BGB, choisissez **Link → Listen** sur une instance et **Link → Connect** sur l’autre. Sur chaque console, ouvrez **MULTI**, entre **HISTOIRE** et **ÉDITEUR**.

1. Le joueur au tablier rouge choisit **HÉBERGER**, puis un restaurant et un niveau.
2. Le joueur au tablier bleu choisit **REJOINDRE**. Le service démarre quand les deux consoles sont prêtes.

Les **douze niveaux d’origine** sont accessibles dès la première partie en duo. Chaque chef porte un objet et voit sa propre main dans le bandeau. Les deux chefs partagent les postes, les tickets et le chrono. L’un peut déposer un panini dans la presse et l’autre le reprendre pour le servir. **START** et **SELECT** ouvrent la pause et les recettes pour les deux. Au bilan, **A** relance le service et **B** quitte la session. Les étoiles du duo sont affichées au bilan et la progression Histoire reste indépendante.

Si le câble s’interrompt, le service attend les commandes manquantes. Rétablissez la liaison entre les mêmes instances pour reprendre, ou appuyez sur **B** lorsque **CÂBLE EN ATTENTE** apparaît pour sortir.

## Éditeur web de la campagne Histoire

Depuis la racine du dépôt, lancez la commande suivante avec Python 3.9 ou plus récent. Elle ouvre l’éditeur dans votre navigateur.

```powershell
python .tools/story_editor.py
```

Choisissez un restaurant et un niveau dans **Campaign library**. **New restaurant** crée un restaurant avec son premier niveau. **New level** ajoute un service à partir d’un plan vide, du plan du restaurant ou d’une copie du niveau en cours. Cliquez sur le nom du restaurant au-dessus du titre, ou sur le crayon à côté du niveau, pour le renommer dans les deux langues ou le déplacer dans la campagne.

Dans **Tile palette**, choisissez une case puis peignez le plan de 10 × 7 cases par clic ou glisser. Réglez la durée et les seuils en secondes dans **Service settings**. **Order queue** accepte jusqu’à huit tickets. Le menu **⋯** d’un ticket permet de le déplacer ou de le retirer. L’éditeur conserve le brouillon dans ce navigateur et signale les postes manquants ou inaccessibles avant l’export.

Dans **Kitchen appearance**, choisissez le meuble, le mur et le sol du niveau. Chaque réglage hérite du thème du restaurant par défaut. Les équipements et les réserves gardent leurs couleurs propres sur tous les meubles. Les plans de travail voisins se raccordent horizontalement. Le tiroir apparaît au-dessus du sol, du départ du chef ou du bord inférieur du plan. Si un autre meuble ou un mur occupe la case juste en dessous, un dessin agrandi de l’équipement ou de la réserve occupe les 16 × 16 pixels. Le gril montre les mêmes étapes de cuisson dans chaque restaurant et dans les cuisines personnalisées. La [planche des équipements et des réserves](story-editor/kitchen-asset-board.png) présente les deux dessins côte à côte.

Pour placer un hublot ou une roue, choisissez **Kitchen → Wall**, puis une option de **Paint variation**. **Floor** propose une réparation, des rayures et une route. Pour tracer la chaussée du Food Truck, choisissez **Floor → Road** et peignez une rangée horizontale. Les tirets blancs s’alignent d’une case à l’autre. Choisissez **Plain** pour enlever un motif. Le hublot est un décor de mur. Le poste **Serving window** permet de servir les commandes. **Wall skin** permet aussi de peindre une autre texture sur une seule case ou de l’appliquer à tous les murs.

Les champs facultatifs du JSON sont `cabinetSkin`, `wallSkin` et `floorSkin`. Les thèmes sont `fast_food`, `food_truck`, `lighthouse` et `market`. Les murs acceptent aussi `original`. Les textures locales (`wallSkins`) et les motifs (`wallVariations` et `floorVariations`) utilisent le numéro de case de 0 à 69. Par exemple, `"wallVariations": {"62":"porthole"}` place un hublot sur le troisième mur de la dernière rangée. Les codes du plan, les collisions et les recettes restent indépendants de ces choix.

**Export JSON** télécharge toute la campagne. **Import JSON** rouvre ce fichier pour continuer les modifications. Pour essayer l’export dans les deux langues, passez son chemin au compilateur.

```powershell
python .tools/build_roms.py --story "chemin/vers/story.json"
```

Pour en faire la campagne du projet, copiez l’export à la place de [story-editor/story.json](story-editor/story.json). La compilation habituelle l’utilise automatiquement. Pour exporter depuis GB Studio, exécutez d’abord `python .tools/story_campaign.py` pour actualiser les tables françaises. Le format version 1 suit l’ordre des restaurants et des niveaux dans le JSON. Chaque niveau possède un emplacement de médaille stable (`slot`, de 0 à 63), sa durée, ses deux seuils et sa file de plats. Le champ facultatif `layout` contient sept lignes de dix caractères. Le plan du thème s’applique en son absence. Les codes des cases et les recettes figurent dans [kitchens.json](story-editor/kitchens.json). Pour jouer en duo, compilez les deux cartouches avec la même campagne.

## Éditeur de sprites Game Boy Color

Depuis la racine du dépôt, lancez l’éditeur avec Python et Pillow. Le lien **Sprite editor** dans l’éditeur Histoire ouvre le même outil.

```powershell
python .tools/story_editor.py --sprites
```

Choisissez un équipement ou une réserve dans **Sprite library**, puis une image dans **Frames**. **With drawer** modifie les 16 × 12 pixels au-dessus du tiroir. **Overhead** modifie la vue de 16 × 16 pixels utilisée lorsqu’une case solide se trouve juste en dessous. **In-game preview** montre le résultat avec la finition et les raccords du meuble.

Cliquez ou glissez avec **Pencil** pour peindre, utilisez **Fill** pour remplir une zone et **Picker** pour prélever une teinte. Les touches **1–4** sélectionnent une teinte. **Ctrl+Z** annule un trait. **Restore drawing** rétablit le dessin d’origine pour la vue et l’image sélectionnées.

**Save to project** enregistre toutes les retouches dans [fixture-overrides.json](story-editor/fixture-overrides.json). Pour les jouer en français et en anglais, lancez `python .tools/build_roms.py`. Pour actualiser les images de l’éditeur Histoire et les ressources du projet GB Studio, lancez `python .tools/draw_art.py --graphics-only`, puis rechargez l’éditeur.

## Éditeur de niveaux sur cartouche

Depuis **HISTOIRE** dans le menu principal, appuyez deux fois sur **→**, puis sur **A** pour ouvrir **ÉDITEUR**. La bibliothèque offre **huit emplacements**. Avec **← / →**, choisissez une création ou **Nouvelle cuisine**. Commencez sur un plan vide ou reprenez la disposition du Phare, du Fast-food ou du Food Truck. Chaque modification est sauvegardée sur la cartouche.

Sous le plan, **OUTIL** montre à gauche ce que vous allez poser et **CASE** montre à droite ce qui se trouve sous le curseur. Les deux aperçus suivent les motifs et les raccords des meubles. **B** revient au menu précédent.

| Écran | Utilisation |
|---|---|
| **Plan** | Déplacez le curseur à la croix. **SELECT** ouvre la palette, **↑ / ↓** choisit un élément, **← / →** change de page et **A** équipe l’outil. Sur le plan, **A** pose l’élément. Le sol permet d’effacer une case. Reposer le chef ou un appareil le déplace. Les réserves d’ingrédients et de vaisselle peuvent être répétées. Dans la palette, **START** ouvre les réglages du meuble, du mur, du sol et des motifs à peindre. **SELECT** annule la dernière pose. |
| **Recettes** | **A** active un plat. **SELECT** montre ses ingrédients, ses ustensiles et les postes déjà placés. Les six recettes peuvent partager la même cuisine. Pour retirer un plat déjà commandé, retirez d’abord ses tickets. |
| **Commandes** | Écrivez une file de 1 à 8 tickets. **↑ / ↓** choisit un ticket ou la ligne d’ajout, **A** choisit le plat, **← / →** déplace le ticket et **SELECT** le retire. Un même plat peut revenir plusieurs fois. Pendant le service, le guichet accepte chacun des deux tickets visibles. |
| **Chrono / étoiles** | Réglez la durée de 5 s à 4 min 10 s et les deux seuils d’étoiles par pas de 5 s. |
| **Nom** | **← / →** choisit l’une des douze positions, **↑ / ↓** change le caractère et **A** enregistre le nom. |

**Tester**, ou **START** depuis le plan, lance un essai. Si un poste manque ou est inaccessible depuis le départ du chef, **A** ramène au plan avec l’outil ou la case à corriger. Après l’essai, le bilan affiche le temps réalisé. **A** ouvre le chrono et **B** retrouve la case en cours d’édition.

Choisissez **Publier le niveau** pour faire apparaître le niveau dans **HISTOIRE → MES RESTOS**, après Les Halles. Ce restaurant devient accessible dès la première publication. **Jouer** depuis l’éditeur et jouer depuis la campagne alimentent le même record. Un essai de l’éditeur sert à régler la difficulté.

La bibliothèque permet aussi de dupliquer, réordonner ou supprimer une cuisine. Modifier son plan, ses recettes, ses tickets ou son chrono la remet en brouillon et réinitialise ses étoiles. Pour conserver une version jouée, dupliquez-la avant modification. **PARAMÈTRES → Effacer** conserve les créations et leurs records.

## En cuisine

En cuisine, **START** ouvre le menu de pause sur **REPRENDRE**. Déplacez la spatule avec **↑ / ↓** et validez avec **A**. **REPRENDRE** relance le chrono, **RECETTES** ouvre le carnet et **QUITTER** abandonne le service pour revenir au choix du niveau. **START** reprend directement le service, même depuis une fiche.

**SELECT** ouvre aussi les recettes depuis le choix du niveau, la cuisine ou le menu de pause. Feuilletez avec **← / →** et revenez à l’écran précédent avec **B** ou **SELECT**. La cuisson et le chrono attendent pendant la lecture.

| Touche | Action |
|---|---|
| Croix | Se déplacer ou se tourner vers un poste |
| A | Prendre, déposer, servir ou jeter l’objet tenu |
| B maintenu | Couper sur la planche ou mélanger la pâte dans le bol, les mains vides |
| START | Mettre en pause ou reprendre |
| SELECT | Consulter les recettes du niveau |

### Fast-food

- **Burger.** Prenez un steak haché cru en haut à gauche et posez-le sur le gril juste en dessous. Pendant les 6 secondes de cuisson, posez un pain sur le poste burger, juste au-dessus du bac à pains. Coupez une tomate à la planche. Ajoutez le steak cuit et la tomate coupée sur le pain, dans l’ordre voulu. Prenez le burger avec **A**.
- **Salade de laitue.** Prenez une assiette sous le gril et posez-la sur le comptoir en haut, juste à droite de la laitue. Ajoutez une tomate coupée et une feuille de laitue crue, puis reprenez l’assiette garnie avec **A**.

### Food Truck

- **Panini chaud.** À gauche de l’allée, prenez un panini dans la réserve du haut. Retournez-vous vers la presse du bas et déposez-le. Il est chaud après 4 secondes.
- **Gaufre.** Prenez un sachet en bas, au milieu du camion. Posez-le dans le bol sur le comptoir d’en face et maintenez **B** une seconde pour mélanger. Prenez la pâte avec **A**, déposez-la dans le gaufrier en haut à droite et retirez la gaufre après 6 secondes. La presse et le gaufrier peuvent cuire en même temps.

### Le Phare et Les Halles

- **Salade du jardin.** Prenez une assiette sur la pile en bas à gauche et posez-la sur le plan de travail juste au-dessus. Ajoutez une tomate et un concombre coupés, dans l’ordre voulu. Appuyez sur **A** les mains vides pour prendre l’assiette garnie.
- **Soupe.** Coupez une tomate et déposez-la dans la marmite. Après 8 secondes, la vapeur indique que la soupe est prête. Prenez un bol sur la pile juste au-dessus de la marmite. Revenez face à la marmite et appuyez sur **A** pour le remplir. Le crépitement à 17 secondes vous laisse encore 3 secondes avant que la soupe brûle.

Dans chaque cuisine, deux emplacements permettent de garder des plats prêts. Dans le camion, ils se trouvent sur le comptoir du bas. Appuyez sur **A** pour poser un plat, puis sur **A** les mains vides pour le reprendre. Le guichet accepte chacun des deux tickets affichés.

En **HISTOIRE**, le bilan reste affiché quatre secondes. Appuyez sur **A** ou **B** pour revenir plus vite au choix du niveau. Après une victoire, le jeu sélectionne le prochain niveau sans étoile. Il propose d’abord les niveaux restants du restaurant en cours, puis passe au suivant. Si tous les niveaux sont terminés ou si le temps est écoulé, le dernier niveau joué reste sélectionné. **A** lance le niveau affiché.

## Modifier et compiler

Les textes affichés dans le jeu se modifient dans [textes.json](textes.json). Chaque clé rassemble les versions `fr` et `en`. Les menus, les fiches recettes, les tickets et les décors utilisent ces mêmes entrées. Pour renommer une option, modifiez sa traduction. Un libellé peut en reprendre un autre avec sa clé entre accolades. Ainsi, `MODE {menu.story}` suit automatiquement le nom du menu Histoire. Le champ facultatif `fit` indique la place ou la police utilisée à l’écran. Les champs comme `{n}` reçoivent leur valeur en jeu. Dans les recettes, `\n` passe à la ligne et chaque ligne dispose de 18 cases.

Pour fabriquer les deux cartouches avec Python, Pillow et la [CLI de GB Studio 4.3.2](https://github.com/chrismaltby/gb-studio/tree/v4.3.2#gb-studio-cli), lancez depuis la racine du dépôt :

```powershell
python .tools/build_roms.py
```

La commande vérifie les deux traductions, les glyphes et la place disponible avant de compiler chaque langue dans une copie temporaire du projet. Les sorties sont `build/rom/Yook-fr.gbc` et `build/rom/Yook-en.gbc`. Le script reconnaît la CLI locale sous `.tools/gb-studio-cli` ou la commande `gb-studio-cli` du PATH. L’option `--cli CHEMIN` permet de choisir une autre installation. Sous Windows, pour une CLI 4.3.2 compilée depuis les sources, copiez son dossier `out/cli` dans `.webpack/cli` de la même installation afin qu’elle retrouve ses ressources.

Pour travailler dans l’éditeur, ouvrez [Yook.gbsproj](Yook.gbsproj) dans **GB Studio 4.3.2**. Après avoir modifié le catalogue, `python .tools/draw_art.py --graphics-only` actualise les ressources françaises du projet. **Jeu → Exporter sous → Export ROM** exporte cette version.

Les durées, les commandes et les seuils d’étoiles de la campagne sont définis dans [story.json](story-editor/story.json). Les déplacements, les recettes et l’horloge de cuisine se trouvent dans [service.c](plugins/phare/engine/src/service.c). La commande `python .tools/draw_art.py` régénère les décors et leurs palettes.

## Essais sur la ROM

Pour choisir directement l’un des douze niveaux, ouvrez la [ROM de test](build/test-complet/Yook-test.gbc) dans BGB. Elle charge automatiquement le fichier `Yook-test.sav` placé à côté d’elle. Chaque niveau affiche trois étoiles. Pour recréer cette paire après une compilation, copiez la ROM et la [sauvegarde complète](tests/saves/Yook.sav) dans un même dossier sous les noms `Yook-test.gbc` et `Yook-test.sav`.

Avec Python, Pillow et PyBoy 2.7.0 installés, lancez les parcours à la manette. Le premier vérifie les douze niveaux, les recettes, les étoiles et la sauvegarde. Le second contrôle la cuisine du Phare et rejoue la victoire et l’expiration dans BGB à vitesse normale. Le troisième construit des cuisines dans l’éditeur, y sert les six recettes et vérifie leur publication, leurs records et la réutilisation des emplacements.

```powershell
python .tools/check_campaign.py build/rom/Yook-fr.gbc
python .tools/check_service.py build/rom/Yook-fr.gbc --bgb
python .tools/check_workshop.py build/rom/Yook-en.gbc
python tests/check_music.py build/rom/Yook-fr.gbc
python .tools/check_link.py build/rom/Yook-fr.gbc --guest-rom build/rom/Yook-en.gbc --loss
```

Le test musical vérifie la mémorisation du réglage, les effets sonores avec et sans musique, la pause et le changement de tempo. Le test Link démarre deux instances de BGB et fait servir à J2 un panini cuit par J1. L’option `--loss` interrompt les données dans un sens et injecte des erreurs pendant le service.
