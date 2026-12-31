"""The app in Greek: see translations.py.

Each English text maps to its Greek. Where the English has a singular and a plural (ntr), or a count
(tr with n=), the Greek can be a pair: (for 1, for any other number). Fields in braces stay as they are.

The Recycle Bin and the Trash are in the accusative ("Κάδο Ανακύκλωσης"), as every sentence they go in
has them after "στον", "από τον" or "τον". Counts of videos and photos are the same in the nominative
and the accusative, so they fit either place.
"""

TRANSLATIONS = {
    # ---- the settings' constants
    "Make videos and photos smaller. Keep them looking the same.": "Κάντε τα βίντεο και τις φωτογραφίες μικρότερα. Με την ίδια εμφάνιση.",
    "PNGs are always made smaller without changing a pixel.": "Τα PNG μικραίνουν πάντα χωρίς να αλλάξει ούτε ένα pixel.",
    "Pick one or more videos or photos to compress.": "Διαλέξτε ένα ή περισσότερα βίντεο ή φωτογραφίες για συμπίεση.",
    "Add every video and photo in a folder and its subfolders.": "Προσθήκη όλων των βίντεο και φωτογραφιών ενός φακέλου και των υποφακέλων του.",
    "Look in the folders you added again, as if you cleared the queue and added them anew:\n"
    "new files join it, files no longer there leave it, and the rest wait to be compressed again.\n"
    "Files that replaced their originals stay done.": (
        "Νέα αναζήτηση στους φακέλους που προσθέσατε, σαν να αδειάσατε την ουρά και να τους προσθέσατε ξανά:\n"
        "τα νέα αρχεία μπαίνουν, όσα δεν υπάρχουν πια βγαίνουν, και τα υπόλοιπα περιμένουν να συμπιεστούν ξανά.\n"
        "Τα αρχεία που αντικατέστησαν τα πρωτότυπά τους μένουν ολοκληρωμένα."
    ),
    "Each video and photo is swapped for its compressed version, which keeps its name and dates.\n"
    "The compressed version is checked first, and must be at least "
    "{saving} smaller ({lossless} when lossless), or the original stays.": (
        "Κάθε βίντεο και φωτογραφία αντικαθίσταται από τη συμπιεσμένη έκδοσή του, με το ίδιο όνομα και τις ίδιες ημερομηνίες.\n"
        "Η συμπιεσμένη έκδοση ελέγχεται πρώτα και πρέπει να είναι τουλάχιστον {saving} μικρότερη "
        "({lossless} χωρίς απώλειες), αλλιώς το πρωτότυπο μένει."
    ),
    "On: you can get an original back from the {trash}. The space is freed when you empty it.\n"
    "Off: originals are deleted for good, which frees the space right away.": (
        "Ενεργό: μπορείτε να πάρετε πίσω ένα πρωτότυπο από τον {trash}. Ο χώρος ελευθερώνεται όταν τον αδειάσετε.\n"
        "Ανενεργό: τα πρωτότυπα διαγράφονται οριστικά και ο χώρος ελευθερώνεται αμέσως."
    ),
    "Videos in H.265 or AV1 are compressed well already: compressing them again saves little\n"
    "and costs some quality. This also means you can run the same folder again later,\n"
    "and only the new videos get compressed.": (
        "Τα βίντεο σε H.265 ή AV1 είναι ήδη καλά συμπιεσμένα: μια νέα συμπίεση κερδίζει λίγο\n"
        "και χάνει λίγη ποιότητα. Έτσι μπορείτε επίσης να ξαναπεράσετε τον ίδιο φάκελο αργότερα,\n"
        "και να συμπιεστούν μόνο τα νέα βίντεο."
    ),
    "Premo remembers the files it has compressed, and the ones it couldn't make much smaller.\n"
    "So you can run the same folder again later, and only the new and changed files get compressed.\n"
    "Originals are compressed again if you change the settings they were compressed with.": (
        "Το Premo θυμάται τα αρχεία που έχει συμπιέσει, και όσα δεν μπόρεσε να μικρύνει αρκετά.\n"
        "Έτσι μπορείτε να ξαναπεράσετε τον ίδιο φάκελο αργότερα, και να συμπιεστούν μόνο τα νέα αρχεία και όσα άλλαξαν.\n"
        "Τα πρωτότυπα συμπιέζονται ξανά αν αλλάξετε τις ρυθμίσεις με τις οποίες συμπιέστηκαν."
    ),
    "Stops the computer from going to sleep until the queue is finished,\n"
    "so a big batch can run overnight, or for days. The screen can still turn off.": (
        "Ο υπολογιστής δεν μπαίνει σε αναστολή μέχρι να τελειώσει η ουρά,\n"
        "ώστε μια μεγάλη παρτίδα να τρέχει όλη νύχτα ή και για μέρες. Η οθόνη μπορεί να σβήνει κανονικά."
    ),
    "Once a day, ask GitHub which version is the newest, and show a button\n"
    "at the bottom of the window when there's a newer one. Nothing else is sent.": (
        "Μία φορά την ημέρα, ρωτά το GitHub ποια είναι η νεότερη έκδοση και δείχνει ένα κουμπί\n"
        "στο κάτω μέρος του παραθύρου όταν υπάρχει νεότερη. Δεν στέλνεται τίποτε άλλο."
    ),
    "The download is only installed if it's signed by Premo's own releases.": (
        "Η λήψη εγκαθίσταται μόνο αν φέρει την υπογραφή των εκδόσεων του ίδιου του Premo."
    ),
    "lossless JPEG": "JPEG χωρίς απώλειες",
    "lossless PNG": "PNG χωρίς απώλειες",
    "NVIDIA GPU · H.265": "GPU NVIDIA · H.265",
    "NVIDIA GPU · AV1": "GPU NVIDIA · AV1",
    "Intel GPU · H.265": "GPU Intel · H.265",
    "AMD GPU · H.265": "GPU AMD · H.265",
    "GPU (VA-API) · H.265": "GPU (VA-API) · H.265",
    "CPU · H.265": "Επεξεργαστής · H.265",
    "H.265 plays on almost any recent phone, TV or PC.": "Το H.265 παίζει σε σχεδόν κάθε πρόσφατο κινητό, τηλεόραση ή υπολογιστή.",
    "AV1 is 15–20% smaller than H.265, but older phones and TVs can't play it.": (
        "Το AV1 είναι 15–20% μικρότερο από το H.265, αλλά παλαιότερα κινητά και τηλεοράσεις δεν το παίζουν."
    ),
    "MP4 is best for phones and sharing.": "Το MP4 είναι το καλύτερο για κινητά και κοινοποίηση.",
    "MKV keeps every audio and subtitle track.": "Το MKV κρατά όλα τα κομμάτια ήχου και υποτίτλων.",
    "Only matters when turning AVI, MKV and similar files into MP4.\n"
    "Off: surround audio is mixed down to stereo, which plays everywhere.": (
        "Έχει σημασία μόνο όταν AVI, MKV και παρόμοια αρχεία γίνονται MP4.\n"
        "Ανενεργό: ο ήχος surround γίνεται στερεοφωνικός, που παίζει παντού."
    ),
    "MKV always keeps the original audio, surround included.": "Το MKV κρατά πάντα τον αρχικό ήχο, μαζί με το surround.",
    "Each file gets a smaller copy; your originals are never changed.": (
        "Κάθε αρχείο παίρνει ένα μικρότερο αντίγραφο· τα πρωτότυπά σας δεν αλλάζουν ποτέ."
    ),
    "Each file is replaced by a smaller version of itself.": "Κάθε αρχείο αντικαθίσταται από μια μικρότερη έκδοσή του.",
    "Drop videos, photos or folders here": "Επιλέξτε βίντεο, φωτογραφίες ή φακέλους",
    "Drop videos or folders here": "Επιλέξτε βίντεο ή φακέλους",
    "Drop photos or folders here": "Επιλέξτε φωτογραφίες ή φακέλους",
    "MP4, MOV, MKV, AVI, MTS, WebM and more; JPEG and PNG photos. Folders include their subfolders.": (
        "MP4, MOV, MKV, AVI, MTS, WebM και άλλα· φωτογραφίες JPEG και PNG. Οι φάκελοι περιλαμβάνουν τους υποφακέλους τους."
    ),
    "MP4, MOV, MKV, AVI, MTS, WebM and more. Folders include their subfolders.": (
        "MP4, MOV, MKV, AVI, MTS, WebM και άλλα. Οι φάκελοι περιλαμβάνουν τους υποφακέλους τους."
    ),
    "JPEG and PNG photos. Folders include their subfolders.": (
        "Φωτογραφίες JPEG και PNG. Οι φάκελοι περιλαμβάνουν τους υποφακέλους τους."
    ),
    "No new videos or photos.": "Κανένα νέο βίντεο ή φωτογραφία.",
    "No new videos.": "Κανένα νέο βίντεο.",
    "No new photos.": "Καμία νέα φωτογραφία.",
    "No videos or photos found in what you added.": "Δεν βρέθηκαν βίντεο ή φωτογραφίες σε όσα προσθέσατε.",
    "No videos found in what you added.": "Δεν βρέθηκαν βίντεο σε όσα προσθέσατε.",
    "No photos found in what you added.": "Δεν βρέθηκαν φωτογραφίες σε όσα προσθέσατε.",
    "Add videos or photos to the queue first.": "Προσθέστε πρώτα βίντεο ή φωτογραφίες στην ουρά.",
    "Add videos to the queue first.": "Προσθέστε πρώτα βίντεο στην ουρά.",
    "Add photos to the queue first.": "Προσθέστε πρώτα φωτογραφίες στην ουρά.",
    "Add some videos or photos to get started.": "Προσθέστε βίντεο ή φωτογραφίες για να ξεκινήσετε.",
    "Add some videos to get started.": "Προσθέστε βίντεο για να ξεκινήσετε.",
    "Add some photos to get started.": "Προσθέστε φωτογραφίες για να ξεκινήσετε.",
    "Add more videos or photos, or right-click a file to open or show it.": (
        "Προσθέστε κι άλλα βίντεο ή φωτογραφίες, ή κάντε δεξί κλικ σε ένα αρχείο για να το ανοίξετε ή να το εντοπίσετε."
    ),
    "Add more videos, or right-click a file to open or show it.": (
        "Προσθέστε κι άλλα βίντεο, ή κάντε δεξί κλικ σε ένα αρχείο για να το ανοίξετε ή να το εντοπίσετε."
    ),
    "Add more photos, or right-click a file to open or show it.": (
        "Προσθέστε κι άλλες φωτογραφίες, ή κάντε δεξί κλικ σε ένα αρχείο για να το ανοίξετε ή να το εντοπίσετε."
    ),
    "Looking for videos and photos in {folder}…": "Αναζήτηση βίντεο και φωτογραφιών στο {folder}…",
    "Looking for videos in {folder}…": "Αναζήτηση βίντεο στο {folder}…",
    "Looking for photos in {folder}…": "Αναζήτηση φωτογραφιών στο {folder}…",
    "Add videos and photos": "Προσθήκη βίντεο και φωτογραφιών",
    "Add videos": "Προσθήκη βίντεο",
    "Add photos": "Προσθήκη φωτογραφιών",
    "Add every one of the videos and photos in a folder": "Προσθήκη όλων των βίντεο και φωτογραφιών ενός φακέλου",
    "Add every one of the videos in a folder": "Προσθήκη όλων των βίντεο ενός φακέλου",
    "Add every one of the photos in a folder": "Προσθήκη όλων των φωτογραφιών ενός φακέλου",
    "Only videos are compressed now, and the queue has none.": "Τώρα συμπιέζονται μόνο βίντεο, και η ουρά δεν έχει κανένα.",
    "Only photos are compressed now, and the queue has none.": "Τώρα συμπιέζονται μόνο φωτογραφίες, και η ουρά δεν έχει καμία.",
    "Found {files}, but only videos are compressed now.": (
        "Βρέθηκε {files}, αλλά τώρα συμπιέζονται μόνο βίντεο.",
        "Βρέθηκαν {files}, αλλά τώρα συμπιέζονται μόνο βίντεο.",
    ),
    "Found {files}, but only photos are compressed now.": (
        "Βρέθηκε {files}, αλλά τώρα συμπιέζονται μόνο φωτογραφίες.",
        "Βρέθηκαν {files}, αλλά τώρα συμπιέζονται μόνο φωτογραφίες.",
    ),
    # ---- the queue
    "Waiting": "Σε αναμονή",
    "Encoding": "Κωδικοποίηση",
    "✓ Done": "✓ Έτοιμο",
    "Original kept": "Έμεινε το πρωτότυπο",
    "Skipped": "Παραλείφθηκε",
    "✕ Failed": "✕ Απέτυχε",
    "Stopped": "Διακόπηκε",
    "{size} bytes": "{size} byte",
    "{size} KB": "{size} KB",
    "{size} MB": "{size} MB",
    "{size} GB": "{size} GB",
    "{size} TB": "{size} TB",
    "{seconds} s": "{seconds} δευτ.",
    "{minutes} min": "{minutes} λεπ.",
    "{hours} h {minutes} min": "{hours} ώρ. {minutes} λεπ.",
    "{days} d {hours} h": "{days} ημ. {hours} ώρ.",
    "less than a minute left": "απομένει λιγότερο από ένα λεπτό",
    "about {time} left": "απομένουν περίπου {time}",
    "Encoding…": "Κωδικοποίηση…",
    "{n} video": ("{n} βίντεο", "{n} βίντεο"),
    "{n} new video": ("{n} νέο βίντεο", "{n} νέα βίντεο"),
    # Only in "{files} to compress again", which says what "finished" says in English.
    "{n} finished video": ("{n} βίντεο", "{n} βίντεο"),
    "{n} original video": ("{n} πρωτότυπο βίντεο", "{n} πρωτότυπα βίντεο"),
    "{n} photo": ("{n} φωτογραφία", "{n} φωτογραφίες"),
    "{n} new photo": ("{n} νέα φωτογραφία", "{n} νέες φωτογραφίες"),
    "{n} finished photo": ("{n} φωτογραφία", "{n} φωτογραφίες"),
    "{n} original photo": ("{n} πρωτότυπη φωτογραφία", "{n} πρωτότυπες φωτογραφίες"),
    "{videos} and {photos}": "{videos} και {photos}",
    "ffmpeg failed": "το ffmpeg απέτυχε",
    "File": "Αρχείο",
    "Details": "Λεπτομέρειες",
    "Size": "Μέγεθος",
    "Status": "Κατάσταση",
    "Result": "Αποτέλεσμα",
    "The original file, in its subfolder of the folder you added. Hover over a name to see where it is.": (
        "Το πρωτότυπο αρχείο, στον υποφάκελό του μέσα στον φάκελο που προσθέσατε. "
        "Περάστε το ποντίκι πάνω από ένα όνομα για να δείτε πού βρίσκεται."
    ),
    "Length and resolution of a video; width and height of a photo.": (
        "Διάρκεια και ανάλυση ενός βίντεο· πλάτος και ύψος μιας φωτογραφίας."
    ),
    "Size of the original.": "Μέγεθος του πρωτοτύπου.",
    "Hover over a file that failed or was skipped to see why.": (
        "Περάστε το ποντίκι πάνω από ένα αρχείο που απέτυχε ή παραλείφθηκε για να δείτε γιατί."
    ),
    "Size of the compressed file, and how it compares with the original.": (
        "Μέγεθος του συμπιεσμένου αρχείου, και πώς συγκρίνεται με το πρωτότυπο."
    ),
    "Replaced by {path}": "Αντικαταστάθηκε από το {path}",
    "This copy is bigger than the original. Try a lower quality, or keep the original.": (
        "Αυτό το αντίγραφο είναι μεγαλύτερο από το πρωτότυπο. Δοκιμάστε χαμηλότερη ποιότητα ή κρατήστε το πρωτότυπο."
    ),
    "Already {codec}": "Ήδη {codec}",
    "This video is already compressed with {codec}. Untick “Skip videos already in H.265 or AV1” to compress it anyway.": (
        "Αυτό το βίντεο είναι ήδη συμπιεσμένο με {codec}. Αποεπιλέξτε το «Παράλειψη βίντεο ήδη σε H.265 ή AV1» "
        "για να συμπιεστεί παρ' όλα αυτά."
    ),
    "Done before": "Έχει ήδη γίνει",
    "Saved too little before": "Κέρδισε πολύ λίγο την άλλη φορά",
    "Premo made this file on {date}. Compressing it again would save little, and could cost quality.": (
        "Το Premo έφτιαξε αυτό το αρχείο στις {date}. Μια νέα συμπίεση θα κέρδιζε λίγο, και ίσως έχανε ποιότητα."
    ),
    "Premo compressed this file with these settings on {date}, and saved the copy as {path}.": (
        "Το Premo συμπίεσε αυτό το αρχείο με αυτές τις ρυθμίσεις στις {date}, και αποθήκευσε το αντίγραφο ως {path}."
    ),
    "Premo compressed this file with these settings on {date}, but it saved too little, so the original was kept.": (
        "Το Premo συμπίεσε αυτό το αρχείο με αυτές τις ρυθμίσεις στις {date}, αλλά κέρδισε πολύ λίγο, οπότε κρατήθηκε το πρωτότυπο."
    ),
    "To compress it anyway, right-click it and choose “Try again”, or untick “Skip files done before”.": (
        "Για να συμπιεστεί παρ' όλα αυτά, κάντε δεξί κλικ πάνω του και επιλέξτε «Δοκιμή ξανά», "
        "ή αποεπιλέξτε το «Παράλειψη όσων έχουν ήδη γίνει»."
    ),
    "Compressing videos and photos": "Συμπίεση βίντεο και φωτογραφιών",
    # ---- the About window
    "{app} is under the [MIT License]({url}).": "Το {app} διατίθεται με την [άδεια MIT]({url}).",
    "It uses FFmpeg, Qt, PySide6, Pillow and libjpeg-turbo, each under its own license: see [{file}]({url}).": (
        "Χρησιμοποιεί τα FFmpeg, Qt, PySide6, Pillow και libjpeg-turbo, το καθένα με τη δική του άδεια: δείτε το [{file}]({url})."
    ),
    "About {app}": "Σχετικά με το {app}",
    "Version {version}": "Έκδοση {version}",
    "Report a bug": "Αναφορά σφάλματος",
    "Tell us what went wrong, on GitHub. The version and system are filled in for you.": (
        "Πείτε μας τι πήγε στραβά, στο GitHub. Η έκδοση και το σύστημα συμπληρώνονται αυτόματα."
    ),
    "Source code": "Πηγαίος κώδικας",
    "See the code, ask for a feature, or contribute, on GitHub.": (
        "Δείτε τον κώδικα, ζητήστε μια δυνατότητα ή συνεισφέρετε, στο GitHub."
    ),
    "Check for updates": "Έλεγχος για ενημερώσεις",
    "Ask GitHub now whether there's a newer version.": "Ερώτηση στο GitHub τώρα, αν υπάρχει νεότερη έκδοση.",
    "Check for updates automatically": "Αυτόματος έλεγχος για ενημερώσεις",
    "License": "Άδεια",
    "{app} is free and open source under the MIT License. It includes FFmpeg (GPL v3), "
    "Qt (LGPL v3), Pillow and libjpeg-turbo, each under its own license.": (
        "Το {app} είναι δωρεάν λογισμικό ανοιχτού κώδικα με την άδεια MIT. Περιλαμβάνει τα FFmpeg (GPL v3), "
        "Qt (LGPL v3), Pillow και libjpeg-turbo, το καθένα με τη δική του άδεια."
    ),
    "Open licenses folder": "Άνοιγμα φακέλου αδειών",
    "The full license texts of everything included:\n{folder}": "Τα πλήρη κείμενα των αδειών για όλα όσα περιλαμβάνονται:\n{folder}",
    "Close": "Κλείσιμο",
    "Made by {author}": "Δημιουργός: {author}",
    "Checking for updates…": "Έλεγχος για ενημερώσεις…",
    "Version {version} is available": "Η έκδοση {version} είναι διαθέσιμη",
    "See what's new, and install it.": "Δείτε τι νέο έχει, και εγκαταστήστε τη.",
    "Open its page on GitHub, with what's new and the downloads.": (
        "Άνοιγμα της σελίδας της στο GitHub, με τα νέα της και τις λήψεις."
    ),
    "Couldn't check for updates": "Ο έλεγχος για ενημερώσεις απέτυχε",
    "Up to date": "Ενημερωμένο",
    # ---- updating
    "Premo closes, installs version {version}, and opens again.": (
        "Το Premo κλείνει, εγκαθιστά την έκδοση {version} και ανοίγει ξανά."
    ),
    "Your AppImage is replaced with version {version}, and the app opens again.": (
        "Το AppImage σας αντικαθίσταται με την έκδοση {version} και η εφαρμογή ανοίγει ξανά."
    ),
    "Premo closes and asks for your password to install version {version}, then opens again.": (
        "Το Premo κλείνει και ζητά τον κωδικό σας για να εγκαταστήσει την έκδοση {version}, και μετά ανοίγει ξανά."
    ),
    "This copy of Premo doesn't update itself: download version {version} from its page on GitHub.": (
        "Αυτό το αντίγραφο του Premo δεν ενημερώνεται μόνο του: κατεβάστε την έκδοση {version} από τη σελίδα της στο GitHub."
    ),
    "Update {app}": "Ενημέρωση του {app}",
    "You have version {version}.": "Έχετε την έκδοση {version}.",
    "What's new": "Τι νέο υπάρχει",
    "See it on GitHub": "Δείτε τη στο GitHub",
    "Open this version's page on GitHub, with what's new and the downloads.": (
        "Άνοιγμα της σελίδας αυτής της έκδοσης στο GitHub, με τα νέα της και τις λήψεις."
    ),
    "Later": "Αργότερα",
    "Update and restart": "Ενημέρωση και επανεκκίνηση",
    "You have the newest version": "Έχετε τη νεότερη έκδοση",
    "Getting the list of changes…": "Λήψη της λίστας αλλαγών…",
    "See [what's new in version {version}]({url}) on GitHub.": "Δείτε [τι νέο έχει η έκδοση {version}]({url}) στο GitHub.",
    "Downloading…": "Λήψη…",
    "Cancel": "Άκυρο",
    "Downloading version {version}…": "Λήψη της έκδοσης {version}…",
    "Downloading version {version}…  {received} of {total}": "Λήψη της έκδοσης {version}…  {received} από {total}",
    "Downloaded and checked.": "Κατέβηκε και ελέγχθηκε.",
    "The update wasn't installed. {reason}": "Η ενημέρωση δεν εγκαταστάθηκε. {reason}",
    "Try again": "Δοκιμή ξανά",
    "Restart to update to version {version}": "Επανεκκίνηση για ενημέρωση στην έκδοση {version}",
    "Version {version} is downloaded and checked. Restart to install it.": (
        "Η έκδοση {version} κατέβηκε και ελέγχθηκε. Κάντε επανεκκίνηση για να εγκατασταθεί."
    ),
    "Update available: version {version}": "Διαθέσιμη ενημέρωση: έκδοση {version}",
    "You have version {current}. See what's new in version {version}, and install it.": (
        "Έχετε την έκδοση {current}. Δείτε τι νέο έχει η έκδοση {version}, και εγκαταστήστε τη."
    ),
    "You have version {current}. Open version {version}'s page on GitHub,\nwith what's new and the downloads.": (
        "Έχετε την έκδοση {current}. Άνοιγμα της σελίδας της έκδοσης {version} στο GitHub,\nμε τα νέα της και τις λήψεις."
    ),
    "The download isn't there anymore: {path}": "Η λήψη δεν υπάρχει πια: {path}",
    "Version {version} couldn't be installed:\n\n{error}\n\nClick the update button to try again, or download it from GitHub.": (
        "Η έκδοση {version} δεν εγκαταστάθηκε:\n\n{error}\n\n"
        "Πατήστε το κουμπί ενημέρωσης για να δοκιμάσετε ξανά, ή κατεβάστε τη από το GitHub."
    ),
    "The update couldn't be started:\n\n{error}": "Η ενημέρωση δεν ξεκίνησε:\n\n{error}",
    # ---- the main window
    "Queue": "Ουρά",
    "Add files…": "Προσθήκη αρχείων…",
    "Add folder…": "Προσθήκη φακέλου…",
    "Rescan": "Νέα σάρωση",
    "Remove": "Αφαίρεση",
    "Clear completed": "Εκκαθάριση ολοκληρωμένων",
    "Take the selected files out of the queue (Delete key). The files stay on disk.": (
        "Αφαίρεση των επιλεγμένων αρχείων από την ουρά (πλήκτρο Delete). Τα αρχεία μένουν στον δίσκο."
    ),
    "Take compressed and skipped files out of the list. The files stay on disk.": (
        "Αφαίρεση των συμπιεσμένων αρχείων και όσων παραλείφθηκαν από τη λίστα. Τα αρχεία μένουν στον δίσκο."
    ),
    "Double-click a file to open it, or to find its compressed copy once it's done. Right-click for more.": (
        "Διπλό κλικ σε ένα αρχείο για να ανοίξει, ή για να βρείτε το συμπιεσμένο αντίγραφό του όταν είναι έτοιμο. "
        "Δεξί κλικ για περισσότερα."
    ),
    "Settings": "Ρυθμίσεις",
    "Smaller": "Μικρότερο",
    "Better": "Καλύτερο",
    "Compress": "Συμπίεση",
    "Videos and photos": "Βίντεο και φωτογραφίες",
    "Compress every video and photo you add.": "Συμπίεση κάθε βίντεο και φωτογραφίας που προσθέτετε.",
    "Only videos": "Μόνο βίντεο",
    "Leave photos out of the queue, and alone.": "Οι φωτογραφίες μένουν έξω από την ουρά, και ανέγγιχτες.",
    "Only photos": "Μόνο φωτογραφίες",
    "Leave videos out of the queue, and alone.": "Τα βίντεο μένουν έξω από την ουρά, και ανέγγιχτα.",
    "Skip files done before": "Παράλειψη όσων έχουν ήδη γίνει",
    "Which files in what you add get compressed: videos, photos, or both.": (
        "Ποια αρχεία από όσα προσθέτετε συμπιέζονται: βίντεο, φωτογραφίες ή και τα δύο."
    ),
    "Videos": "Βίντεο",
    "Encoder": "Κωδικοποιητής",
    "Automatic: GPU when available": "Αυτόματα: GPU όταν υπάρχει",
    "Uses the graphics card when there is one that can encode, NVIDIA's first, and the CPU otherwise.": (
        "Χρησιμοποιεί την κάρτα γραφικών όταν υπάρχει κάποια που κωδικοποιεί, πρώτα της NVIDIA, αλλιώς τον επεξεργαστή."
    ),
    "NVIDIA GPU (NVENC)": "GPU NVIDIA (NVENC)",
    "Always the NVIDIA graphics card: by far the fastest.": "Πάντα την κάρτα γραφικών NVIDIA: με διαφορά η πιο γρήγορη.",
    "Intel GPU (Quick Sync)": "GPU Intel (Quick Sync)",
    "Always the Intel graphics: fast, but files come out bigger than with an NVIDIA card or the CPU.": (
        "Πάντα τα γραφικά Intel: γρήγορα, αλλά τα αρχεία βγαίνουν μεγαλύτερα απ' ό,τι με κάρτα NVIDIA ή με τον επεξεργαστή."
    ),
    "AMD GPU (AMF)": "GPU AMD (AMF)",
    "Always the AMD graphics card: fast, but files come out bigger than with an NVIDIA card or the CPU.": (
        "Πάντα την κάρτα γραφικών AMD: γρήγορη, αλλά τα αρχεία βγαίνουν μεγαλύτερα απ' ό,τι με κάρτα NVIDIA ή με τον επεξεργαστή."
    ),
    "Intel or AMD GPU (VA-API)": "GPU Intel ή AMD (VA-API)",
    "Always the Intel or AMD graphics card: fast, but files come out bigger than with an NVIDIA card or the CPU.": (
        "Πάντα την κάρτα γραφικών Intel ή AMD: γρήγορη, αλλά τα αρχεία βγαίνουν μεγαλύτερα απ' ό,τι με κάρτα NVIDIA "
        "ή με τον επεξεργαστή."
    ),
    "CPU (x265)": "Επεξεργαστής (x265)",
    "Works on any PC, but is many times slower than the graphics card.": (
        "Δουλεύει σε κάθε υπολογιστή, αλλά είναι πολλές φορές πιο αργός από την κάρτα γραφικών."
    ),
    "Quality": "Ποιότητα",
    # The quality slider's levels: shown after "Quality".
    "Smallest file": "Ελάχιστο μέγεθος",
    "Visibly softer. Fine for sending in a chat or by email.": "Ορατά πιο θολό. Αρκεί για αποστολή σε συνομιλία ή με email.",
    "Small": "Μικρό μέγεθος",
    "Much smaller, with slight softening of fine detail.": "Πολύ μικρότερο, με ελαφρύ θόλωμα στις λεπτομέρειες.",
    # For both the quality and the speed.
    "Balanced": "Ισορροπημένη",
    "Hard to tell from the original in normal viewing.": "Δύσκολα ξεχωρίζει από το πρωτότυπο σε κανονική προβολή.",
    "High": "Υψηλή",
    "For footage you want to edit or archive.": "Για πλάνα που θέλετε να επεξεργαστείτε ή να αρχειοθετήσετε.",
    "Near lossless": "Σχεδόν χωρίς απώλειες",
    "Largest files. Hard to tell apart even up close.": "Τα μεγαλύτερα αρχεία. Δύσκολα ξεχωρίζουν ακόμη και από κοντά.",
    "Visibly softer. Fine for sharing in a chat.": "Ορατά πιο θολό. Αρκεί για κοινοποίηση σε συνομιλία.",
    "For photos you want to print or edit.": "Για φωτογραφίες που θέλετε να τυπώσετε ή να επεξεργαστείτε.",
    "Speed": "Ταχύτητα",
    "Fast": "Γρήγορη",
    "Quickest, but files come out 20–30% bigger.": "Η πιο γρήγορη, αλλά τα αρχεία βγαίνουν 20–30% μεγαλύτερα.",
    "Much smaller files; takes 2–3 times as long as Fast.": (
        "Πολύ μικρότερα αρχεία· παίρνει 2–3 φορές περισσότερο από τη «Γρήγορη»."
    ),
    "Thorough": "Διεξοδική",
    "A few percent smaller than Balanced with H.265, and slower.": (
        "Λίγο μικρότερα αρχεία από την «Ισορροπημένη» με H.265, και πιο αργά."
    ),
    "Codec": "Codec",
    "Format": "Μορφή",
    "Skip videos already in H.265 or AV1": "Παράλειψη βίντεο ήδη σε H.265 ή AV1",
    "Keep 5.1 surround sound": "Διατήρηση ήχου surround 5.1",
    "Photos": "Φωτογραφίες",
    "JPEG opens everywhere.": "Το JPEG ανοίγει παντού.",
    "AVIF is about a third smaller than JPEG, but needs Windows 11, Android 12, iOS 16 or newer.": (
        "Το AVIF είναι περίπου κατά ένα τρίτο μικρότερο από το JPEG, αλλά θέλει Windows 11, Android 12, iOS 16 ή νεότερα."
    ),
    "JPEG, lossless": "JPEG, χωρίς απώλειες",
    "Every pixel stays the same, so JPEGs only get 5–10% smaller. The quality doesn't apply.": (
        "Κάθε pixel μένει ίδιο, γι' αυτό τα JPEG μικραίνουν μόνο 5–10%. Η ποιότητα δεν παίζει ρόλο."
    ),
    "Save to": "Αποθήκευση",
    "Next to each original": "Δίπλα σε κάθε πρωτότυπο",
    "Each compressed copy goes in the same folder as its original.": (
        "Κάθε συμπιεσμένο αντίγραφο μπαίνει στον ίδιο φάκελο με το πρωτότυπό του."
    ),
    "This folder:": "Σε αυτόν τον φάκελο:",
    "All compressed copies go in one folder of your choice.": "Όλα τα συμπιεσμένα αντίγραφα μπαίνουν σε έναν φάκελο της επιλογής σας.",
    "Choose a folder…": "Επιλέξτε φάκελο…",
    "Browse…": "Αναζήτηση…",
    "Choose the folder to save the compressed files in.": "Επιλέξτε τον φάκελο όπου θα αποθηκευτούν τα συμπιεσμένα αρχεία.",
    "Replace the originals": "Αντικατάσταση των πρωτοτύπων",
    "Move the originals to the {trash}": "Πρωτότυπα στον {trash}",
    "Replace outputs that already exist": "Αντικατάσταση υπαρχόντων αντιγράφων",
    "Off: a file whose compressed copy already exists is skipped.\nOn: that copy is made again and replaced.": (
        "Ανενεργό: ένα αρχείο του οποίου το συμπιεσμένο αντίγραφο υπάρχει ήδη παραλείπεται.\n"
        "Ενεργό: το αντίγραφο φτιάχνεται ξανά και αντικαθίσταται."
    ),
    "Keep the computer awake": "Κρατήστε τον υπολογιστή ανοιχτό",
    "Needs systemd-inhibit, which this computer doesn't have.": "Χρειάζεται το systemd-inhibit, που δεν υπάρχει σε αυτόν τον υπολογιστή.",
    "Let other programs go first": "Πρώτα τα άλλα προγράμματα",
    "Compress at low priority: the programs you use get the processor first, so the computer\n"
    "stays quick to respond. When nothing else needs it, compressing still goes at full speed.": (
        "Συμπίεση με χαμηλή προτεραιότητα: τα προγράμματα που χρησιμοποιείτε παίρνουν πρώτα τον επεξεργαστή,\n"
        "ώστε ο υπολογιστής να αποκρίνεται γρήγορα. Όταν δεν τον χρειάζεται τίποτε άλλο, η συμπίεση τρέχει με πλήρη ταχύτητα."
    ),
    # What the computer does once the queue is finished: shown after "When finished:".
    "Do nothing": "Καμία ενέργεια",
    "Leave the computer as it is.": "Ο υπολογιστής μένει όπως είναι.",
    "Sleep": "Αναστολή λειτουργίας",
    "Put the computer to sleep, after a minute in which you can cancel.": (
        "Ο υπολογιστής μπαίνει σε αναστολή λειτουργίας, μετά από ένα λεπτό στο οποίο μπορείτε να το ακυρώσετε."
    ),
    "Shut down": "Τερματισμός λειτουργίας",
    "Shut the computer down, after a minute in which you can cancel.": (
        "Ο υπολογιστής τερματίζεται, μετά από ένα λεπτό στο οποίο μπορείτε να το ακυρώσετε."
    ),
    "What the computer does once the queue is finished, unless you stop it first.\n"
    "For this time only: afterwards, and each time the app opens, it's back to Do nothing.": (
        "Τι κάνει ο υπολογιστής όταν τελειώσει η ουρά, εκτός αν τη σταματήσετε πριν.\n"
        "Μόνο για αυτήν τη φορά: μετά, και κάθε φορά που ανοίγει η εφαρμογή, επιστρέφει σε «Καμία ενέργεια»."
    ),
    "When finished: {action}": "Στο τέλος: {action}",
    "Needs systemctl, which this computer doesn't have.": "Χρειάζεται το systemctl, που δεν υπάρχει σε αυτόν τον υπολογιστή.",
    "Estimate": "Εκτίμηση",
    "Compress a few seconds of some of the videos, and some of the photos, to see how much space\n"
    "Start would save, and how long it would take. Nothing is saved, and the queue stays as it is.": (
        "Συμπίεση λίγων δευτερολέπτων από μερικά βίντεο, και μερικών φωτογραφιών, για να δείτε πόσο χώρο\n"
        "θα εξοικονομούσε η «Έναρξη» και πόσο θα διαρκούσε. Τίποτα δεν αποθηκεύεται, και η ουρά μένει ως έχει."
    ),
    "Stop estimating.": "Διακοπή της εκτίμησης.",
    "Pause": "Παύση",
    "Hold the compressing where it is, to have the computer to yourself for a while.\n"
    "Nothing is lost: Resume goes on from there.": (
        "Η συμπίεση σταματά εκεί που βρίσκεται, για να έχετε τον υπολογιστή δικό σας για λίγο.\n"
        "Δεν χάνεται τίποτα: η «Συνέχεια» προχωρά από εκεί."
    ),
    "Resume": "Συνέχεια",
    "Go on compressing from where it was paused.": "Η συμπίεση συνεχίζει από εκεί που σταμάτησε.",
    "Open output folder": "Άνοιγμα φακέλου εξόδου",
    "Start": "Έναρξη",
    "Stop": "Διακοπή",
    "Stopping…": "Σταματά…",
    "Light or dark. System follows your computer's setting.": (
        "Φωτεινό ή σκοτεινό. Το «Σύστημα» ακολουθεί τη ρύθμιση του υπολογιστή σας."
    ),
    "System": "Σύστημα",
    "Light or dark, as your system is set, and switches when it does.": (
        "Φωτεινό ή σκοτεινό, όπως είναι ρυθμισμένο το σύστημά σας, και αλλάζει όταν αλλάζει κι αυτό."
    ),
    "Light": "Φωτεινό",
    "Always light, whatever the system's setting.": "Πάντα φωτεινό, όποια κι αν είναι η ρύθμιση του συστήματος.",
    "Dark": "Σκοτεινό",
    "Always dark, whatever the system's setting.": "Πάντα σκοτεινό, όποια κι αν είναι η ρύθμιση του συστήματος.",
    "Theme: {theme}": "Θέμα: {theme}",
    "Version, license, updates, and how to report a bug (F1).": "Έκδοση, άδεια, ενημερώσεις, και πώς να αναφέρετε ένα σφάλμα (F1).",
    "Language: {language}": "Γλώσσα: {language}",
    "The language of this window. System uses your computer's language.": (
        "Η γλώσσα αυτού του παραθύρου. Το «Σύστημα» χρησιμοποιεί τη γλώσσα του υπολογιστή σας."
    ),
    "System ({language})": "Σύστημα ({language})",
    # Names the language it's written in.
    "Premo will be in English the next time you open it.": (
        "Το Premo θα είναι στα ελληνικά την επόμενη φορά που θα το ανοίξετε."
    ),
    # ---- settings hints
    "AV1 needs the NVIDIA GPU: set the encoder to Automatic or NVIDIA GPU.": (
        "Το AV1 χρειάζεται την GPU NVIDIA: ορίστε τον κωδικοποιητή σε «Αυτόματα» ή «GPU NVIDIA»."
    ),
    "JPEG quality {jpeg} (adjusted to each photo's own)  ·  AVIF quality {avif}": (
        "Ποιότητα JPEG {jpeg} (προσαρμοσμένη σε κάθε φωτογραφία)  ·  ποιότητα AVIF {avif}"
    ),
    "This copy of the app has no jpegtran, which lossless JPEGs need.": (
        "Αυτό το αντίγραφο της εφαρμογής δεν έχει το jpegtran, που χρειάζονται τα JPEG χωρίς απώλειες."
    ),
    "MP4, MOV and M4V videos keep their names; other videos become name.mp4.": (
        "Τα βίντεο MP4, MOV και M4V κρατούν τα ονόματά τους· τα άλλα βίντεο γίνονται όνομα.mp4."
    ),
    "MKV videos keep their names; other videos become name.mkv.": (
        "Τα βίντεο MKV κρατούν τα ονόματά τους· τα άλλα βίντεο γίνονται όνομα.mkv."
    ),
    "JPEGs become name.avif, and PNGs keep their names.": "Τα JPEG γίνονται όνομα.avif και τα PNG κρατούν τα ονόματά τους.",
    "Photos keep their names.": "Οι φωτογραφίες κρατούν τα ονόματά τους.",
    "Each original is only replaced once its compressed version is checked.": (
        "Κάθε πρωτότυπο αντικαθίσταται μόνο αφού ελεγχθεί η συμπιεσμένη έκδοσή του."
    ),
    "Files from an added folder keep their subfolders in here.": "Τα αρχεία από έναν φάκελο που προσθέσατε κρατούν εδώ τους υποφακέλους τους.",
    "{list} or {last}": "{list} ή {last}",
    "Copies are named name_smaller{endings}. Your originals are kept as they are.": (
        "Τα αντίγραφα ονομάζονται όνομα_smaller{endings}. Τα πρωτότυπά σας μένουν ως έχουν."
    ),
    "Many times slower than the GPU, for files that are barely smaller.": (
        "Πολλές φορές πιο αργά από την GPU, για αρχεία ελάχιστα μικρότερα."
    ),
    "Looking for a graphics card…": "Αναζήτηση κάρτας γραφικών…",
    "No graphics card that can encode was found, so the CPU will encode. This is much slower.": (
        "Δεν βρέθηκε κάρτα γραφικών που να κωδικοποιεί, οπότε θα κωδικοποιεί ο επεξεργαστής. Αυτό είναι πολύ πιο αργό."
    ),
    "NVIDIA GPU found, so encoding will be fast.": "Βρέθηκε GPU NVIDIA, οπότε η κωδικοποίηση θα είναι γρήγορη.",
    "NVIDIA GPU (not available here)": "GPU NVIDIA (δεν υπάρχει εδώ)",
    "No NVIDIA graphics card that can encode H.265 was found on this PC.": (
        "Δεν βρέθηκε σε αυτόν τον υπολογιστή κάρτα γραφικών NVIDIA που να κωδικοποιεί H.265."
    ),
    "Intel GPU found, so encoding will be fast.": "Βρέθηκε GPU Intel, οπότε η κωδικοποίηση θα είναι γρήγορη.",
    "Intel GPU (not available here)": "GPU Intel (δεν υπάρχει εδώ)",
    "No Intel graphics that can encode H.265 were found on this PC.": (
        "Δεν βρέθηκαν σε αυτόν τον υπολογιστή γραφικά Intel που να κωδικοποιούν H.265."
    ),
    "AMD GPU found, so encoding will be fast.": "Βρέθηκε GPU AMD, οπότε η κωδικοποίηση θα είναι γρήγορη.",
    "AMD GPU (not available here)": "GPU AMD (δεν υπάρχει εδώ)",
    "No AMD graphics card that can encode H.265 was found on this PC.": (
        "Δεν βρέθηκε σε αυτόν τον υπολογιστή κάρτα γραφικών AMD που να κωδικοποιεί H.265."
    ),
    "Graphics card found (VA-API), so encoding will be fast.": (
        "Βρέθηκε κάρτα γραφικών (VA-API), οπότε η κωδικοποίηση θα είναι γρήγορη."
    ),
    "Intel or AMD GPU (not available here)": "GPU Intel ή AMD (δεν υπάρχει εδώ)",
    "No graphics card that encodes H.265 through VA-API was found on this PC.": (
        "Δεν βρέθηκε σε αυτόν τον υπολογιστή κάρτα γραφικών που να κωδικοποιεί H.265 μέσω VA-API."
    ),
    "AV1 (needs an RTX 40 GPU)": "AV1 (θέλει GPU RTX 40)",
    "Encoding AV1 needs an NVIDIA RTX 40-series graphics card or newer.": (
        "Η κωδικοποίηση AV1 θέλει κάρτα γραφικών NVIDIA σειράς RTX 40 ή νεότερη."
    ),
    "JPEG, lossless (not available here)": "JPEG, χωρίς απώλειες (δεν υπάρχει εδώ)",
    "Lossless JPEGs need jpegtran, from libjpeg-turbo, which wasn't found.": (
        "Τα JPEG χωρίς απώλειες χρειάζονται το jpegtran, από το libjpeg-turbo, που δεν βρέθηκε."
    ),
    "No usable graphics card of that kind was found. Choose Automatic or CPU.": (
        "Δεν βρέθηκε κάρτα γραφικών αυτού του είδους που να μπορεί να χρησιμοποιηθεί. Επιλέξτε «Αυτόματα» ή «Επεξεργαστής»."
    ),
    "AV1 needs an NVIDIA RTX 40 GPU. Set the encoder to Automatic, or choose H.265.": (
        "Το AV1 θέλει GPU NVIDIA RTX 40. Ορίστε τον κωδικοποιητή σε «Αυτόματα», ή επιλέξτε H.265."
    ),
    "Lossless JPEGs need jpegtran, which this copy of the app doesn't have. Choose JPEG or AVIF.": (
        "Τα JPEG χωρίς απώλειες χρειάζονται το jpegtran, που δεν έχει αυτό το αντίγραφο της εφαρμογής. Επιλέξτε JPEG ή AVIF."
    ),
    # ---- adding files
    "Found {files}.": ("Βρέθηκε {files}.", "Βρέθηκαν {files}."),
    "{files} is no longer there, so it left the queue.": (
        "{files} δεν υπάρχει πια, οπότε βγήκε από την ουρά.",
        "{files} δεν υπάρχουν πια, οπότε βγήκαν από την ουρά.",
    ),
    "Choose “Videos and photos” under Compress, in the settings, to add them to the queue.": (
        "Επιλέξτε «Βίντεο και φωτογραφίες» στη «Συμπίεση», στις ρυθμίσεις, για να μπουν στην ουρά."
    ),
    "Those files are already in the queue.": "Αυτά τα αρχεία είναι ήδη στην ουρά.",
    "Supported: {formats}": "Υποστηρίζονται: {formats}",
    "Videos ({patterns})": "Βίντεο ({patterns})",
    "Photos ({patterns})": "Φωτογραφίες ({patterns})",
    "Videos and photos ({patterns})": "Βίντεο και φωτογραφίες ({patterns})",
    "All files (*)": "Όλα τα αρχεία (*)",
    "Save compressed files in": "Αποθήκευση συμπιεσμένων αρχείων σε",
    "Play compressed video": "Αναπαραγωγή συμπιεσμένου βίντεο",
    "Open compressed photo": "Άνοιγμα συμπιεσμένης φωτογραφίας",
    "Show compressed video in folder": "Εμφάνιση συμπιεσμένου βίντεο στον φάκελο",
    "Show compressed photo in folder": "Εμφάνιση συμπιεσμένης φωτογραφίας στον φάκελο",
    "Play original": "Αναπαραγωγή πρωτοτύπου",
    "Open original": "Άνοιγμα πρωτοτύπου",
    "Show original in folder": "Εμφάνιση πρωτοτύπου στον φάκελο",
    "Copy error details": "Αντιγραφή λεπτομερειών σφάλματος",
    "Remove from queue": "Αφαίρεση από την ουρά",
    # ---- replacing originals
    "Replace {files} with compressed versions?": (
        "Να αντικατασταθεί {files} από συμπιεσμένη έκδοση;",
        "Να αντικατασταθούν {files} από συμπιεσμένες εκδόσεις;",
    ),
    "The originals go to the {trash}, so you can get them back until you empty it.": (
        "Τα πρωτότυπα πηγαίνουν στον {trash}, ώστε να τα πάρετε πίσω μέχρι να τον αδειάσετε."
    ),
    "The originals are deleted for good: you can't get them back. To keep them in the "
    "{trash} instead, tick “{setting}”.": (
        "Τα πρωτότυπα διαγράφονται οριστικά: δεν μπορείτε να τα πάρετε πίσω. Για να μείνουν στον "
        "{trash}, επιλέξτε «{setting}»."
    ),
    "Videos are compressed at “{quality}” quality, as {codec} {format}.": (
        "Τα βίντεο συμπιέζονται με ποιότητα «{quality}», ως {codec} {format}."
    ),
    "Photos are made smaller without changing a pixel.": "Οι φωτογραφίες μικραίνουν χωρίς να αλλάξει ούτε ένα pixel.",
    "JPEG photos become AVIF at “{quality}” quality, so photo.jpg becomes photo.avif.": (
        "Οι φωτογραφίες JPEG γίνονται AVIF με ποιότητα «{quality}», οπότε το photo.jpg γίνεται photo.avif."
    ),
    "JPEG photos are compressed at “{quality}” quality.": "Οι φωτογραφίες JPEG συμπιέζονται με ποιότητα «{quality}».",
    "Each compressed version is checked before it takes its original's place, and keeps its name and dates. "
    "Originals that wouldn't get at least {saving} smaller ({lossless} when nothing is lost) stay as they are.": (
        "Κάθε συμπιεσμένη έκδοση ελέγχεται πριν πάρει τη θέση του πρωτοτύπου της, και κρατά το όνομα και τις ημερομηνίες του. "
        "Τα πρωτότυπα που δεν θα μίκραιναν τουλάχιστον {saving} ({lossless} χωρίς απώλειες) μένουν ως έχουν."
    ),
    "Replace originals": "Αντικατάσταση πρωτοτύπων",
    # ---- compressing
    "The original isn't there anymore": "Το πρωτότυπο δεν υπάρχει πια",
    "{path} was moved, renamed or deleted after it was added.": (
        "Το {path} μετακινήθηκε, μετονομάστηκε ή διαγράφηκε αφού προστέθηκε."
    ),
    "{name} already exists": "Το {name} υπάρχει ήδη",
    "There's already a different file named {name} here, so this video was left alone.": (
        "Υπάρχει ήδη εδώ ένα άλλο αρχείο με το όνομα {name}, οπότε αυτό το βίντεο έμεινε ως είχε."
    ),
    "There's already a different file named {name} here, so this photo was left alone.": (
        "Υπάρχει ήδη εδώ ένα άλλο αρχείο με το όνομα {name}, οπότε αυτή η φωτογραφία έμεινε ως είχε."
    ),
    "Output already exists": "Το αντίγραφο υπάρχει ήδη",
    "Can't create the output folder": "Ο φάκελος εξόδου δεν δημιουργείται",
    "On {encoder}: the GPU couldn't encode this video": "Σε {encoder}: η GPU δεν μπόρεσε να κωδικοποιήσει αυτό το βίντεο",
    "GPU couldn't encode this video; CPU is next": "Η GPU δεν μπόρεσε να το κωδικοποιήσει· σειρά έχει ο επεξεργαστής",
    "ffmpeg stopped with exit code {code}": "Το ffmpeg σταμάτησε με κωδικό εξόδου {code}",
    "Compressing {position} of {total}:  {name}": "Συμπίεση {position} από {total}:  {name}",
    "Photo · {format}": "Φωτογραφία · {format}",
    "{speed}× real time": "{speed}× πραγματικός χρόνος",
    "Paused at {position} of {total}:  {name}": "Παύση στο {position} από {total}:  {name}",
    "Press Resume to go on from where it is.": "Πατήστε «Συνέχεια» για να συνεχίσει από εκεί που είναι.",
    "The photo is being finished first.": "Η φωτογραφία ολοκληρώνεται πρώτα.",
    "Paused, with {done} of {total} done.": "Σε παύση, με {done} από {total} έτοιμα.",
    "Press Resume to go on with the next file.": "Πατήστε «Συνέχεια» για να προχωρήσετε στο επόμενο αρχείο.",
    # The window's title.
    "Paused · {percent}  ·  {app}": "Παύση · {percent}  ·  {app}",
    # In the queue's Status column.
    "Paused · {percent}": "Παύση · {percent}",
    "Paused": "Σε παύση",
    # ---- when a batch ends
    "Stopped.": "Διακόπηκε.",
    "The unfinished file was deleted. Press Start to continue with the rest.": (
        "Το ημιτελές αρχείο διαγράφηκε. Πατήστε «Έναρξη» για να συνεχίσετε με τα υπόλοιπα."
    ),
    "Done: {files} replaced by smaller versions, {size} saved ({percent} smaller)": (
        "Τέλος: αντικαταστάθηκε {files} από μικρότερη έκδοση, εξοικονομήθηκαν {size} ({percent} λιγότερος χώρος)",
        "Τέλος: αντικαταστάθηκαν {files} από μικρότερες εκδόσεις, εξοικονομήθηκαν {size} ({percent} λιγότερος χώρος)",
    ),
    "Done: {files} compressed, {size} saved ({percent} smaller)": (
        "Τέλος: συμπιέστηκε {files}, εξοικονομήθηκαν {size} ({percent} λιγότερος χώρος)",
        "Τέλος: συμπιέστηκαν {files}, εξοικονομήθηκαν {size} ({percent} λιγότερος χώρος)",
    ),
    "Done: {files} replaced by smaller versions": (
        "Τέλος: αντικαταστάθηκε {files} από μικρότερη έκδοση",
        "Τέλος: αντικαταστάθηκαν {files} από μικρότερες εκδόσεις",
    ),
    "Done: {files} compressed": ("Τέλος: συμπιέστηκε {files}", "Τέλος: συμπιέστηκαν {files}"),
    "Took {time}": "Διήρκεσε {time}",
    "Empty the {trash} to free the space": "Αδειάστε τον {trash} για να ελευθερωθεί ο χώρος",
    "Compression failed.": "Η συμπίεση απέτυχε.",
    "Nothing replaced: compressing wouldn't have saved enough space.": (
        "Δεν αντικαταστάθηκε τίποτα: η συμπίεση δεν θα εξοικονομούσε αρκετό χώρο."
    ),
    "Nothing to do: every file was done before.": "Τίποτα να γίνει: όλα τα αρχεία έχουν ήδη γίνει.",
    "Untick “Skip files done before” to compress them anyway.": (
        "Αποεπιλέξτε το «Παράλειψη όσων έχουν ήδη γίνει» για να συμπιεστούν παρ' όλα αυτά."
    ),
    "Nothing to do: every video is already in H.265 or AV1.": "Τίποτα να γίνει: όλα τα βίντεο είναι ήδη σε H.265 ή AV1.",
    "Untick “Skip videos already in H.265 or AV1” to compress them anyway.": (
        "Αποεπιλέξτε το «Παράλειψη βίντεο ήδη σε H.265 ή AV1» για να συμπιεστούν παρ' όλα αυτά."
    ),
    "Nothing to do: every photo holds more than the picture, which compressing would lose.": (
        "Τίποτα να γίνει: κάθε φωτογραφία περιέχει κάτι παραπάνω από την εικόνα, που θα χανόταν με τη συμπίεση."
    ),
    "Nothing to do: every output already exists.": "Τίποτα να γίνει: όλα τα αντίγραφα υπάρχουν ήδη.",
    "Tick “Replace outputs that already exist” to redo them.": (
        "Επιλέξτε «Αντικατάσταση υπαρχόντων αντιγράφων» για να γίνουν ξανά."
    ),
    "Nothing to do.": "Τίποτα να γίνει.",
    "{n} failed (hover over it to see why)": (
        "{n} αρχείο απέτυχε (περάστε το ποντίκι από πάνω του για να δείτε γιατί)",
        "{n} αρχεία απέτυχαν (περάστε το ποντίκι από πάνω τους για να δείτε γιατί)",
    ),
    "{n} kept, as compressing saved too little": (
        "{n} αρχείο έμεινε ως είχε, καθώς η συμπίεση κέρδιζε πολύ λίγο",
        "{n} αρχεία έμειναν ως είχαν, καθώς η συμπίεση κέρδιζε πολύ λίγο",
    ),
    "{n} skipped, as done before": (
        "{n} αρχείο παραλείφθηκε, καθώς έχει ήδη γίνει",
        "{n} αρχεία παραλείφθηκαν, καθώς έχουν ήδη γίνει",
    ),
    "{n} skipped, as already in H.265 or AV1": (
        "{n} αρχείο παραλείφθηκε, καθώς είναι ήδη σε H.265 ή AV1",
        "{n} αρχεία παραλείφθηκαν, καθώς είναι ήδη σε H.265 ή AV1",
    ),
    "{n} skipped, as they hold more than a photo": (
        "{n} αρχείο παραλείφθηκε, καθώς περιέχει κάτι παραπάνω από φωτογραφία",
        "{n} αρχεία παραλείφθηκαν, καθώς περιέχουν κάτι παραπάνω από φωτογραφία",
    ),
    "{n} skipped, as the photo format can't hold them": (
        "{n} αρχείο παραλείφθηκε, καθώς η μορφή φωτογραφιών δεν μπορεί να το αποθηκεύσει",
        "{n} αρχεία παραλείφθηκαν, καθώς η μορφή φωτογραφιών δεν μπορεί να τα αποθηκεύσει",
    ),
    "{n} skipped, as the output already exists": (
        "{n} αρχείο παραλείφθηκε, καθώς το αντίγραφο υπάρχει ήδη",
        "{n} αρχεία παραλείφθηκαν, καθώς τα αντίγραφα υπάρχουν ήδη",
    ),
    # ---- what Start does
    "Stop compressing (Ctrl+Enter). The unfinished file is deleted.": (
        "Διακοπή της συμπίεσης (Ctrl+Enter). Το ημιτελές αρχείο διαγράφεται."
    ),
    "Compress every waiting file, and the finished ones the settings you changed affect (Ctrl+Enter).": (
        "Συμπίεση κάθε αρχείου σε αναμονή, και των ολοκληρωμένων που επηρεάζουν οι ρυθμίσεις που αλλάξατε (Ctrl+Enter)."
    ),
    "Compress every waiting file (Ctrl+Enter).": "Συμπίεση κάθε αρχείου σε αναμονή (Ctrl+Enter).",
    "Everything in the queue is finished.": "Όλα στην ουρά έχουν ολοκληρωθεί.",
    "Open {folder}": "Άνοιγμα του {folder}",
    "{files} found so far. You can press Start already: the rest join the queue as they're found.": (
        "Βρέθηκε {files} μέχρι στιγμής. Μπορείτε να πατήσετε ήδη «Έναρξη»: τα υπόλοιπα μπαίνουν στην ουρά καθώς βρίσκονται.",
        "Βρέθηκαν {files} μέχρι στιγμής. Μπορείτε να πατήσετε ήδη «Έναρξη»: τα υπόλοιπα μπαίνουν στην ουρά καθώς βρίσκονται.",
    ),
    "Choose “Videos and photos” under Compress to see the {n} file it has.": (
        "Η ουρά έχει {n} αρχείο: επιλέξτε «Βίντεο και φωτογραφίες» στη «Συμπίεση» για να το δείτε.",
        "Η ουρά έχει {n} αρχεία: επιλέξτε «Βίντεο και φωτογραφίες» στη «Συμπίεση» για να τα δείτε.",
    ),
    "Drag them onto this window, or use Add files.": "Σύρετέ τα σε αυτό το παράθυρο, ή πατήστε «Προσθήκη αρχείων».",
    "{files} to compress again, {size} in total.": "Για νέα συμπίεση: {files}, {size} συνολικά.",
    "The settings you changed affect them. Press Start when you're ready.": (
        "Οι ρυθμίσεις που αλλάξατε τα επηρεάζουν. Πατήστε «Έναρξη» όταν θέλετε."
    ),
    "{files} ready, {size} in total.": "Προς συμπίεση: {files}, {size} συνολικά.",
    "{n} of them finished before, and the settings you changed affect them. Press Start when you're ready.": (
        "{n} από αυτά είχε ολοκληρωθεί, και οι ρυθμίσεις που αλλάξατε το επηρεάζουν. Πατήστε «Έναρξη» όταν θέλετε.",
        "{n} από αυτά είχαν ολοκληρωθεί, και οι ρυθμίσεις που αλλάξατε τα επηρεάζουν. Πατήστε «Έναρξη» όταν θέλετε.",
    ),
    "Press Start when you're ready.": "Πατήστε «Έναρξη» όταν θέλετε.",
    "Tick “Replace outputs that already exist” to compress {files} again with these settings.": (
        "Επιλέξτε «Αντικατάσταση υπαρχόντων αντιγράφων» για να συμπιεστεί ξανά {files} με αυτές τις ρυθμίσεις.",
        "Επιλέξτε «Αντικατάσταση υπαρχόντων αντιγράφων» για να συμπιεστούν ξανά {files} με αυτές τις ρυθμίσεις.",
    ),
    # ---- once the queue is finished
    "The queue is finished. The computer goes to sleep in {n} second.": (
        "Η ουρά τελείωσε. Ο υπολογιστής μπαίνει σε αναστολή λειτουργίας σε {n} δευτερόλεπτο.",
        "Η ουρά τελείωσε. Ο υπολογιστής μπαίνει σε αναστολή λειτουργίας σε {n} δευτερόλεπτα.",
    ),
    "The queue is finished. The computer shuts down in {n} second.": (
        "Η ουρά τελείωσε. Ο υπολογιστής τερματίζεται σε {n} δευτερόλεπτο.",
        "Η ουρά τελείωσε. Ο υπολογιστής τερματίζεται σε {n} δευτερόλεπτα.",
    ),
    "Sleep now": "Αναστολή τώρα",
    "Shut down now": "Τερματισμός τώρα",
    "The computer couldn't be put to sleep:\n\n{error}": "Ο υπολογιστής δεν μπόρεσε να μπει σε αναστολή λειτουργίας:\n\n{error}",
    "The computer couldn't be shut down:\n\n{error}": "Ο υπολογιστής δεν μπόρεσε να τερματιστεί:\n\n{error}",
    # ---- the estimate
    "Estimating: trying the settings on a few of the files, {done} of {total}…": (
        "Εκτίμηση: δοκιμή των ρυθμίσεων σε λίγα από τα αρχεία, {done} από {total}…"
    ),
    # {time} isn't last, as it can end in a full stop: "5 δευτ."
    "Estimate: about {size} saved ({percent} smaller), in about {time}.": (
        "Εκτίμηση: περίπου {time}, με εξοικονόμηση περίπου {size} ({percent} λιγότερος χώρος)."
    ),
    "Estimate: hardly any space saved, in about {time}.": "Εκτίμηση: περίπου {time}, σχεδόν χωρίς εξοικονόμηση χώρου.",
    # ---- the preview
    "Preview with these settings…": "Προεπισκόπηση με αυτές τις ρυθμίσεις…",
    "Compress part of it with the settings as they are, and compare it with the original.": (
        "Συμπίεση ενός μέρους του με τις τρέχουσες ρυθμίσεις, και σύγκριση με το πρωτότυπο."
    ),
    "Preview: {name}": "Προεπισκόπηση: {name}",
    "Frame {number}": "Καρέ {number}",
    "Actual size": "Πραγματικό μέγεθος",
    "Show a pixel of the picture as a pixel of the screen, to see the finest detail.": (
        "Κάθε pixel της εικόνας ως ένα pixel της οθόνης, για να φαίνεται και η πιο μικρή λεπτομέρεια."
    ),
    "Play compressed part": "Αναπαραγωγή συμπιεσμένου μέρους",
    "The part that was compressed, in your video player. Its sound is compressed as Start would.": (
        "Το μέρος που συμπιέστηκε, στο πρόγραμμα αναπαραγωγής σας. Ο ήχος του είναι συμπιεσμένος όπως με την «Έναρξη»."
    ),
    "Compressing {seconds} seconds of the video with the settings as they are…": (
        "Συμπίεση {seconds} δευτερολέπτων του βίντεο με τις τρέχουσες ρυθμίσεις…"
    ),
    "Compressing the photo with the settings as they are…": "Συμπίεση της φωτογραφίας με τις τρέχουσες ρυθμίσεις…",
    "Finding the same frames in the original and the compressed part…": (
        "Εύρεση των ίδιων καρέ στο πρωτότυπο και στο συμπιεσμένο μέρος…"
    ),
    "The preview couldn't be made.": "Η προεπισκόπηση δεν μπόρεσε να γίνει.",
    "The frames to compare couldn't be read.": "Τα καρέ για σύγκριση δεν μπόρεσαν να διαβαστούν.",
    "Original · {size}": "Πρωτότυπο · {size}",
    "Compressed · {size} ({change})": "Συμπιεσμένο · {size} ({change})",
    "{seconds} seconds from {start} on, compressed on {encoder}. The whole video would come to "
    "about {size}, against {original} now.": (
        "{seconds} δευτερόλεπτα από το {start} και μετά, συμπιεσμένα με {encoder}. Ολόκληρο το βίντεο θα έβγαινε "
        "περίπου {size}, έναντι {original} τώρα."
    ),
    # A photo's.
    "Compressed as {format}.": "Συμπιεσμένη ως {format}.",
    "Drag the line to compare the two. Nothing is saved: Start compresses for real.": (
        "Σύρετε τη γραμμή για να τα συγκρίνετε. Τίποτα δεν αποθηκεύεται: η «Έναρξη» συμπιέζει στ' αλήθεια."
    ),
    "Start skips this video, as it's already in {codec}. This is what it would be like anyway.": (
        "Η «Έναρξη» παραλείπει αυτό το βίντεο, καθώς είναι ήδη σε {codec}. Να πώς θα ήταν πάντως."
    ),
    "Replacing would keep this original: compressing it wouldn't save enough space.": (
        "Με την αντικατάσταση, αυτό το πρωτότυπο θα έμενε: η συμπίεσή του δεν θα εξοικονομούσε αρκετό χώρο."
    ),
    # ---- closing
    "A video is still being compressed.\n\nStop it, and restart with version {version}? The unfinished file will be deleted.": (
        "Ένα βίντεο συμπιέζεται ακόμη.\n\nΝα σταματήσει, και να γίνει επανεκκίνηση με την έκδοση {version}; "
        "Το ημιτελές αρχείο θα διαγραφεί."
    ),
    "A photo is still being compressed.\n\nStop it, and restart with version {version}? The unfinished file will be deleted.": (
        "Μια φωτογραφία συμπιέζεται ακόμη.\n\nΝα σταματήσει, και να γίνει επανεκκίνηση με την έκδοση {version}; "
        "Το ημιτελές αρχείο θα διαγραφεί."
    ),
    "A file is still being compressed.\n\nStop it, and restart with version {version}? The unfinished file will be deleted.": (
        "Ένα αρχείο συμπιέζεται ακόμη.\n\nΝα σταματήσει, και να γίνει επανεκκίνηση με την έκδοση {version}; "
        "Το ημιτελές αρχείο θα διαγραφεί."
    ),
    "A video is still being compressed.\n\nStop and quit? The unfinished file will be deleted.": (
        "Ένα βίντεο συμπιέζεται ακόμη.\n\nΔιακοπή και έξοδος; Το ημιτελές αρχείο θα διαγραφεί."
    ),
    "A photo is still being compressed.\n\nStop and quit? The unfinished file will be deleted.": (
        "Μια φωτογραφία συμπιέζεται ακόμη.\n\nΔιακοπή και έξοδος; Το ημιτελές αρχείο θα διαγραφεί."
    ),
    "A file is still being compressed.\n\nStop and quit? The unfinished file will be deleted.": (
        "Ένα αρχείο συμπιέζεται ακόμη.\n\nΔιακοπή και έξοδος; Το ημιτελές αρχείο θα διαγραφεί."
    ),
    "Something went wrong:\n\n{error}": "Κάτι πήγε στραβά:\n\n{error}",
    "FFmpeg could not be found.\n\nInstall FFmpeg, or run:  pip install imageio-ffmpeg": (
        "Το FFmpeg δεν βρέθηκε.\n\nΕγκαταστήστε το FFmpeg, ή εκτελέστε:  pip install imageio-ffmpeg"
    ),
    # ---- video_files: putting compressed files in place
    "Recycle Bin": "Κάδο Ανακύκλωσης",
    "Trash": "Κάδο απορριμμάτων",
    "Couldn't find any video in the compressed file.": "Δεν βρέθηκε βίντεο στο συμπιεσμένο αρχείο.",
    "Couldn't read how long the original is, so there's no telling whether the compressed video is complete.": (
        "Η διάρκεια του πρωτοτύπου δεν διαβάστηκε, οπότε δεν μπορεί να ελεγχθεί αν το συμπιεσμένο βίντεο είναι πλήρες."
    ),
    "Couldn't read how long the compressed video is.": "Η διάρκεια του συμπιεσμένου βίντεο δεν διαβάστηκε.",
    "The compressed video is {copy} seconds long, but the original is {original} seconds.": (
        "Το συμπιεσμένο βίντεο διαρκεί {copy} δευτερόλεπτα, αλλά το πρωτότυπο {original}."
    ),
    "The compressed video is {copy}, but the original is {original}.": (
        "Το συμπιεσμένο βίντεο είναι {copy}, αλλά το πρωτότυπο είναι {original}."
    ),
    "Couldn't save the compressed video": "Το συμπιεσμένο βίντεο δεν αποθηκεύτηκε",
    "Couldn't save the compressed photo": "Η συμπιεσμένη φωτογραφία δεν αποθηκεύτηκε",
    "Couldn't read the files": "Τα αρχεία δεν διαβάστηκαν",
    "Didn't check out; original kept": "Απέτυχε ο έλεγχος· έμεινε το πρωτότυπο",
    "{problem} The original was kept.": "{problem} Το πρωτότυπο κρατήθηκε.",
    "Would save only {saving}": "Θα κέρδιζε μόνο {saving}",
    "Wasn't any smaller": "Δεν ήταν καθόλου μικρότερο",
    "Compressing saved less than {saving}, so the original was kept as it was.": (
        "Η συμπίεση κέρδισε λιγότερο από {saving}, οπότε το πρωτότυπο έμεινε ως είχε."
    ),
    "There's already a different file named {name} here, so the original was kept.": (
        "Υπάρχει ήδη εδώ ένα άλλο αρχείο με το όνομα {name}, οπότε το πρωτότυπο κρατήθηκε."
    ),
    "The original is in the {trash}.": "Το πρωτότυπο είναι στον {trash}.",
    "Couldn't move the original to the {trash}": "Το πρωτότυπο δεν μετακινήθηκε στον {trash}",
    "The original was kept.": "Το πρωτότυπο κρατήθηκε.",
    "The original was deleted, as it couldn't go to the {trash}.": (
        "Το πρωτότυπο διαγράφηκε, καθώς δεν μπορούσε να πάει στον {trash}."
    ),
    "Couldn't rename the compressed video": "Το συμπιεσμένο βίντεο δεν μετονομάστηκε",
    "{note} The compressed video is still at {path}.": "{note} Το συμπιεσμένο βίντεο είναι ακόμη στο {path}.",
    "Couldn't rename the compressed photo": "Η συμπιεσμένη φωτογραφία δεν μετονομάστηκε",
    "{note} The compressed photo is still at {path}.": "{note} Η συμπιεσμένη φωτογραφία είναι ακόμη στο {path}.",
    "Couldn't replace the original": "Το πρωτότυπο δεν αντικαταστάθηκε",
    "Is it open in another program?": "Μήπως είναι ανοιχτό σε άλλο πρόγραμμα;",
    "The original was deleted.": "Το πρωτότυπο διαγράφηκε.",
    "Couldn't delete the original": "Το πρωτότυπο δεν διαγράφηκε",
    "Is it open in another program, or read-only? The original was kept.": (
        "Μήπως είναι ανοιχτό σε άλλο πρόγραμμα, ή μόνο για ανάγνωση; Το πρωτότυπο κρατήθηκε."
    ),
    "The original, {name}, was deleted.": "Το πρωτότυπο, {name}, διαγράφηκε.",
    "The original isn't there anymore, so the compressed video was left at {path}.": (
        "Το πρωτότυπο δεν υπάρχει πια, οπότε το συμπιεσμένο βίντεο έμεινε στο {path}."
    ),
    "The original isn't there anymore, so the compressed photo was left at {path}.": (
        "Το πρωτότυπο δεν υπάρχει πια, οπότε η συμπιεσμένη φωτογραφία έμεινε στο {path}."
    ),
    # ---- photo_files
    "This isn't a JPEG file, whatever its name says.": "Αυτό δεν είναι αρχείο JPEG, ό,τι κι αν λέει το όνομά του.",
    "The JPEG file is damaged.": "Το αρχείο JPEG είναι κατεστραμμένο.",
    "The JPEG file ends before its image.": "Το αρχείο JPEG τελειώνει πριν από την εικόνα του.",
    "Holds more than a photo": "Περιέχει κάτι παραπάνω",
    "After the picture, this file carries something more, such as a motion photo's video, an HDR "
    "version or a depth map, which compressing would lose. It was left as it is.": (
        "Μετά την εικόνα, αυτό το αρχείο περιέχει κάτι παραπάνω, όπως το βίντεο μιας κινούμενης φωτογραφίας, μια έκδοση HDR "
        "ή έναν χάρτη βάθους, που θα χανόταν με τη συμπίεση. Έμεινε ως είχε."
    ),
    "CMYK photo: choose JPEG": "Φωτογραφία CMYK: επιλέξτε JPEG",
    "This photo is in CMYK colors, made for printing, which AVIF can't keep. "
    "Choose JPEG as the photo format to compress it.": (
        "Αυτή η φωτογραφία έχει χρώματα CMYK, για εκτύπωση, που το AVIF δεν μπορεί να κρατήσει. "
        "Επιλέξτε JPEG ως μορφή φωτογραφιών για να συμπιεστεί."
    ),
    "The compressed photo couldn't be checked: {error}": "Η συμπιεσμένη φωτογραφία δεν ελέγχθηκε: {error}",
    "The compressed photo doesn't have exactly the same pixels as the original, so it wasn't kept.": (
        "Η συμπιεσμένη φωτογραφία δεν έχει ακριβώς τα ίδια pixel με το πρωτότυπο, οπότε δεν κρατήθηκε."
    ),
    "The AVIF is {avif}, but the photo is {photo}.": "Το AVIF είναι {avif}, αλλά η φωτογραφία είναι {photo}.",
    "Could not start jpegtran: {error}": "Το jpegtran δεν ξεκίνησε: {error}",
    "jpegtran stopped with exit code {code}": "Το jpegtran σταμάτησε με κωδικό εξόδου {code}",
    "This isn't a PNG file, whatever its name says.": "Αυτό δεν είναι αρχείο PNG, ό,τι κι αν λέει το όνομά του.",
    "The PNG file is damaged.": "Το αρχείο PNG είναι κατεστραμμένο.",
    "The PNG file is cut short.": "Το αρχείο PNG είναι κομμένο.",
    "The PNG file is damaged: {error}": "Το αρχείο PNG είναι κατεστραμμένο: {error}",
    "The photo is too big to open: {error}": "Η φωτογραφία είναι πολύ μεγάλη για να ανοίξει: {error}",
    "Couldn't compress the photo: {error}": "Η φωτογραφία δεν συμπιέστηκε: {error}",
    "Lossless JPEG needs jpegtran, which this copy of the app doesn't have.": (
        "Το JPEG χωρίς απώλειες χρειάζεται το jpegtran, που δεν έχει αυτό το αντίγραφο της εφαρμογής."
    ),
    # ---- encode_job, update_check, update_install
    "Could not start ffmpeg: {error}": "Το ffmpeg δεν ξεκίνησε: {error}",
    "GitHub's answer wasn't a release.": "Η απάντηση του GitHub δεν ήταν έκδοση.",
    "GitHub's latest release, {tag}, isn't a version number.": "Η τελευταία έκδοση στο GitHub, {tag}, δεν είναι αριθμός έκδοσης.",
    "Couldn't download it: {error}": "Η λήψη απέτυχε: {error}",
    "GitHub's {file} for version {version} is too big.": "Το {file} της έκδοσης {version} στο GitHub είναι πολύ μεγάλο.",
    "This copy can't check signatures, as the cryptography package is missing.": (
        "Αυτό το αντίγραφο δεν μπορεί να ελέγξει υπογραφές, καθώς λείπει το πακέτο cryptography."
    ),
    "Version {version}'s signature doesn't match, so it may not come from Premo's own releases. "
    "Nothing was installed.": (
        "Η υπογραφή της έκδοσης {version} δεν ταιριάζει, οπότε ίσως δεν προέρχεται από τις εκδόσεις του ίδιου του "
        "Premo. Δεν εγκαταστάθηκε τίποτα."
    ),
    "Version {version} has no {file} to install.": "Η έκδοση {version} δεν έχει {file} για εγκατάσταση.",
    "Couldn't save it in {folder}: {error}": "Δεν αποθηκεύτηκε στο {folder}: {error}",
    "The download doesn't match its checksum: it may be damaged. Nothing was installed.": (
        "Η λήψη δεν ταιριάζει με το άθροισμα ελέγχου της: ίσως είναι κατεστραμμένη. Δεν εγκαταστάθηκε τίποτα."
    ),
}

# Qt's own words, by (context, English), for the language Qt doesn't translate itself into:
# the standard buttons of message boxes, and the right-click menus of text fields.
QT_TRANSLATIONS = {
    ("QPlatformTheme", "OK"): "OK",
    ("QPlatformTheme", "Cancel"): "Άκυρο",
    ("QPlatformTheme", "&Yes"): "&Ναι",
    ("QPlatformTheme", "&No"): "Ό&χι",
    ("QPlatformTheme", "Close"): "Κλείσιμο",
    ("QMessageBox", "Show Details..."): "Εμφάνιση λεπτομερειών...",
    ("QMessageBox", "Hide Details..."): "Απόκρυψη λεπτομερειών...",
    ("QLineEdit", "&Undo"): "&Αναίρεση",
    ("QLineEdit", "&Redo"): "Ε&πανάληψη",
    ("QLineEdit", "Cu&t"): "Αποκο&πή",
    ("QLineEdit", "&Copy"): "Αντι&γραφή",
    ("QLineEdit", "&Paste"): "Επι&κόλληση",
    ("QLineEdit", "Delete"): "Διαγραφή",
    ("QLineEdit", "Select All"): "Επιλογή όλων",
    ("QWidgetTextControl", "&Copy"): "Αντι&γραφή",
    ("QWidgetTextControl", "Copy &Link Location"): "Αντιγραφή διεύθυνσης &συνδέσμου",
    ("QWidgetTextControl", "Select All"): "Επιλογή όλων",
}
