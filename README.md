# Yook

Ouvrez la [ROM Game Boy Color](build/rom/Yook.gbc) dans BGB. Appuyez sur **START**, choisissez **Campaign**, puis un restaurant et un niveau. Utilisez **← / →** pour parcourir les choix, **A** pour valider et **B** pour revenir.

Le Phare et les Halles proposent chacun trois services. Terminez les trois niveaux du Phare pour ouvrir les Halles. Chaque service réussi rapporte une à trois étoiles selon le temps de réalisation. Le jeu sauvegarde automatiquement le meilleur résultat de chaque niveau. Pour remettre la campagne à zéro, ouvrez **Settings**, choisissez **Effacer**, puis confirmez avec **→** et **A**.

## En cuisine

En cuisine, **START** ouvre le menu de pause sur **REPRENDRE**. Utilisez **↑ / ↓** pour choisir **REPRENDRE** ou **RECETTES**, puis validez avec **A**. **START** reprend directement le service, même depuis une fiche.

**SELECT** ouvre aussi les recettes depuis le choix du niveau, la cuisine ou le menu de pause. Feuilletez avec **← / →** et revenez à l’écran précédent avec **B** ou **SELECT**. La cuisson et le chrono attendent pendant la lecture.

| Touche | Action |
|---|---|
| Croix | Se déplacer ou se tourner vers un poste |
| A | Prendre, déposer, servir ou jeter l’objet tenu |
| B maintenu | Couper sur la planche, les mains vides |
| START | Mettre en pause ou reprendre |
| SELECT | Consulter les recettes du niveau |

- **Salade.** Prenez une assiette sur la pile en bas à gauche et posez-la sur le plan de travail juste au-dessus. Ajoutez une tomate et un concombre coupés, dans l’ordre voulu. Appuyez sur **A** les mains vides pour prendre l’assiette garnie.
- **Soupe.** Coupez une tomate et déposez-la dans la marmite. Au tintement après 8 secondes, prenez un bol sur la pile juste au-dessus de la marmite. Revenez face à la marmite et appuyez sur **A** pour le remplir. Le crépitement à 17 secondes vous laisse encore 3 secondes avant que la soupe brûle.

Vous pouvez garder deux plats prêts sur l’îlot central, un par case. Face à une case libre, appuyez sur **A** pour y poser une soupe ou une salade. Revenez les mains vides et appuyez sur **A** pour reprendre le plat. Apportez-le au guichet pour servir un ticket affiché avec **A**.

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
