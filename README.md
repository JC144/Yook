# Yook

Ouvrez la [ROM Game Boy Color](build/rom/Yook.gbc) dans BGB. Appuyez sur **START**, choisissez **Campaign**, puis un restaurant et un niveau. Utilisez **← / →** pour parcourir les choix, **A** pour valider et **B** pour revenir.

Le Phare et les Halles proposent chacun trois services. Terminez les trois niveaux du Phare pour ouvrir les Halles. Chaque service réussi rapporte une à trois étoiles selon le temps de réalisation. Le jeu sauvegarde automatiquement le meilleur résultat de chaque niveau. Pour remettre la campagne à zéro, ouvrez **Settings**, choisissez **Effacer**, puis confirmez avec **→** et **A**.

## En cuisine

| Touche | Action |
|---|---|
| Croix | Se déplacer ou se tourner vers un poste |
| A | Prendre, déposer, servir ou jeter l’objet tenu |
| B maintenu | Couper sur la planche, les mains vides |
| START | Mettre en pause ou reprendre |

Pour la soupe, coupez une tomate et déposez-la dans la marmite. La soupe est prête après 8 secondes. À 17 secondes, le crépitement et la vapeur plus rapide annoncent qu’il reste 3 secondes pour la retirer. Pour la salade, coupez une tomate et un concombre, puis déposez-les dans le saladier. Apportez les plats au guichet selon les tickets affichés.

Au bilan, **A** relance le même service et **B** revient au choix du niveau.

## Modifier et compiler

Ouvrez [Yook.gbsproj](Yook.gbsproj) dans **GB Studio 4.3.2**. Le menu **Jeu → Exporter sous → Export ROM** reconstruit la cartouche dans `build/rom`.

Les durées, les commandes et les seuils d’étoiles sont définis dans [campaign.c](plugins/phare/engine/src/campaign.c). Les déplacements, les recettes et l’horloge de cuisine se trouvent dans [service.c](plugins/phare/engine/src/service.c). La commande `python .tools/draw_art.py` régénère les décors et leurs palettes.

## Essais sur la ROM

Avec Python, Pillow et PyBoy 2.7.0 installés, lancez les parcours à la manette. Le premier vérifie les six niveaux, les étoiles et la sauvegarde. Le second contrôle la cuisine et rejoue la victoire et l’expiration dans BGB à vitesse normale.

```powershell
python .tools/check_campaign.py build/rom/Yook.gbc
python .tools/check_service.py build/rom/Yook.gbc --bgb
```
