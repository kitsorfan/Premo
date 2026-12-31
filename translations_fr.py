"""The app in French: see translations.py.

Each English text maps to its French. Where the English has a singular and a plural (ntr), or a count
(tr with n=), the French can be a pair: (for 0 and 1, for any other number). Fields in braces stay as they are.

Write plain spaces before : ; ? ! » and after «: translations.py makes them spaces that never break
the line. Vidéo and photo are both feminine, so words that agree with a count of them are too.
"""

TRANSLATIONS = {
    # ---- the settings' constants
    "Make videos and photos smaller. Keep them looking the same.": "Réduisez vos vidéos et photos, sans changer leur apparence.",
    "PNGs are always made smaller without changing a pixel.": "Les PNG sont toujours réduits sans changer un seul pixel.",
    "Pick one or more videos or photos to compress.": "Choisissez une ou plusieurs vidéos ou photos à compresser.",
    "Add every video and photo in a folder and its subfolders.": (
        "Ajoutez toutes les vidéos et photos d'un dossier et de ses sous-dossiers."
    ),
    "Look in the folders you added again, as if you cleared the queue and added them anew:\n"
    "new files join it, files no longer there leave it, and the rest wait to be compressed again.\n"
    "Files that replaced their originals stay done.": (
        "Cherche de nouveau dans les dossiers ajoutés, comme si vous vidiez la file et les ajoutiez à nouveau :\n"
        "les nouveaux fichiers la rejoignent, ceux qui n'existent plus la quittent, et les autres attendent d'être compressés de nouveau.\n"
        "Les fichiers qui ont remplacé leur original restent terminés."
    ),
    "Each video and photo is swapped for its compressed version, which keeps its name and dates.\n"
    "The compressed version is checked first, and must be at least "
    "{saving} smaller ({lossless} when lossless), or the original stays.": (
        "Chaque vidéo et photo est remplacée par sa version compressée, qui garde son nom et ses dates.\n"
        "La version compressée est d'abord vérifiée, et doit être au moins {saving} plus petite "
        "({lossless} sans perte), sinon l'original reste."
    ),
    "On: you can get an original back from the {trash}. The space is freed when you empty it.\n"
    "Off: originals are deleted for good, which frees the space right away.": (
        "Activé : vous pouvez récupérer un original dans la {trash}. L'espace est libéré quand vous la videz.\n"
        "Désactivé : les originaux sont supprimés définitivement, ce qui libère l'espace tout de suite."
    ),
    "Videos in H.265 or AV1 are compressed well already: compressing them again saves little\n"
    "and costs some quality. This also means you can run the same folder again later,\n"
    "and only the new videos get compressed.": (
        "Les vidéos en H.265 ou AV1 sont déjà bien compressées : les compresser de nouveau fait gagner peu\n"
        "et coûte un peu de qualité. Vous pouvez ainsi repasser le même dossier plus tard,\n"
        "et seules les nouvelles vidéos seront compressées."
    ),
    "Premo remembers the files it has compressed, and the ones it couldn't make much smaller.\n"
    "So you can run the same folder again later, and only the new and changed files get compressed.\n"
    "Originals are compressed again if you change the settings they were compressed with.": (
        "Premo se souvient des fichiers qu'il a compressés, et de ceux qu'il n'a pas pu réduire assez.\n"
        "Vous pouvez ainsi repasser le même dossier plus tard : seuls les fichiers nouveaux ou modifiés seront compressés.\n"
        "Les originaux sont compressés de nouveau si vous changez les réglages avec lesquels ils l'ont été."
    ),
    "Stops the computer from going to sleep until the queue is finished,\n"
    "so a big batch can run overnight, or for days. The screen can still turn off.": (
        "Empêche l'ordinateur de se mettre en veille jusqu'à la fin de la file,\n"
        "pour qu'un gros lot tourne toute la nuit, voire plusieurs jours. L'écran peut quand même s'éteindre."
    ),
    "Once a day, ask GitHub which version is the newest, and show a button\n"
    "at the bottom of the window when there's a newer one. Nothing else is sent.": (
        "Une fois par jour, demande à GitHub quelle est la dernière version, et affiche un bouton\n"
        "en bas de la fenêtre s'il y en a une plus récente. Rien d'autre n'est envoyé."
    ),
    "The download is only installed if it's signed by Premo's own releases.": (
        "Le téléchargement n'est installé que s'il est signé par les versions officielles de Premo."
    ),
    "lossless JPEG": "JPEG sans perte",
    "lossless PNG": "PNG sans perte",
    "NVIDIA GPU · H.265": "GPU NVIDIA · H.265",
    "NVIDIA GPU · AV1": "GPU NVIDIA · AV1",
    "Intel GPU · H.265": "GPU Intel · H.265",
    "AMD GPU · H.265": "GPU AMD · H.265",
    "GPU (VA-API) · H.265": "GPU (VA-API) · H.265",
    "CPU · H.265": "Processeur · H.265",
    "H.265 plays on almost any recent phone, TV or PC.": (
        "Le H.265 se lit sur presque tous les téléphones, téléviseurs et PC récents."
    ),
    "AV1 is 15–20% smaller than H.265, but older phones and TVs can't play it.": (
        "L'AV1 est 15–20\u202f% plus petit que le H.265, mais les anciens téléphones et téléviseurs ne le lisent pas."
    ),
    "MP4 is best for phones and sharing.": "Le MP4 est idéal pour les téléphones et le partage.",
    "MKV keeps every audio and subtitle track.": "Le MKV garde toutes les pistes audio et de sous-titres.",
    "Only matters when turning AVI, MKV and similar files into MP4.\n"
    "Off: surround audio is mixed down to stereo, which plays everywhere.": (
        "Ne compte que pour convertir des AVI, MKV et fichiers similaires en MP4.\n"
        "Désactivé : le son surround est mixé en stéréo, qui se lit partout."
    ),
    "MKV always keeps the original audio, surround included.": "Le MKV garde toujours le son d'origine, surround compris.",
    "Each file gets a smaller copy; your originals are never changed.": (
        "Chaque fichier reçoit une copie plus petite ; vos originaux ne sont jamais modifiés."
    ),
    "Each file is replaced by a smaller version of itself.": "Chaque fichier est remplacé par une version plus petite de lui-même.",
    "Drop videos, photos or folders here": "Choisissez des vidéos, des photos ou des dossiers",
    "Drop videos or folders here": "Choisissez des vidéos ou des dossiers",
    "Drop photos or folders here": "Choisissez des photos ou des dossiers",
    "MP4, MOV, MKV, AVI, MTS, WebM and more; JPEG and PNG photos. Folders include their subfolders.": (
        "MP4, MOV, MKV, AVI, MTS, WebM et plus ; photos JPEG et PNG. Les dossiers incluent leurs sous-dossiers."
    ),
    "MP4, MOV, MKV, AVI, MTS, WebM and more. Folders include their subfolders.": (
        "MP4, MOV, MKV, AVI, MTS, WebM et plus. Les dossiers incluent leurs sous-dossiers."
    ),
    "JPEG and PNG photos. Folders include their subfolders.": "Photos JPEG et PNG. Les dossiers incluent leurs sous-dossiers.",
    "No new videos or photos.": "Aucune nouvelle vidéo ni photo.",
    "No new videos.": "Aucune nouvelle vidéo.",
    "No new photos.": "Aucune nouvelle photo.",
    "No videos or photos found in what you added.": "Aucune vidéo ni photo trouvée dans ce que vous avez ajouté.",
    "No videos found in what you added.": "Aucune vidéo trouvée dans ce que vous avez ajouté.",
    "No photos found in what you added.": "Aucune photo trouvée dans ce que vous avez ajouté.",
    "Add videos or photos to the queue first.": "Ajoutez d'abord des vidéos ou des photos à la file.",
    "Add videos to the queue first.": "Ajoutez d'abord des vidéos à la file.",
    "Add photos to the queue first.": "Ajoutez d'abord des photos à la file.",
    "Add some videos or photos to get started.": "Ajoutez des vidéos ou des photos pour commencer.",
    "Add some videos to get started.": "Ajoutez des vidéos pour commencer.",
    "Add some photos to get started.": "Ajoutez des photos pour commencer.",
    "Add more videos or photos, or right-click a file to open or show it.": (
        "Ajoutez d'autres vidéos ou photos, ou faites un clic droit sur un fichier pour l'ouvrir ou l'afficher."
    ),
    "Add more videos, or right-click a file to open or show it.": (
        "Ajoutez d'autres vidéos, ou faites un clic droit sur un fichier pour l'ouvrir ou l'afficher."
    ),
    "Add more photos, or right-click a file to open or show it.": (
        "Ajoutez d'autres photos, ou faites un clic droit sur un fichier pour l'ouvrir ou l'afficher."
    ),
    "Looking for videos and photos in {folder}…": "Recherche de vidéos et de photos dans {folder}…",
    "Looking for videos in {folder}…": "Recherche de vidéos dans {folder}…",
    "Looking for photos in {folder}…": "Recherche de photos dans {folder}…",
    "Add videos and photos": "Ajouter des vidéos et des photos",
    "Add videos": "Ajouter des vidéos",
    "Add photos": "Ajouter des photos",
    "Add every one of the videos and photos in a folder": "Ajouter toutes les vidéos et photos d'un dossier",
    "Add every one of the videos in a folder": "Ajouter toutes les vidéos d'un dossier",
    "Add every one of the photos in a folder": "Ajouter toutes les photos d'un dossier",
    "Only videos are compressed now, and the queue has none.": (
        "Seules les vidéos sont compressées pour l'instant, et la file n'en contient aucune."
    ),
    "Only photos are compressed now, and the queue has none.": (
        "Seules les photos sont compressées pour l'instant, et la file n'en contient aucune."
    ),
    "Found {files}, but only videos are compressed now.": (
        "{files} trouvée, mais seules les vidéos sont compressées pour l'instant.",
        "{files} trouvées, mais seules les vidéos sont compressées pour l'instant.",
    ),
    "Found {files}, but only photos are compressed now.": (
        "{files} trouvée, mais seules les photos sont compressées pour l'instant.",
        "{files} trouvées, mais seules les photos sont compressées pour l'instant.",
    ),
    # ---- the queue
    "Waiting": "En attente",
    "Encoding": "Encodage",
    "✓ Done": "✓ Terminé",
    "Original kept": "Original conservé",
    "Skipped": "Ignoré",
    "✕ Failed": "✕ Échec",
    "Stopped": "Arrêté",
    "{size} bytes": "{size} octets",
    "{size} KB": "{size} Ko",
    "{size} MB": "{size} Mo",
    "{size} GB": "{size} Go",
    "{size} TB": "{size} To",
    "{seconds} s": "{seconds} s",
    "{minutes} min": "{minutes} min",
    "{hours} h {minutes} min": "{hours} h {minutes} min",
    "{days} d {hours} h": "{days} j {hours} h",
    "less than a minute left": "il reste moins d'une minute",
    "about {time} left": "il reste environ {time}",
    "Encoding…": "Encodage…",
    "{n} video": ("{n} vidéo", "{n} vidéos"),
    "{n} new video": ("{n} nouvelle vidéo", "{n} nouvelles vidéos"),
    # Only in "{files} to compress again", which says what "finished" says in English.
    "{n} finished video": ("{n} vidéo", "{n} vidéos"),
    "{n} original video": ("{n} vidéo originale", "{n} vidéos originales"),
    "{n} photo": ("{n} photo", "{n} photos"),
    "{n} new photo": ("{n} nouvelle photo", "{n} nouvelles photos"),
    "{n} finished photo": ("{n} photo", "{n} photos"),
    "{n} original photo": ("{n} photo originale", "{n} photos originales"),
    "{videos} and {photos}": "{videos} et {photos}",
    "ffmpeg failed": "échec de ffmpeg",
    "File": "Fichier",
    "Details": "Détails",
    "Size": "Taille",
    "Status": "État",
    "Result": "Résultat",
    "The original file, in its subfolder of the folder you added. Hover over a name to see where it is.": (
        "Le fichier d'origine, dans son sous-dossier du dossier ajouté. Survolez un nom pour voir où il se trouve."
    ),
    "Length and resolution of a video; width and height of a photo.": (
        "Durée et résolution d'une vidéo ; largeur et hauteur d'une photo."
    ),
    "Size of the original.": "Taille de l'original.",
    "Hover over a file that failed or was skipped to see why.": "Survolez un fichier en échec ou ignoré pour voir pourquoi.",
    "Size of the compressed file, and how it compares with the original.": (
        "Taille du fichier compressé, comparée à celle de l'original."
    ),
    "Replaced by {path}": "Remplacé par {path}",
    "This copy is bigger than the original. Try a lower quality, or keep the original.": (
        "Cette copie est plus grande que l'original. Essayez une qualité plus basse, ou gardez l'original."
    ),
    "Already {codec}": "Déjà en {codec}",
    "This video is already compressed with {codec}. Untick “Skip videos already in H.265 or AV1” to compress it anyway.": (
        "Cette vidéo est déjà compressée en {codec}. Décochez « Ignorer les vidéos déjà en H.265 ou AV1 » "
        "pour la compresser quand même."
    ),
    "Done before": "Déjà traité",
    "Saved too little before": "Gain trop faible la dernière fois",
    "Premo made this file on {date}. Compressing it again would save little, and could cost quality.": (
        "Premo a créé ce fichier le {date}. Le compresser de nouveau ferait gagner peu, et pourrait coûter en qualité."
    ),
    "Premo compressed this file with these settings on {date}, and saved the copy as {path}.": (
        "Premo a compressé ce fichier avec ces réglages le {date}, et a enregistré la copie sous {path}."
    ),
    "Premo compressed this file with these settings on {date}, but it saved too little, so the original was kept.": (
        "Premo a compressé ce fichier avec ces réglages le {date}, mais le gain était trop faible, et l'original a été conservé."
    ),
    "To compress it anyway, right-click it and choose “Try again”, or untick “Skip files done before”.": (
        "Pour le compresser quand même, faites un clic droit dessus et choisissez « Réessayer », "
        "ou décochez « Ignorer les fichiers déjà traités »."
    ),
    "Compressing videos and photos": "Compression de vidéos et de photos",
    # ---- the About window
    "{app} is under the [MIT License]({url}).": "{app} est distribué sous [licence MIT]({url}).",
    "It uses FFmpeg, Qt, PySide6, Pillow and libjpeg-turbo, each under its own license: see [{file}]({url}).": (
        "Il utilise FFmpeg, Qt, PySide6, Pillow et libjpeg-turbo, chacun sous sa propre licence : voir [{file}]({url})."
    ),
    "About {app}": "À propos de {app}",
    "Version {version}": "Version {version}",
    "Report a bug": "Signaler un bug",
    "Tell us what went wrong, on GitHub. The version and system are filled in for you.": (
        "Dites-nous ce qui n'a pas marché, sur GitHub. La version et le système sont remplis pour vous."
    ),
    "Source code": "Code source",
    "See the code, ask for a feature, or contribute, on GitHub.": (
        "Consultez le code, demandez une fonctionnalité ou contribuez, sur GitHub."
    ),
    "Check for updates": "Rechercher des mises à jour",
    "Ask GitHub now whether there's a newer version.": "Demander maintenant à GitHub s'il existe une version plus récente.",
    "Check for updates automatically": "Rechercher les mises à jour automatiquement",
    "License": "Licence",
    "{app} is free and open source under the MIT License. It includes FFmpeg (GPL v3), "
    "Qt (LGPL v3), Pillow and libjpeg-turbo, each under its own license.": (
        "{app} est un logiciel libre et gratuit sous licence MIT. Il inclut FFmpeg (GPL v3), "
        "Qt (LGPL v3), Pillow et libjpeg-turbo, chacun sous sa propre licence."
    ),
    "Open licenses folder": "Ouvrir le dossier des licences",
    "The full license texts of everything included:\n{folder}": "Les textes complets des licences de tout ce qui est inclus :\n{folder}",
    "Close": "Fermer",
    "Made by {author}": "Par {author}",
    "Checking for updates…": "Recherche de mises à jour…",
    "Version {version} is available": "La version {version} est disponible",
    "See what's new, and install it.": "Découvrez les nouveautés, et installez-la.",
    "Open its page on GitHub, with what's new and the downloads.": (
        "Ouvrir sa page sur GitHub, avec les nouveautés et les téléchargements."
    ),
    "Couldn't check for updates": "Impossible de rechercher des mises à jour",
    "Up to date": "À jour",
    # ---- updating
    "Premo closes, installs version {version}, and opens again.": (
        "Premo se ferme, installe la version {version}, puis se rouvre."
    ),
    "Your AppImage is replaced with version {version}, and the app opens again.": (
        "Votre AppImage est remplacée par la version {version}, puis l'application se rouvre."
    ),
    "Premo closes and asks for your password to install version {version}, then opens again.": (
        "Premo se ferme et demande votre mot de passe pour installer la version {version}, puis se rouvre."
    ),
    "This copy of Premo doesn't update itself: download version {version} from its page on GitHub.": (
        "Cette copie de Premo ne se met pas à jour toute seule : téléchargez la version {version} depuis sa page sur GitHub."
    ),
    "Update {app}": "Mettre à jour {app}",
    "You have version {version}.": "Vous avez la version {version}.",
    "What's new": "Nouveautés",
    "See it on GitHub": "Voir sur GitHub",
    "Open this version's page on GitHub, with what's new and the downloads.": (
        "Ouvrir la page de cette version sur GitHub, avec les nouveautés et les téléchargements."
    ),
    "Later": "Plus tard",
    "Update and restart": "Mettre à jour et redémarrer",
    "You have the newest version": "Vous avez la dernière version",
    "Getting the list of changes…": "Récupération de la liste des changements…",
    "See [what's new in version {version}]({url}) on GitHub.": "Voir [les nouveautés de la version {version}]({url}) sur GitHub.",
    "Downloading…": "Téléchargement…",
    "Cancel": "Annuler",
    "Downloading version {version}…": "Téléchargement de la version {version}…",
    "Downloading version {version}…  {received} of {total}": "Téléchargement de la version {version}…  {received} sur {total}",
    "Downloaded and checked.": "Téléchargée et vérifiée.",
    "The update wasn't installed. {reason}": "La mise à jour n'a pas été installée. {reason}",
    "Try again": "Réessayer",
    "Restart to update to version {version}": "Redémarrer pour passer à la version {version}",
    "Version {version} is downloaded and checked. Restart to install it.": (
        "La version {version} est téléchargée et vérifiée. Redémarrez pour l'installer."
    ),
    "Update available: version {version}": "Mise à jour disponible : version {version}",
    "You have version {current}. See what's new in version {version}, and install it.": (
        "Vous avez la version {current}. Découvrez les nouveautés de la version {version}, et installez-la."
    ),
    "You have version {current}. Open version {version}'s page on GitHub,\nwith what's new and the downloads.": (
        "Vous avez la version {current}. Ouvrir la page de la version {version} sur GitHub,\n"
        "avec les nouveautés et les téléchargements."
    ),
    "The download isn't there anymore: {path}": "Le téléchargement n'est plus là : {path}",
    "Version {version} couldn't be installed:\n\n{error}\n\nClick the update button to try again, or download it from GitHub.": (
        "La version {version} n'a pas pu être installée :\n\n{error}\n\n"
        "Cliquez sur le bouton de mise à jour pour réessayer, ou téléchargez-la depuis GitHub."
    ),
    "The update couldn't be started:\n\n{error}": "La mise à jour n'a pas pu démarrer :\n\n{error}",
    # ---- the main window
    "Queue": "File d'attente",
    "Add files…": "Ajouter des fichiers…",
    "Add folder…": "Ajouter un dossier…",
    "Rescan": "Réanalyser",
    "Remove": "Retirer",
    "Clear completed": "Retirer les terminés",
    "Take the selected files out of the queue (Delete key). The files stay on disk.": (
        "Retire les fichiers sélectionnés de la file (touche Suppr). Les fichiers restent sur le disque."
    ),
    "Take compressed and skipped files out of the list. The files stay on disk.": (
        "Retire de la liste les fichiers compressés et ignorés. Les fichiers restent sur le disque."
    ),
    "Double-click a file to open it, or to find its compressed copy once it's done. Right-click for more.": (
        "Double-cliquez sur un fichier pour l'ouvrir, ou pour trouver sa copie compressée une fois prête. "
        "Clic droit pour plus d'options."
    ),
    "Settings": "Réglages",
    "Smaller": "Plus petit",
    "Better": "Meilleur",
    "Compress": "Compresser",
    "Videos and photos": "Vidéos et photos",
    "Compress every video and photo you add.": "Compresse chaque vidéo et photo ajoutée.",
    "Only videos": "Vidéos seules",
    "Leave photos out of the queue, and alone.": "Laisse les photos hors de la file, sans y toucher.",
    "Only photos": "Photos seules",
    "Leave videos out of the queue, and alone.": "Laisse les vidéos hors de la file, sans y toucher.",
    "Skip files done before": "Ignorer les fichiers déjà traités",
    "Which files in what you add get compressed: videos, photos, or both.": (
        "Quels fichiers ajoutés sont compressés : les vidéos, les photos, ou les deux."
    ),
    "Videos": "Vidéos",
    "Encoder": "Encodeur",
    "Automatic: GPU when available": "Automatique : GPU si disponible",
    "Uses the graphics card when there is one that can encode, NVIDIA's first, and the CPU otherwise.": (
        "Utilise la carte graphique s'il y en a une qui sait encoder, NVIDIA en premier, sinon le processeur."
    ),
    "NVIDIA GPU (NVENC)": "GPU NVIDIA (NVENC)",
    "Always the NVIDIA graphics card: by far the fastest.": "Toujours la carte graphique NVIDIA : de loin la plus rapide.",
    "Intel GPU (Quick Sync)": "GPU Intel (Quick Sync)",
    "Always the Intel graphics: fast, but files come out bigger than with an NVIDIA card or the CPU.": (
        "Toujours la puce graphique Intel : rapide, mais les fichiers sont plus gros qu'avec une carte NVIDIA ou le processeur."
    ),
    "AMD GPU (AMF)": "GPU AMD (AMF)",
    "Always the AMD graphics card: fast, but files come out bigger than with an NVIDIA card or the CPU.": (
        "Toujours la carte graphique AMD : rapide, mais les fichiers sont plus gros qu'avec une carte NVIDIA ou le processeur."
    ),
    "Intel or AMD GPU (VA-API)": "GPU Intel ou AMD (VA-API)",
    "Always the Intel or AMD graphics card: fast, but files come out bigger than with an NVIDIA card or the CPU.": (
        "Toujours la carte graphique Intel ou AMD : rapide, mais les fichiers sont plus gros qu'avec une carte NVIDIA "
        "ou le processeur."
    ),
    "CPU (x265)": "Processeur (x265)",
    "Works on any PC, but is many times slower than the graphics card.": (
        "Fonctionne sur tout PC, mais bien plus lentement que la carte graphique."
    ),
    "Quality": "Qualité",
    # The quality slider's levels: shown after "Quality".
    "Smallest file": "Fichier minimal",
    "Visibly softer. Fine for sending in a chat or by email.": (
        "Visiblement plus flou. Suffisant pour un envoi par messagerie ou par e-mail."
    ),
    "Small": "Petit fichier",
    "Much smaller, with slight softening of fine detail.": "Bien plus petit, avec un léger adoucissement des détails fins.",
    # For both the quality and the speed.
    "Balanced": "Équilibrée",
    "Hard to tell from the original in normal viewing.": "Difficile à distinguer de l'original en visionnage normal.",
    "High": "Élevée",
    "For footage you want to edit or archive.": "Pour des vidéos à monter ou à archiver.",
    "Near lossless": "Quasi sans perte",
    "Largest files. Hard to tell apart even up close.": "Les plus gros fichiers. Difficiles à distinguer, même de près.",
    "Visibly softer. Fine for sharing in a chat.": "Visiblement plus flou. Suffisant pour un partage par messagerie.",
    "For photos you want to print or edit.": "Pour des photos à imprimer ou à retoucher.",
    "Speed": "Vitesse",
    "Fast": "Rapide",
    "Quickest, but files come out 20–30% bigger.": "La plus rapide, mais les fichiers sont 20–30\u202f% plus gros.",
    "Much smaller files; takes 2–3 times as long as Fast.": (
        "Fichiers bien plus petits ; prend 2 à 3 fois plus de temps que Rapide."
    ),
    "Thorough": "Approfondie",
    "A few percent smaller than Balanced with H.265, and slower.": (
        "Quelques pour cent plus petit qu'Équilibrée en H.265, et plus lent."
    ),
    "Codec": "Codec",
    "Format": "Format",
    "Skip videos already in H.265 or AV1": "Ignorer les vidéos déjà en H.265 ou AV1",
    "Keep 5.1 surround sound": "Garder le son surround 5.1",
    "Photos": "Photos",
    "JPEG opens everywhere.": "Le JPEG s'ouvre partout.",
    "AVIF is about a third smaller than JPEG, but needs Windows 11, Android 12, iOS 16 or newer.": (
        "L'AVIF est environ un tiers plus petit que le JPEG, mais demande Windows 11, Android 12, iOS 16 ou plus récent."
    ),
    "JPEG, lossless": "JPEG, sans perte",
    "Every pixel stays the same, so JPEGs only get 5–10% smaller. The quality doesn't apply.": (
        "Chaque pixel reste identique, donc les JPEG ne gagnent que 5–10\u202f%. La qualité ne s'applique pas."
    ),
    "Save to": "Enregistrer",
    "Next to each original": "À côté de chaque original",
    "Each compressed copy goes in the same folder as its original.": (
        "Chaque copie compressée va dans le même dossier que son original."
    ),
    "This folder:": "Dans ce dossier :",
    "All compressed copies go in one folder of your choice.": "Toutes les copies compressées vont dans un dossier de votre choix.",
    "Choose a folder…": "Choisissez un dossier…",
    "Browse…": "Parcourir…",
    "Choose the folder to save the compressed files in.": "Choisissez le dossier où enregistrer les fichiers compressés.",
    "Replace the originals": "Remplacer les originaux",
    "Move the originals to the {trash}": "Mettre les originaux à la {trash}",
    "Replace outputs that already exist": "Remplacer les copies existantes",
    "Off: a file whose compressed copy already exists is skipped.\nOn: that copy is made again and replaced.": (
        "Désactivé : un fichier dont la copie compressée existe déjà est ignoré.\n"
        "Activé : cette copie est refaite et remplacée."
    ),
    "Keep the computer awake": "Gardez l'ordinateur allumé",
    "Needs systemd-inhibit, which this computer doesn't have.": "Nécessite systemd-inhibit, absent de cet ordinateur.",
    "Let other programs go first": "Priorité aux autres programmes",
    "Compress at low priority: the programs you use get the processor first, so the computer\n"
    "stays quick to respond. When nothing else needs it, compressing still goes at full speed.": (
        "Compresse en priorité basse : les programmes que vous utilisez passent d'abord sur le processeur,\n"
        "et l'ordinateur reste réactif. Quand rien d'autre n'en a besoin, la compression va toujours à pleine vitesse."
    ),
    # What the computer does once the queue is finished: shown after "When finished:".
    "Do nothing": "Ne rien faire",
    "Leave the computer as it is.": "Laisser l'ordinateur tel quel.",
    "Sleep": "Mettre en veille",
    "Put the computer to sleep, after a minute in which you can cancel.": (
        "Mettre l'ordinateur en veille, après une minute pendant laquelle vous pouvez annuler."
    ),
    "Shut down": "Éteindre",
    "Shut the computer down, after a minute in which you can cancel.": (
        "Éteindre l'ordinateur, après une minute pendant laquelle vous pouvez annuler."
    ),
    "What the computer does once the queue is finished, unless you stop it first.\n"
    "For this time only: afterwards, and each time the app opens, it's back to Do nothing.": (
        "Ce que fait l'ordinateur une fois la file terminée, sauf si vous l'arrêtez avant.\n"
        "Pour cette fois seulement : ensuite, et à chaque ouverture de l'application, c'est de nouveau Ne rien faire."
    ),
    "When finished: {action}": "À la fin : {action}",
    "Needs systemctl, which this computer doesn't have.": "Nécessite systemctl, absent de cet ordinateur.",
    "Estimate": "Estimer",
    "Compress a few seconds of some of the videos, and some of the photos, to see how much space\n"
    "Start would save, and how long it would take. Nothing is saved, and the queue stays as it is.": (
        "Compresse quelques secondes de certaines vidéos, et certaines photos, pour savoir combien de place\n"
        "Démarrer ferait gagner, et en combien de temps. Rien n'est enregistré, et la file reste telle quelle."
    ),
    "Stop estimating.": "Arrêter l'estimation.",
    "Pause": "Pause",
    "Hold the compressing where it is, to have the computer to yourself for a while.\n"
    "Nothing is lost: Resume goes on from there.": (
        "Met la compression en attente là où elle en est, pour avoir l'ordinateur à vous un moment.\n"
        "Rien n'est perdu : Reprendre continue à partir de là."
    ),
    "Resume": "Reprendre",
    "Go on compressing from where it was paused.": "Reprendre la compression là où elle a été mise en pause.",
    "Open output folder": "Ouvrir le dossier de sortie",
    "Start": "Démarrer",
    "Stop": "Arrêter",
    "Stopping…": "Arrêt…",
    "Light or dark. System follows your computer's setting.": (
        "Clair ou sombre. Système suit le réglage de votre ordinateur."
    ),
    "System": "Système",
    "Light or dark, as your system is set, and switches when it does.": (
        "Clair ou sombre, comme votre système, et change en même temps que lui."
    ),
    "Light": "Clair",
    "Always light, whatever the system's setting.": "Toujours clair, quel que soit le réglage du système.",
    "Dark": "Sombre",
    "Always dark, whatever the system's setting.": "Toujours sombre, quel que soit le réglage du système.",
    "Theme: {theme}": "Thème : {theme}",
    "Version, license, updates, and how to report a bug (F1).": "Version, licence, mises à jour, et comment signaler un bug (F1).",
    "Language: {language}": "Langue : {language}",
    "The language of this window. System uses your computer's language.": (
        "La langue de cette fenêtre. Système utilise la langue de votre ordinateur."
    ),
    "System ({language})": "Système ({language})",
    # Names the language it's written in.
    "Premo will be in English the next time you open it.": (
        "Premo sera en français la prochaine fois que vous l'ouvrirez."
    ),
    # ---- settings hints
    "AV1 needs the NVIDIA GPU: set the encoder to Automatic or NVIDIA GPU.": (
        "L'AV1 nécessite le GPU NVIDIA : réglez l'encodeur sur Automatique ou GPU NVIDIA."
    ),
    "JPEG quality {jpeg} (adjusted to each photo's own)  ·  AVIF quality {avif}": (
        "Qualité JPEG {jpeg} (adaptée à chaque photo)  ·  qualité AVIF {avif}"
    ),
    "This copy of the app has no jpegtran, which lossless JPEGs need.": (
        "Cette copie de l'application n'a pas jpegtran, nécessaire au JPEG sans perte."
    ),
    "MP4, MOV and M4V videos keep their names; other videos become name.mp4.": (
        "Les vidéos MP4, MOV et M4V gardent leur nom ; les autres deviennent nom.mp4."
    ),
    "MKV videos keep their names; other videos become name.mkv.": (
        "Les vidéos MKV gardent leur nom ; les autres deviennent nom.mkv."
    ),
    "JPEGs become name.avif, and PNGs keep their names.": "Les JPEG deviennent nom.avif, et les PNG gardent leur nom.",
    "Photos keep their names.": "Les photos gardent leur nom.",
    "Each original is only replaced once its compressed version is checked.": (
        "Chaque original n'est remplacé qu'une fois sa version compressée vérifiée."
    ),
    "Files from an added folder keep their subfolders in here.": "Les fichiers d'un dossier ajouté y gardent leurs sous-dossiers.",
    "{list} or {last}": "{list} ou {last}",
    "Copies are named name_smaller{endings}. Your originals are kept as they are.": (
        "Les copies sont nommées nom_smaller{endings}. Vos originaux restent tels quels."
    ),
    "Many times slower than the GPU, for files that are barely smaller.": (
        "Bien plus lent que le GPU, pour des fichiers à peine plus petits."
    ),
    "Looking for a graphics card…": "Recherche d'une carte graphique…",
    "No graphics card that can encode was found, so the CPU will encode. This is much slower.": (
        "Aucune carte graphique capable d'encoder n'a été trouvée : le processeur encodera, ce qui est bien plus lent."
    ),
    "NVIDIA GPU found, so encoding will be fast.": "GPU NVIDIA trouvé : l'encodage sera rapide.",
    "NVIDIA GPU (not available here)": "GPU NVIDIA (non disponible ici)",
    "No NVIDIA graphics card that can encode H.265 was found on this PC.": (
        "Aucune carte graphique NVIDIA capable d'encoder en H.265 n'a été trouvée sur ce PC."
    ),
    "Intel GPU found, so encoding will be fast.": "GPU Intel trouvé : l'encodage sera rapide.",
    "Intel GPU (not available here)": "GPU Intel (non disponible ici)",
    "No Intel graphics that can encode H.265 were found on this PC.": (
        "Aucune puce graphique Intel capable d'encoder en H.265 n'a été trouvée sur ce PC."
    ),
    "AMD GPU found, so encoding will be fast.": "GPU AMD trouvé : l'encodage sera rapide.",
    "AMD GPU (not available here)": "GPU AMD (non disponible ici)",
    "No AMD graphics card that can encode H.265 was found on this PC.": (
        "Aucune carte graphique AMD capable d'encoder en H.265 n'a été trouvée sur ce PC."
    ),
    "Graphics card found (VA-API), so encoding will be fast.": "Carte graphique trouvée (VA-API) : l'encodage sera rapide.",
    "Intel or AMD GPU (not available here)": "GPU Intel ou AMD (non disponible ici)",
    "No graphics card that encodes H.265 through VA-API was found on this PC.": (
        "Aucune carte graphique capable d'encoder en H.265 via VA-API n'a été trouvée sur ce PC."
    ),
    "AV1 (needs an RTX 40 GPU)": "AV1 (GPU RTX 40 requis)",
    "Encoding AV1 needs an NVIDIA RTX 40-series graphics card or newer.": (
        "L'encodage AV1 nécessite une carte graphique NVIDIA RTX série 40 ou plus récente."
    ),
    "JPEG, lossless (not available here)": "JPEG, sans perte (non disponible ici)",
    "Lossless JPEGs need jpegtran, from libjpeg-turbo, which wasn't found.": (
        "Le JPEG sans perte nécessite jpegtran, de libjpeg-turbo, qui est introuvable."
    ),
    "No usable graphics card of that kind was found. Choose Automatic or CPU.": (
        "Aucune carte graphique utilisable de ce type n'a été trouvée. Choisissez Automatique ou Processeur."
    ),
    "AV1 needs an NVIDIA RTX 40 GPU. Set the encoder to Automatic, or choose H.265.": (
        "L'AV1 nécessite un GPU NVIDIA RTX 40. Réglez l'encodeur sur Automatique, ou choisissez H.265."
    ),
    "Lossless JPEGs need jpegtran, which this copy of the app doesn't have. Choose JPEG or AVIF.": (
        "Le JPEG sans perte nécessite jpegtran, absent de cette copie de l'application. Choisissez JPEG ou AVIF."
    ),
    # ---- adding files
    "Found {files}.": ("{files} trouvée.", "{files} trouvées."),
    "{files} is no longer there, so it left the queue.": (
        "{files} n'existe plus, elle a donc quitté la file.",
        "{files} n'existent plus, elles ont donc quitté la file.",
    ),
    "Choose “Videos and photos” under Compress, in the settings, to add them to the queue.": (
        "Choisissez « Vidéos et photos » sous Compresser, dans les réglages, pour les ajouter à la file."
    ),
    "Those files are already in the queue.": "Ces fichiers sont déjà dans la file.",
    "Supported: {formats}": "Formats pris en charge : {formats}",
    "Videos ({patterns})": "Vidéos ({patterns})",
    "Photos ({patterns})": "Photos ({patterns})",
    "Videos and photos ({patterns})": "Vidéos et photos ({patterns})",
    "All files (*)": "Tous les fichiers (*)",
    "Save compressed files in": "Enregistrer les fichiers compressés dans",
    "Play compressed video": "Lire la vidéo compressée",
    "Open compressed photo": "Ouvrir la photo compressée",
    "Show compressed video in folder": "Afficher la vidéo compressée dans le dossier",
    "Show compressed photo in folder": "Afficher la photo compressée dans le dossier",
    "Play original": "Lire l'original",
    "Open original": "Ouvrir l'original",
    "Show original in folder": "Afficher l'original dans le dossier",
    "Copy error details": "Copier les détails de l'erreur",
    "Remove from queue": "Retirer de la file",
    # ---- replacing originals
    "Replace {files} with compressed versions?": (
        "Remplacer {files} par une version compressée ?",
        "Remplacer {files} par des versions compressées ?",
    ),
    "The originals go to the {trash}, so you can get them back until you empty it.": (
        "Les originaux vont dans la {trash} : vous pouvez les récupérer tant que vous ne la videz pas."
    ),
    "The originals are deleted for good: you can't get them back. To keep them in the "
    "{trash} instead, tick “{setting}”.": (
        "Les originaux sont supprimés définitivement : impossible de les récupérer. Pour les garder plutôt dans la "
        "{trash}, cochez « {setting} »."
    ),
    "Videos are compressed at “{quality}” quality, as {codec} {format}.": (
        "Les vidéos sont compressées en qualité « {quality} », en {codec} {format}."
    ),
    "Photos are made smaller without changing a pixel.": "Les photos sont réduites sans changer un seul pixel.",
    "JPEG photos become AVIF at “{quality}” quality, so photo.jpg becomes photo.avif.": (
        "Les photos JPEG deviennent AVIF en qualité « {quality} » : photo.jpg devient photo.avif."
    ),
    "JPEG photos are compressed at “{quality}” quality.": "Les photos JPEG sont compressées en qualité « {quality} ».",
    "Each compressed version is checked before it takes its original's place, and keeps its name and dates. "
    "Originals that wouldn't get at least {saving} smaller ({lossless} when nothing is lost) stay as they are.": (
        "Chaque version compressée est vérifiée avant de prendre la place de son original, dont elle garde le nom et les dates. "
        "Les originaux qui ne gagneraient pas au moins {saving} ({lossless} sans aucune perte) restent tels quels."
    ),
    "Replace originals": "Remplacer les originaux",
    # ---- compressing
    "The original isn't there anymore": "L'original n'est plus là",
    "{path} was moved, renamed or deleted after it was added.": "{path} a été déplacé, renommé ou supprimé après son ajout.",
    "{name} already exists": "{name} existe déjà",
    "There's already a different file named {name} here, so this video was left alone.": (
        "Un autre fichier nommé {name} existe déjà ici : cette vidéo n'a donc pas été touchée."
    ),
    "There's already a different file named {name} here, so this photo was left alone.": (
        "Un autre fichier nommé {name} existe déjà ici : cette photo n'a donc pas été touchée."
    ),
    "Output already exists": "La copie existe déjà",
    "Can't create the output folder": "Impossible de créer le dossier de sortie",
    "On {encoder}: the GPU couldn't encode this video": "Avec {encoder} : le GPU n'a pas pu encoder cette vidéo",
    "GPU couldn't encode this video; CPU is next": "Échec du GPU sur cette vidéo ; le processeur prend le relais",
    "ffmpeg stopped with exit code {code}": "ffmpeg s'est arrêté avec le code de sortie {code}",
    "Compressing {position} of {total}:  {name}": "Compression {position} sur {total} :  {name}",
    "Photo · {format}": "Photo · {format}",
    "{speed}× real time": "{speed}× le temps réel",
    "Paused at {position} of {total}:  {name}": "En pause à {position} sur {total} :  {name}",
    "Press Resume to go on from where it is.": "Cliquez sur Reprendre pour continuer à partir de là.",
    "The photo is being finished first.": "La photo en cours est d'abord terminée.",
    "Paused, with {done} of {total} done.": "En pause après {done} sur {total}.",
    "Press Resume to go on with the next file.": "Cliquez sur Reprendre pour passer au fichier suivant.",
    # The window's title.
    "Paused · {percent}  ·  {app}": "En pause · {percent}  ·  {app}",
    # In the queue's Status column.
    "Paused · {percent}": "En pause · {percent}",
    "Paused": "En pause",
    # ---- when a batch ends
    "Stopped.": "Arrêté.",
    "The unfinished file was deleted. Press Start to continue with the rest.": (
        "Le fichier inachevé a été supprimé. Cliquez sur Démarrer pour continuer avec le reste."
    ),
    "Done: {files} replaced by smaller versions, {size} saved ({percent} smaller)": (
        "Terminé : {files} remplacée par une version plus petite, {size} économisés ({percent} de moins)",
        "Terminé : {files} remplacées par des versions plus petites, {size} économisés ({percent} de moins)",
    ),
    "Done: {files} compressed, {size} saved ({percent} smaller)": (
        "Terminé : {files} compressée, {size} économisés ({percent} de moins)",
        "Terminé : {files} compressées, {size} économisés ({percent} de moins)",
    ),
    "Done: {files} replaced by smaller versions": (
        "Terminé : {files} remplacée par une version plus petite",
        "Terminé : {files} remplacées par des versions plus petites",
    ),
    "Done: {files} compressed": ("Terminé : {files} compressée", "Terminé : {files} compressées"),
    "Took {time}": "Durée : {time}",
    "Empty the {trash} to free the space": "Videz la {trash} pour libérer l'espace",
    "Compression failed.": "La compression a échoué.",
    "Nothing replaced: compressing wouldn't have saved enough space.": (
        "Rien n'a été remplacé : la compression n'aurait pas fait gagner assez d'espace."
    ),
    "Nothing to do: every file was done before.": "Rien à faire : tous les fichiers ont déjà été traités.",
    "Untick “Skip files done before” to compress them anyway.": (
        "Décochez « Ignorer les fichiers déjà traités » pour les compresser quand même."
    ),
    "Nothing to do: every video is already in H.265 or AV1.": "Rien à faire : toutes les vidéos sont déjà en H.265 ou AV1.",
    "Untick “Skip videos already in H.265 or AV1” to compress them anyway.": (
        "Décochez « Ignorer les vidéos déjà en H.265 ou AV1 » pour les compresser quand même."
    ),
    "Nothing to do: every photo holds more than the picture, which compressing would lose.": (
        "Rien à faire : chaque photo contient plus que l'image, ce que la compression perdrait."
    ),
    "Nothing to do: every output already exists.": "Rien à faire : toutes les copies existent déjà.",
    "Tick “Replace outputs that already exist” to redo them.": "Cochez « Remplacer les copies existantes » pour les refaire.",
    "Nothing to do.": "Rien à faire.",
    "{n} failed (hover over it to see why)": (
        "{n} fichier a échoué (survolez-le pour voir pourquoi)",
        "{n} fichiers ont échoué (survolez-les pour voir pourquoi)",
    ),
    "{n} kept, as compressing saved too little": (
        "{n} fichier gardé tel quel, la compression gagnait trop peu",
        "{n} fichiers gardés tels quels, la compression gagnait trop peu",
    ),
    "{n} skipped, as done before": (
        "{n} fichier ignoré, car déjà traité",
        "{n} fichiers ignorés, car déjà traités",
    ),
    "{n} skipped, as already in H.265 or AV1": (
        "{n} vidéo ignorée, car déjà en H.265 ou AV1",
        "{n} vidéos ignorées, car déjà en H.265 ou AV1",
    ),
    "{n} skipped, as they hold more than a photo": (
        "{n} photo ignorée, car elle contient plus qu'une image",
        "{n} photos ignorées, car elles contiennent plus qu'une image",
    ),
    "{n} skipped, as the photo format can't hold them": (
        "{n} photo ignorée, car le format de photo choisi ne peut pas la contenir",
        "{n} photos ignorées, car le format de photo choisi ne peut pas les contenir",
    ),
    "{n} skipped, as the output already exists": (
        "{n} fichier ignoré, car sa copie existe déjà",
        "{n} fichiers ignorés, car leurs copies existent déjà",
    ),
    # ---- what Start does
    "Stop compressing (Ctrl+Enter). The unfinished file is deleted.": (
        "Arrêter la compression (Ctrl+Entrée). Le fichier inachevé est supprimé."
    ),
    "Compress every waiting file, and the finished ones the settings you changed affect (Ctrl+Enter).": (
        "Compresser chaque fichier en attente, et ceux déjà terminés que vos changements de réglages concernent (Ctrl+Entrée)."
    ),
    "Compress every waiting file (Ctrl+Enter).": "Compresser chaque fichier en attente (Ctrl+Entrée).",
    "Everything in the queue is finished.": "Tout est terminé dans la file.",
    "Open {folder}": "Ouvrir {folder}",
    "{files} found so far. You can press Start already: the rest join the queue as they're found.": (
        "{files} trouvée pour l'instant. Vous pouvez déjà cliquer sur Démarrer : les autres fichiers rejoignent la file au fur et à mesure.",
        "{files} trouvées pour l'instant. Vous pouvez déjà cliquer sur Démarrer : les autres fichiers rejoignent la file au fur et à mesure.",
    ),
    "Choose “Videos and photos” under Compress to see the {n} file it has.": (
        "La file contient {n} fichier : choisissez « Vidéos et photos » sous Compresser pour le voir.",
        "La file contient {n} fichiers : choisissez « Vidéos et photos » sous Compresser pour les voir.",
    ),
    "Drag them onto this window, or use Add files.": "Faites-les glisser sur cette fenêtre, ou utilisez Ajouter des fichiers.",
    "{files} to compress again, {size} in total.": "{files} à compresser de nouveau, {size} au total.",
    "The settings you changed affect them. Press Start when you're ready.": (
        "Vos changements de réglages les concernent. Cliquez sur Démarrer quand vous voulez."
    ),
    "{files} ready, {size} in total.": ("{files} prête, {size} au total.", "{files} prêtes, {size} au total."),
    "{n} of them finished before, and the settings you changed affect them. Press Start when you're ready.": (
        "{n} d'entre elles était déjà terminée, et vos changements de réglages la concernent. "
        "Cliquez sur Démarrer quand vous voulez.",
        "{n} d'entre elles étaient déjà terminées, et vos changements de réglages les concernent. "
        "Cliquez sur Démarrer quand vous voulez.",
    ),
    "Press Start when you're ready.": "Cliquez sur Démarrer quand vous voulez.",
    "Tick “Replace outputs that already exist” to compress {files} again with these settings.": (
        "Cochez « Remplacer les copies existantes » pour compresser de nouveau {files} avec ces réglages."
    ),
    # ---- once the queue is finished
    "The queue is finished. The computer goes to sleep in {n} second.": (
        "La file est terminée. L'ordinateur se met en veille dans {n} seconde.",
        "La file est terminée. L'ordinateur se met en veille dans {n} secondes.",
    ),
    "The queue is finished. The computer shuts down in {n} second.": (
        "La file est terminée. L'ordinateur s'éteint dans {n} seconde.",
        "La file est terminée. L'ordinateur s'éteint dans {n} secondes.",
    ),
    "Sleep now": "Mettre en veille maintenant",
    "Shut down now": "Éteindre maintenant",
    "The computer couldn't be put to sleep:\n\n{error}": "L'ordinateur n'a pas pu être mis en veille :\n\n{error}",
    "The computer couldn't be shut down:\n\n{error}": "L'ordinateur n'a pas pu être éteint :\n\n{error}",
    # ---- the estimate
    "Estimating: trying the settings on a few of the files, {done} of {total}…": (
        "Estimation : essai des réglages sur quelques fichiers, {done} sur {total}…"
    ),
    "Estimate: about {size} saved ({percent} smaller), in about {time}.": (
        "Estimation : environ {size} économisés ({percent} de moins), en environ {time}."
    ),
    "Estimate: hardly any space saved, in about {time}.": "Estimation : presque aucune place gagnée, en environ {time}.",
    # ---- the preview
    "Preview with these settings…": "Aperçu avec ces réglages…",
    "Compress part of it with the settings as they are, and compare it with the original.": (
        "Compresse une partie du fichier avec les réglages actuels, et la compare à l'original."
    ),
    "Preview: {name}": "Aperçu : {name}",
    "Frame {number}": "Image {number}",
    "Actual size": "Taille réelle",
    "Show a pixel of the picture as a pixel of the screen, to see the finest detail.": (
        "Afficher chaque pixel de l'image sur un pixel de l'écran, pour voir les moindres détails."
    ),
    "Play compressed part": "Lire la partie compressée",
    "The part that was compressed, in your video player. Its sound is compressed as Start would.": (
        "La partie compressée, dans votre lecteur vidéo. Son son est compressé comme le ferait Démarrer."
    ),
    "Compressing {seconds} seconds of the video with the settings as they are…": (
        "Compression de {seconds} secondes de la vidéo avec les réglages actuels…"
    ),
    "Compressing the photo with the settings as they are…": "Compression de la photo avec les réglages actuels…",
    "Finding the same frames in the original and the compressed part…": (
        "Recherche des mêmes images dans l'original et dans la partie compressée…"
    ),
    "The preview couldn't be made.": "L'aperçu n'a pas pu être créé.",
    "The frames to compare couldn't be read.": "Les images à comparer n'ont pas pu être lues.",
    "Original · {size}": "Original · {size}",
    "Compressed · {size} ({change})": "Compressé · {size} ({change})",
    "{seconds} seconds from {start} on, compressed on {encoder}. The whole video would come to "
    "about {size}, against {original} now.": (
        "{seconds} secondes à partir de {start}, compressées avec {encoder}. La vidéo entière ferait "
        "environ {size}, contre {original} aujourd'hui."
    ),
    # A photo's.
    "Compressed as {format}.": "Compressée en {format}.",
    "Drag the line to compare the two. Nothing is saved: Start compresses for real.": (
        "Faites glisser la ligne pour comparer les deux. Rien n'est enregistré : Démarrer compresse pour de vrai."
    ),
    "Start skips this video, as it's already in {codec}. This is what it would be like anyway.": (
        "Démarrer ignore cette vidéo, déjà en {codec}. Voici quand même ce qu'elle donnerait."
    ),
    "Replacing would keep this original: compressing it wouldn't save enough space.": (
        "Le remplacement garderait cet original : le compresser ne ferait pas gagner assez de place."
    ),
    # ---- closing
    "A video is still being compressed.\n\nStop it, and restart with version {version}? The unfinished file will be deleted.": (
        "Une vidéo est en cours de compression.\n\nL'arrêter, et redémarrer avec la version {version} ? "
        "Le fichier inachevé sera supprimé."
    ),
    "A photo is still being compressed.\n\nStop it, and restart with version {version}? The unfinished file will be deleted.": (
        "Une photo est en cours de compression.\n\nL'arrêter, et redémarrer avec la version {version} ? "
        "Le fichier inachevé sera supprimé."
    ),
    "A file is still being compressed.\n\nStop it, and restart with version {version}? The unfinished file will be deleted.": (
        "Un fichier est en cours de compression.\n\nL'arrêter, et redémarrer avec la version {version} ? "
        "Le fichier inachevé sera supprimé."
    ),
    "A video is still being compressed.\n\nStop and quit? The unfinished file will be deleted.": (
        "Une vidéo est en cours de compression.\n\nArrêter et quitter ? Le fichier inachevé sera supprimé."
    ),
    "A photo is still being compressed.\n\nStop and quit? The unfinished file will be deleted.": (
        "Une photo est en cours de compression.\n\nArrêter et quitter ? Le fichier inachevé sera supprimé."
    ),
    "A file is still being compressed.\n\nStop and quit? The unfinished file will be deleted.": (
        "Un fichier est en cours de compression.\n\nArrêter et quitter ? Le fichier inachevé sera supprimé."
    ),
    "Something went wrong:\n\n{error}": "Une erreur s'est produite :\n\n{error}",
    "FFmpeg could not be found.\n\nInstall FFmpeg, or run:  pip install imageio-ffmpeg": (
        "FFmpeg est introuvable.\n\nInstallez FFmpeg, ou exécutez :  pip install imageio-ffmpeg"
    ),
    # ---- video_files: putting compressed files in place
    "Recycle Bin": "Corbeille",
    "Trash": "Corbeille",
    "Couldn't find any video in the compressed file.": "Aucune vidéo trouvée dans le fichier compressé.",
    "Couldn't read how long the original is, so there's no telling whether the compressed video is complete.": (
        "Impossible de lire la durée de l'original : rien ne dit que la vidéo compressée est complète."
    ),
    "Couldn't read how long the compressed video is.": "Impossible de lire la durée de la vidéo compressée.",
    "The compressed video is {copy} seconds long, but the original is {original} seconds.": (
        "La vidéo compressée dure {copy} secondes, mais l'original {original} secondes."
    ),
    "The compressed video is {copy}, but the original is {original}.": (
        "La vidéo compressée fait {copy}, mais l'original {original}."
    ),
    "Couldn't save the compressed video": "Impossible d'enregistrer la vidéo compressée",
    "Couldn't save the compressed photo": "Impossible d'enregistrer la photo compressée",
    "Couldn't read the files": "Impossible de lire les fichiers",
    "Didn't check out; original kept": "Vérification échouée ; original conservé",
    "{problem} The original was kept.": "{problem} L'original a été conservé.",
    "Would save only {saving}": "Ne gagnerait que {saving}",
    "Wasn't any smaller": "Pas plus petit",
    "Compressing saved less than {saving}, so the original was kept as it was.": (
        "La compression gagnait moins de {saving} : l'original a donc été gardé tel quel."
    ),
    "There's already a different file named {name} here, so the original was kept.": (
        "Un autre fichier nommé {name} existe déjà ici : l'original a donc été conservé."
    ),
    "The original is in the {trash}.": "L'original est dans la {trash}.",
    "Couldn't move the original to the {trash}": "Impossible de mettre l'original à la {trash}",
    "The original was kept.": "L'original a été conservé.",
    "The original was deleted, as it couldn't go to the {trash}.": (
        "L'original a été supprimé, car il ne pouvait pas aller dans la {trash}."
    ),
    "Couldn't rename the compressed video": "Impossible de renommer la vidéo compressée",
    "{note} The compressed video is still at {path}.": "{note} La vidéo compressée se trouve toujours à l'emplacement {path}.",
    "Couldn't rename the compressed photo": "Impossible de renommer la photo compressée",
    "{note} The compressed photo is still at {path}.": "{note} La photo compressée se trouve toujours à l'emplacement {path}.",
    "Couldn't replace the original": "Impossible de remplacer l'original",
    "Is it open in another program?": "Est-il ouvert dans un autre programme ?",
    "The original was deleted.": "L'original a été supprimé.",
    "Couldn't delete the original": "Impossible de supprimer l'original",
    "Is it open in another program, or read-only? The original was kept.": (
        "Est-il ouvert dans un autre programme, ou en lecture seule ? L'original a été conservé."
    ),
    "The original, {name}, was deleted.": "L'original, {name}, a été supprimé.",
    "The original isn't there anymore, so the compressed video was left at {path}.": (
        "L'original n'est plus là, donc la vidéo compressée est restée à l'emplacement {path}."
    ),
    "The original isn't there anymore, so the compressed photo was left at {path}.": (
        "L'original n'est plus là, donc la photo compressée est restée à l'emplacement {path}."
    ),
    # ---- photo_files
    "This isn't a JPEG file, whatever its name says.": "Ce n'est pas un fichier JPEG, quoi qu'en dise son nom.",
    "The JPEG file is damaged.": "Le fichier JPEG est endommagé.",
    "The JPEG file ends before its image.": "Le fichier JPEG s'arrête avant son image.",
    "Holds more than a photo": "Contient plus qu'une photo",
    "After the picture, this file carries something more, such as a motion photo's video, an HDR "
    "version or a depth map, which compressing would lose. It was left as it is.": (
        "Après l'image, ce fichier contient autre chose, comme la vidéo d'une photo animée, une version HDR "
        "ou une carte de profondeur, que la compression perdrait. Il a été laissé tel quel."
    ),
    "CMYK photo: choose JPEG": "Photo CMJN : choisissez JPEG",
    "This photo is in CMYK colors, made for printing, which AVIF can't keep. "
    "Choose JPEG as the photo format to compress it.": (
        "Cette photo est en couleurs CMJN, faites pour l'impression, que l'AVIF ne peut pas garder. "
        "Choisissez JPEG comme format de photo pour la compresser."
    ),
    "The compressed photo couldn't be checked: {error}": "La photo compressée n'a pas pu être vérifiée : {error}",
    "The compressed photo doesn't have exactly the same pixels as the original, so it wasn't kept.": (
        "La photo compressée n'a pas exactement les mêmes pixels que l'original : elle n'a donc pas été gardée."
    ),
    "The AVIF is {avif}, but the photo is {photo}.": "L'AVIF fait {avif}, mais la photo {photo}.",
    "Could not start jpegtran: {error}": "Impossible de lancer jpegtran : {error}",
    "jpegtran stopped with exit code {code}": "jpegtran s'est arrêté avec le code de sortie {code}",
    "This isn't a PNG file, whatever its name says.": "Ce n'est pas un fichier PNG, quoi qu'en dise son nom.",
    "The PNG file is damaged.": "Le fichier PNG est endommagé.",
    "The PNG file is cut short.": "Le fichier PNG est tronqué.",
    "The PNG file is damaged: {error}": "Le fichier PNG est endommagé : {error}",
    "The photo is too big to open: {error}": "La photo est trop grande pour être ouverte : {error}",
    "Couldn't compress the photo: {error}": "Impossible de compresser la photo : {error}",
    "Lossless JPEG needs jpegtran, which this copy of the app doesn't have.": (
        "Le JPEG sans perte nécessite jpegtran, absent de cette copie de l'application."
    ),
    # ---- encode_job, update_check, update_install
    "Could not start ffmpeg: {error}": "Impossible de lancer ffmpeg : {error}",
    "GitHub's answer wasn't a release.": "La réponse de GitHub n'était pas une version.",
    "GitHub's latest release, {tag}, isn't a version number.": "La dernière version sur GitHub, {tag}, n'est pas un numéro de version.",
    "Couldn't download it: {error}": "Impossible de la télécharger : {error}",
    "GitHub's {file} for version {version} is too big.": "Le fichier {file} de la version {version} sur GitHub est trop gros.",
    "This copy can't check signatures, as the cryptography package is missing.": (
        "Cette copie ne peut pas vérifier les signatures, car le paquet cryptography manque."
    ),
    "Version {version}'s signature doesn't match, so it may not come from Premo's own releases. "
    "Nothing was installed.": (
        "La signature de la version {version} ne correspond pas : elle ne vient peut-être pas des versions officielles "
        "de Premo. Rien n'a été installé."
    ),
    "Version {version} has no {file} to install.": "La version {version} n'a pas de {file} à installer.",
    "Couldn't save it in {folder}: {error}": "Impossible de l'enregistrer dans {folder} : {error}",
    "The download doesn't match its checksum: it may be damaged. Nothing was installed.": (
        "Le téléchargement ne correspond pas à sa somme de contrôle : il est peut-être endommagé. Rien n'a été installé."
    ),
}
