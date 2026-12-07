# Yook

Ouvrez la [ROM Game Boy Color](build/rom/Yook.gbc) dans BGB. Appuyez sur **START**, choisissez **Campaign**, puis un restaurant et un niveau. Utilisez **← / →** pour parcourir les choix, **A** pour valider et **B** pour revenir.

La campagne compte **douze niveaux**. Le Fast-food ouvre en premier, suivi du Food Truck, du Phare et des Halles. Terminez les trois services d’un restaurant pour ouvrir le suivant. Chaque service réussi rapporte une à trois étoiles selon le temps de réalisation. Le jeu sauvegarde automatiquement le meilleur résultat de chaque niveau. Pour remettre la campagne à zéro, ouvrez **Settings**, choisissez **Effacer**, puis confirmez avec **→** et **A**.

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

- **Burger.** Prenez un steak cru en haut à gauche et posez-le sur le gril juste en dessous. Pendant les 6 secondes de cuisson, posez un pain sur le poste burger, juste au-dessus du bac à pains. Coupez une tomate à la planche. Ajoutez le steak cuit et la tomate coupée sur le pain, dans l’ordre voulu. Prenez le burger avec **A**.
- **Salade de laitue.** Posez une assiette sur le comptoir en bas à droite. Ajoutez une tomate coupée et une feuille de laitue crue, puis reprenez l’assiette garnie avec **A**.

### Food Truck

- **Panini chaud.** À gauche de l’allée, prenez un panini dans la réserve du haut. Retournez-vous vers la presse du bas et déposez-le. Il est chaud après 4 secondes.
- **Gaufre.** Prenez un sachet en bas, au milieu du camion. Posez-le dans le bol sur le comptoir d’en face et maintenez **B** une seconde pour mélanger. Prenez la pâte avec **A**, déposez-la dans le gaufrier en haut à droite et retirez la gaufre après 6 secondes. La presse et le gaufrier peuvent cuire en même temps.

### Le Phare et Les Halles

- **Salade du jardin.** Prenez une assiette sur la pile en bas à gauche et posez-la sur le plan de travail juste au-dessus. Ajoutez une tomate et un concombre coupés, dans l’ordre voulu. Appuyez sur **A** les mains vides pour prendre l’assiette garnie.
- **Soupe.** Coupez une tomate et déposez-la dans la marmite. Au tintement après 8 secondes, prenez un bol sur la pile juste au-dessus de la marmite. Revenez face à la marmite et appuyez sur **A** pour le remplir. Le crépitement à 17 secondes vous laisse encore 3 secondes avant que la soupe brûle.

Dans chaque cuisine, deux emplacements permettent de garder des plats prêts. Dans le camion, ils se trouvent sur le comptoir du bas. Appuyez sur **A** pour poser un plat, puis sur **A** les mains vides pour le reprendre. Le guichet accepte chacun des deux tickets affichés.

Au bilan, **A** relance le même service et **B** revient au choix du niveau.

## Modifier et compiler

Ouvrez [Yook.gbsproj](Yook.gbsproj) dans **GB Studio 4.3.2**. Le menu **Jeu → Exporter sous → Export ROM** reconstruit la cartouche dans `build/rom`.

Les durées, les commandes et les seuils d’étoiles sont définis dans [campaign.c](plugins/phare/engine/src/campaign.c). Les déplacements, les recettes et l’horloge de cuisine se trouvent dans [service.c](plugins/phare/engine/src/service.c). La commande `python .tools/draw_art.py` régénère les décors et leurs palettes.

## Essais sur la ROM

Pour choisir directement l’un des douze niveaux, ouvrez la [ROM de test](build/test-complet/Yook-test.gbc) dans BGB. Elle charge automatiquement le fichier `Yook-test.sav` placé à côté d’elle. Chaque niveau affiche trois étoiles. Pour recréer cette paire après une compilation, copiez la ROM et la [sauvegarde complète](tests/saves/Yook.sav) dans un même dossier sous les noms `Yook-test.gbc` et `Yook-test.sav`.

Avec Python, Pillow et PyBoy 2.7.0 installés, lancez les parcours à la manette. Le premier vérifie les douze niveaux, les recettes, les étoiles et la sauvegarde. Le second contrôle la cuisine du Phare et rejoue la victoire et l’expiration dans BGB à vitesse normale.

```powershell
python .tools/check_campaign.py build/rom/Yook.gbc
python .tools/check_service.py build/rom/Yook.gbc --bgb
```
