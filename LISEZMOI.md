# OS Helper

[🇫🇷](https://github.com/warith-harchaoui/os-helper/blob/main/LISEZMOI.md) · [🇬🇧](https://github.com/warith-harchaoui/os-helper/blob/main/README.md)

[![CI](https://github.com/warith-harchaoui/os-helper/actions/workflows/ci.yml/badge.svg)](https://github.com/warith-harchaoui/os-helper/actions/workflows/ci.yml) [![License: BSD-3-Clause](https://img.shields.io/badge/License-BSD%203--Clause-blue.svg)](https://github.com/warith-harchaoui/os-helper/blob/main/LICENSE) [![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](#) [![Local-first](https://img.shields.io/badge/privacy-local--first-2f6f5e.svg)](#la-promesse)

`OS Helper` fait partie d'une collection de bibliothèques appelée `AI Helpers`, développée pour bâtir des applications d'intelligence artificielle.

[🌍 AI Helpers](https://deraison.ai/ai-helpers)

[![logo](https://raw.githubusercontent.com/warith-harchaoui/os-helper/main/assets/logo.png)](https://deraison.ai/ai-helpers)

OS Helper est une bibliothèque Python qui fournit des fonctions utilitaires pour travailler avec différents systèmes d'exploitation. Elle propose un ensemble d'outils pour simplifier les opérations système courantes, la manipulation de fichiers et les tâches spécifiques à chaque OS.

## La promesse

os-helper fait partie d'une suite « local-first », soucieuse de
souveraineté. Plutôt que d'en faire un argument marketing, voici la
réalité honnête, cas par cas :

1. **Garanti local.** os-helper est une boîte à outils purement locale
   (système de fichiers / utilitaires). Rien n'est envoyé, aucune
   télémétrie, aucun compte. L'IHM optionnelle Tree Radar lit votre disque
   et affiche la treemap localement dans votre navigateur (le serveur
   n'écoute que sur `127.0.0.1`) : vos chemins, tailles et empreintes de
   contenu ne quittent jamais la machine.

2. **Impossible d'être local : les réserves.** Deux fonctions font du HTTP
   sortant *par conception*, car récupérer quelque chose est justement leur
   raison d'être : `download_file()` (elle télécharge l'URL que vous lui
   donnez) et les vérifications d'URL (`is_working_url()` / `check_url`).
   `get_user_ip()` interroge aussi, volontairement, un service public. Ce
   sont les seuls accès réseau de la bibliothèque ; vous ne les déclenchez
   qu'en les appelant explicitement. La page Tree Radar n'en fait aucun non
   plus : son script de graphiques (D3) est livré dans le paquet puis servi
   par l'app locale, si bien que la treemap se dessine hors ligne.

3. **Votre décision.** Rien ici ne force le cloud. `temporary_remote_file()`
   peut déposer vers S3/GCS/SFTP, mais seulement si *vous* le branchez sur
   un distant. Si vous construisez du comportement réseau au-dessus
   d'os-helper, c'est votre choix, jamais un défaut.

## Documentation

[💻 Documentation](https://deraison.ai/ai-helpers/docs/os-helper-doc/)

[🗺️ Paysage](https://github.com/warith-harchaoui/os-helper/blob/main/PAYSAGE.md)

[📋 Exemples](https://github.com/warith-harchaoui/os-helper/blob/main/EXEMPLES.md)

[🔐 Gestion des Credentials](https://github.com/warith-harchaoui/os-helper/blob/main/GESTION_DES_CREDENTIALS.md)

## Fonctionnalités

Chaque fonction est un enrobage fin, bien typé et bien documenté : sans
dépendance système lourde, en Python pur sur macOS / Linux / Windows.

- **Détection de l'OS** : `windows()`, `linux()`, `macos()`, `unix()`, plus
  `platform_name()` (`darwin` / `linux` / `windows`).
- **Inspection matérielle** : `hardware_info()` (instantané en un appel) et ses
  briques : `cpu_count_logical()`, `cpu_count_physical()`, `cpu_model()`,
  `ram_gb()`, `gpu_vendor()` (`apple`/`nvidia`/`amd`/`intel`/`cpu`), `gpus()`
  (nom + VRAM par GPU discret), `apple_silicon()` (l'architecture, tout de
  suite), `apple_chip_name()` / `apple_unified_memory_gb()` pour la mémoire
  unifiée Apple Silicon. Des
  chiffres en direct aussi : `cpu_percent()`, `available_ram_gb()`,
  `disk_usage_gb()`, `gpu_utilization_percent()` (Apple via IOKit, sans
  `sudo`/`powermetrics` ; NVIDIA via `nvidia-smi` ; AMD via `rocm-smi`).
- **Exécution de commandes et processus** : `system()` (`subprocess` sans shell,
  stdout/stderr capturés, vérifications optionnelles du code de sortie et de la
  sortie attendue), `openfile()` (ouvre avec l'application par défaut de l'OS),
  `getpid()`, `get_nb_workers()` (convention `n_jobs` de scikit-learn,
  surchargeable via `NB_WORKERS`). `system()` prend une liste d'arguments, une
  chaîne entre guillemets ou un gabarit rempli par `values=`
  (`system("ffmpeg -i {src} {dst}", values={...})`). Apostrophes, guillemets,
  barres obliques inverses, accents et espaces arrivent au programme tels
  quels : aucun shell ne tourne, donc `|`, `$VAR` ou `; rm` restent du texte.
  `split_command()` et `command_line()` découpent et citent une ligne de
  commande selon les règles de la plateforme (celles de POSIX ou celles du runtime C
  de Windows), chacune l'inverse de l'autre.
- **Processus et verrous** : `processes_matching()` (le `pgrep -f` de tous les
  systèmes), `lower_priority()` (nice 10 sous POSIX, la classe inférieure à la normale
  sous Windows), `file_lock()` / `try_lock()` (un seul exemplaire d'une tâche à la
  fois, par `fcntl` ou `msvcrt`), `start_process()` / `stop_process()` (un
  serveur ou un moteur laissé en arrière-plan, sa sortie dans un fichier
  journal, arrêté par terminate puis kill), `which()` (le chemin du programme
  dans le `PATH`, `None` s'il n'y est pas). `system(cwd=...)` lance une commande dans un
  dossier donné. `system(log=False)` garde la commande hors du journal, pour
  une sonde qui lance souvent la même commande courte.
  `system(encoding="utf-8")` lit la sortie dans l'encodage qu'écrit le
  programme : un octet isolé devient `�`, tous les autres caractères restent intacts.
- **Requêtes HTTP** : `http_request()` envoie une requête (un corps `json=`,
  des octets `data=`, toute méthode) avec la seule bibliothèque standard. Elle
  rend un `HttpResponse` (`status`, `body`, `headers`, `.json()`, `.ok`). Un
  404 revient comme une réponse ; seule l'absence de réponse lève `OSError`.
  Elle ne réessaie jamais : l'appelant espace lui-même ses requêtes.
- **Notifications de bureau** : `notify()` écrit une ligne dans le journal, puis
  l'affiche avec `terminal-notifier` sous macOS, `notify-send` sous Linux ou une
  notification PowerShell sous Windows, sans AppleScript. `OS_HELPER_NOTIFY=0`
  s'en tient au journal.
- **Tâches planifiées** : `schedule()` / `unschedule()` lancent une commande toutes
  les quelques minutes et à l'ouverture de session avec le planificateur du
  système : un agent launchd, un minuteur systemd de l'utilisateur ou une tâche
  du Planificateur. `job_env()` donne à la tâche le `PATH` du shell qui l'installe.
- **Chemins** : `join()`, `folder_name_ext()` (découpe sur le dernier point
  seulement, donc `archive.tar.gz` se décompose en `archive.tar` + `gz`,
  jamais réduit à une seule extension multi-parties, alors que `.bashrc` reste
  un simple nom), `absolute2relative_path()`,
  `relative2absolute_path()`, `path_without_home()`, `recursive_glob()` (avec `exclude=` pour les dossiers
  où il n'entre pas, `include_hidden=True` pour trouver aussi `.env` ou
  `.gitignore`, `sort=True` pour un même ordre quel que soit le système de fichiers).
- **Fichiers et répertoires** : `file_exists()`, `dir_exists()` (avec contrôle de
  vacuité), `size_file()`, `checkfile()`, `copyfile()`, `copy_directory()`
  (une arborescence entière, `overwrite=True` pour la remplacer),
  `make_directory()`, `remove_directory()`, `remove_files()` (lot best-effort).
- **Ressources temporaires** : `temporary_filename()` (géré par contexte,
  répertoire cible optionnel), `temporary_file()` (le fichier ouvert lui-même,
  prêt à servir de sortie d'erreur à un processus fils), `temporary_folder()`,
  `random_name()` (l'horloge à la nanoseconde, le numéro de processus et du
  hasard, hachés ensemble ; `size=32` donne 128 bits), `make_temporary_directory()`
  (persistant, nettoyage à la charge de l'appelant), `temporary_remote_file()`
  (transfert vers S3/GCS/SFTP/n'importe où avec nettoyage distant garanti).
- **Hachage** : `hash_string()`, `hash_bytes()`, `hashfile()`, `hashfolder()`
  (BLAKE2b réduit à 40 caractères hexadécimaux, la même empreinte sur toutes
  les machines depuis la 5.0.0), plus `sha256_file()` pour le SHA-256 que
  publie un miroir de modèles ou un fichier de sommes de contrôle.
  `hash_string()` et `hash_bytes()` acceptent `algorithm="sha256"` (tout nom de
  `hashlib`) pour une empreinte qu'un autre système conserve.
- **Chargement de configuration** : `get_config()` avec un ordre de repli
  déterministe : fichier JSON/YAML (ou dossier) → fichiers `.env` →
  environnement du processus. `allow_ambient_env=False` réduit cette dernière
  étape aux seuls fichiers `.env` nommés : c'est ce que fait l'API HTTP, pour
  qu'un appelant réseau ne lise pas l'environnement du serveur.
- **Localisation** : trois mécanismes, un par forme de problème.
  - **`Catalog`** — `Catalog.from_package()` lit des catalogues `gettext` `.po`/`.mo` indexés sur la chaîne source anglaise, ce qu'utilisent les GUI de la suite. `Catalog.problems(used=...)` signale une source que le code demande puis qu'aucun catalogue ne porte : c'est le contrôle qui empêche une phrase reformulée de se dé-traduire en silence. `compile_catalogs()` écrit le `.mo` lui-même, si bien que `msgfmt` de GNU n'est jamais une dépendance de construction.
  - **`Locales`** — `Locales.from_path()` lit un `locales/i18n.yaml` qui tient en un seul endroit toutes les chaînes lisibles par un humain. Il résout une clé pour une locale avec repli déterministe sur la langue par défaut déclarée, remplit sans danger les champs `{placeholder}` via `render()`, puis signale d'un coup chaque traduction manquante comme chaque placeholder incohérent via `problems()` — le contrôle qu'un job de CI vérifie.

    Les sections sont nommées par l'appelant puis ne signifient rien ici, de sorte qu'un seul chargeur sert ce que chaque paquet garde dans son fichier.
  - **`Prompts`** — `Prompts.from_path()` lit une section du même genre de fichier YAML comme du texte qu'un *modèle* lit. Chaque langue d'un prompt est écrite à part plutôt que traduite : la clé porte donc le sens (`axis_prompt`), jamais la formulation anglaise que l'ingénierie de prompt ne cesse de retoucher. `text()` / `render()` résolvent `fr-CA` vers `fr` puis acceptent des champs `system` / `user`, `bundle()` rend tous les prompts d'une langue, enfin `problems()` signale une langue qui perd un `{champ}` que le code remplit.

  L'outillage `.po` derrière `Catalog` est public lui aussi : `parse_po()`, `write_po()`, `untranslated()`, `build_mo()`, `extract_sources()` / `extract_call_sites()` (chaque chaîne anglaise que le balisage ou le source Python demande) puis `language_candidates()`.
- **Chaînes** : `emptystring()` (None / vide / espaces), `asciistring()`
  (dépliage des accents, slugs sûrs pour le système de fichiers).
- **Téléchargements et réseau** : `download_file()` (en flux à mémoire plate
  avec une taille de bloc adaptative, reprenable grâce à un fichier `.part` et
  au `Range` HTTP, relancé après une attente tirée au hasard, renommé en place seulement
  une fois complet, vérifié par `sha256` sur demande, sauté quand le fichier
  est déjà là, barre de progression ; renvoie
  `{path, content_type, bytes, sha256, resumed}`), `adaptive_chunk_size()` (sa
  règle de taille de bloc), `progress_bar()` (fabrique `tqdm` partagée
  échelonnée en octets, silencieuse hors TTY), `is_working_url()`,
  `get_user_ip()`. Un téléchargement ne recommence qu'après un échec passager
  (délai dépassé, connexion coupée, corps plus court qu'annoncé, code
  408/425/429/5xx), au bout d'une attente tirée au hasard qui ne descend jamais
  sous le `Retry-After` du serveur. Un 404 échoue tout de suite. Chaque requête
  se présente avec un `User-Agent` qui dit son nom.
- **Rapport de dossier et archivage** : `folder_description()` (carte des tailles
  + `index.html` Bootstrap + `description.json` ; fichiers et dossiers cachés
  comme `.git/` laissés de côté sauf `skip_hidden=False`), `zip_folder()` et son inverse `unzip_folder()`
  (refuse un membre qui sortirait de la destination, idempotent sur un dossier
  déjà peuplé).
- **Lignes de commande** : `os_helper.envelope`, importé par son nom puisqu'il
  demande `click`, donne à la CLI d'une brique le contrat de sortie de la suite.
  Son `Group` enveloppe chaque résultat JSON dans `{ok, data, error}` (`emit()`,
  `fail()`). Un échec venu de l'extérieur tient en une seule ligne sur stderr,
  avec le code 1. Un vrai bogue garde sa pile d'appels. Ctrl-C sort avec 130.
- **Durées et horodatages** : `now_string()`, `format_size()`, `time2str()`,
  `str2time()`.
- **Chronométrage et profilage** : `wall_timer()`, `cpu_timer()`, `gpu_timer()`
  (événements CUDA / MPS Apple Silicon, `torch` en import paresseux) et
  `tic()` / `toc()` à la MATLAB.
- **Surface de journalisation** : `init_logging()` (console colorée + fichier,
  modes logger nommé et flux « live »), `verbosity()` (niveau entier en
  lecture/écriture) et `debug()` / `info()` / `warning()` / `error()` /
  `critical()` / `check()`.
- **Plusieurs surfaces, un seul code** : bibliothèque importable, une API HTTP (`os-helper-api`, via `[api]`), des outils MCP (`os-helper-mcp`, via `[mcp]`) puis l'interface Tree Radar (`os-helper-gui`, via `[gui]`).

  Les surfaces API puis MCP n'exposent que le sous-ensemble sûr, sans effet de bord — info matérielle, hachage, ASCII, formatage, vérification d'URL, chargement de config — sans aucune mutation du système de fichiers.

  Il n'y a **aucune ligne de commande**, délibérément : os-helper est le socle de la suite, puis chacun des seize autres membres l'atteint par `import os_helper as osh`.

## Comment ça marche

![Comment os-helper fonctionne : le même appel, quelle que soit la machine](https://raw.githubusercontent.com/warith-harchaoui/os-helper/main/assets/diagrams/comment-ca-marche.png)

## Installation

**Prérequis** : **Python 3.10 ou plus récent** et **git**, multiplateforme (os-helper ne nécessite aucune dépendance système lourde) :

- 🍎 **macOS** ([Homebrew](https://brew.sh)) : `brew install python git`
- 🐧 **Ubuntu/Debian** : `sudo apt update && sudo apt install -y python3 python3-pip git`
- 🪟 **Windows** (PowerShell) : `winget install Python.Python.3.12 Git.Git`

On recommande de travailler dans un environnement Python. Si vous ne savez pas comment en créer un : [🥸 Conseils techniques](https://deraison.ai/4ml/#install).

### Depuis PyPI (recommandé)

```bash
pip install os-helper
```

### Depuis les sources (sans PyPI)

```bash
git clone https://github.com/warith-harchaoui/os-helper.git
cd os-helper

pip install -e .
```

## Prise en main rapide

Les exemples ci-dessous couvrent les principales fonctions d'`os_helper`. Importez la bibliothèque sous l'alias `osh` pour commencer.

```python
import logging

import os_helper as osh

log = logging.getLogger(__name__)
```

1. Régler le niveau de verbosité et vérifier le système d'exploitation

```python
# Brancher d'abord un handler console : verbosity() ne règle que le *niveau*,
# sans init_logging() les appels à info() ci-dessous sont filtrés en silence.
osh.init_logging()

# INFO affiche les lignes ci-dessous ; 2 (DEBUG) vaut pour le logger racine,
# donc aussi pour le débogage de chaque bibliothèque, urllib3 compris
osh.verbosity(1)

# Vérifier si le système est Unix (Linux ou macOS)
if osh.unix():
    log.info("Vous êtes sur un système Unix.")
else:
    log.info("Vous n'êtes pas sur un système Unix.")
```

2. Horodatage et vérification d'existence de fichier
```python
# Générer un horodatage formaté pour les logs
timestamp = osh.now_string("log")
log.info(f"Horodatage actuel (format log) : {timestamp}")

# Vérifier qu'un fichier existe et n'est pas vide
test_file = "example.txt"
with open(test_file, "w") as handle:
    handle.write("hello")
if osh.file_exists(test_file, check_empty=True):
    log.info(f"Le fichier {test_file} existe et n'est pas vide.")
else:
    log.error(f"Le fichier {test_file} n'existe pas ou est vide.")
```

3. Création de répertoires et recherche de fichiers
```python
# Créer un répertoire
test_dir = "test_directory"
osh.make_directory(test_dir)
log.info(f"Répertoire {test_dir} créé.")

# Recherche récursive des fichiers '.txt' dans le répertoire
matching_files = osh.recursive_glob(test_dir, "*.txt")
log.info(f"Fichiers correspondants : {matching_files}")
```

4. Copier et supprimer des fichiers
```python
# Copier un fichier de la source vers la destination (la source doit exister)
source_file = "source.txt"
with open(source_file, "w") as handle:
    handle.write("un contenu à sauvegarder")

destination_file = "backup_source.txt"
osh.copyfile(source_file, destination_file)
log.info(f"Fichier {source_file} copié vers {destination_file}")

# Supprimer le fichier copié (chaque suppression est enregistrée en INFO)
osh.remove_files([destination_file])
```

5. Décomposer un chemin et créer un fichier temporaire
```python
# Décomposer un chemin en dossier, nom de base et extension
folder, basename, ext = osh.folder_name_ext("/path/to/myfile.tar.gz")
log.info(f"Dossier : {folder}, Nom de base : {basename}, Extension : {ext}")

# Créer et écrire dans un fichier temporaire
with osh.temporary_filename(suffix=".log") as temp_log:
    log.info(f"Fichier temporaire créé en : {temp_log}")
    with open(temp_log, "w") as log_file:
        log_file.write("Ceci est une entrée temporaire.")
```

6. Exécuter des commandes système
```python
# Exécuter une commande et capturer sa sortie
cmd_output = osh.system("echo 'Bonjour, le monde !'")
log.info(f"Sortie de la commande : {cmd_output['out']}")
```

7. Hasher des fichiers et des chaînes
```python
# Hasher le contenu d'un fichier (celui écrit à l'étape 2)
file_hash = osh.hashfile(test_file)
log.info(f"Hash de {test_file} : {file_hash}")

# Hasher une chaîne avec une longueur spécifique
hashed_string = osh.hash_string("MyTestString", size=8)
log.info(f"Chaîne hashée : {hashed_string}")
```

8. Conversion en ASCII et identifiant de processus
```python
# Convertir une chaîne en ASCII sûr
# Passe en minuscules, retire les accents, remplace chaque suite d'autres
# caractères par un seul substitut, ôté aux deux bouts : "cafe_con_leche"
safe_string = osh.asciistring("Café-Con-Leche!", replacement_char="_")
log.info(f"Chaîne ASCII sûre : {safe_string}")

# Récupérer l'identifiant du processus courant
pid = osh.getpid()
log.info(f"PID du processus : {pid}")
```

9. Vérifier la validité d'une URL et zipper un dossier
```python
# Vérifier qu'une URL est valide et accessible
url = "https://www.example.com"
if osh.is_working_url(url):
    log.info(f"L'URL {url} est valide et accessible.")
else:
    log.error(f"L'URL {url} n'est pas accessible.")

# Zipper un dossier (celui créé à l'étape 3)
folder_to_zip = test_dir
zip_output = "test_directory_backup.zip"
osh.zip_folder(folder_to_zip, zip_output)
log.info(f"Dossier {folder_to_zip} zippé dans {zip_output}")
```

## Exposition multi-surface

`os-helper` est d'abord une bibliothèque. Les mêmes opérations sûres sont
aussi joignables par HTTP, comme outils MCP ou par l'interface Tree Radar :

```python
# Bibliothèque Python — la façon dont chaque membre de la suite s'en sert
import os_helper as osh
```

Il n'y a **aucune ligne de commande**, à dessein : un habillage shell autour
de `path exists` ou de `str ascii` redisait le vocabulaire du shell sans rien
y ajouter ; les seize paquets de la suite qui font `import os_helper` ne
l'appelaient jamais.

### API HTTP + MCP

Les opérations sûres et sans effet de bord de la bibliothèque (info
matérielle, hachage, ASCII, formatage taille/temps, vérification d'URL,
chargement de config ; volontairement aucune mutation du système de
fichiers) sont aussi accessibles en HTTP et comme outils MCP pour tout
hôte agentique compatible :

```bash
pip install "os-helper[api]"
os-helper-api                    # -> http://127.0.0.1:8010 (docs sur /docs)
curl http://127.0.0.1:8010/hardware
OS_HELPER_PORT=9000 os-helper-api  # ou --host / --port ; os-helper-api --help les liste

pip install "os-helper[mcp]"
os-helper-mcp                    # même app + un endpoint /mcp (fastapi-mcp)
```

### IHM Tree Radar (optionnelle)

Une première tranche réelle du plan [GUI.md](https://github.com/warith-harchaoui/os-helper/blob/main/GUI.md) est livrée comme
surface **optionnelle** : **Tree Radar**, un tableau de bord local de type
**treemap** d'occupation disque. Chaque rectangle est un fichier ou un
dossier (surface = taille), coloré selon l'**âge**, le statut de
**dédoublonnage par hash** ou la **famille de types**. L'IHM lit votre
disque et l'affiche dans votre navigateur ; rien n'est envoyé ailleurs.

Sa pile web vit derrière l'extra `[gui]` pour que l'import de base
`import os_helper` reste léger (pas de FastAPI dans l'installation par
défaut) :

```bash
pip install "os-helper[gui]"

# Lancer le tableau de bord local (loopback uniquement), puis ouvrir http://127.0.0.1:8017/gui
os-helper-gui --root ~/Downloads
```

La page parle **français et anglais**. `?lang=fr` / `?lang=en` choisit la
langue, un drapeau dans l'en-tête bascule de l'une à l'autre et un code que
le fichier de locales ne porte pas retombe sur la langue par défaut au lieu
d'échouer. Toutes les chaînes vivent dans
[`os_helper/locales/fr/LC_MESSAGES/os_helper.po`](https://github.com/warith-harchaoui/os-helper/blob/main/os_helper/locales/fr/LC_MESSAGES/os_helper.po),
lu par `os_helper.Locales` — le chargeur que le reste de la suite utilise déjà,
si bien que traduire la page n'oblige jamais à ouvrir un fichier Python :

```bash
open http://127.0.0.1:8017/gui?lang=en
```

Les jalons suivants (actions de la Dedupe Lens, Config Explorer) restent
décrits dans [GUI.md](https://github.com/warith-harchaoui/os-helper/blob/main/GUI.md).

### En tant que skill d'agent

`skills/os-helper/` empaquette os-helper comme **skill Claude** *et* skill
**OpenCode**, pour qu'un agent puisse s'en saisir à votre place. Voir
[`skills/README.md`](https://github.com/warith-harchaoui/os-helper/blob/main/skills/README.md) pour l'installer (liens
symboliques vers `~/.claude/skills/` et `~/.opencode/skills/`) et
[`TRIGGERS.md`](https://github.com/warith-harchaoui/os-helper/blob/main/TRIGGERS.md) pour le catalogue exhaustif des
déclencheurs — `scripts/check_triggers.py` maintient la description du skill
alignée dessus ; la suite de tests échoue si une capacité cesse d'être
nommée.

## Auteur

 - [Warith HARCHAOUI](https://linkedin.com/in/warith-harchaoui)

## Remerciements

Remerciements chaleureux à [Mohamed Chelali](https://mchelali.github.io) et [Bachir Zerroug](https://www.linkedin.com/in/bachirzerroug) pour nos échanges fructueux.

## Licence

Ce projet est distribué sous la licence BSD-3-Clause ; voir le fichier [LICENSE](https://github.com/warith-harchaoui/os-helper/blob/main/LICENSE) pour plus de détails.

Le Tree Radar embarque [D3](https://d3js.org) v7.9.0 (`os_helper/static/d3.v7.min.js`), © 2010-2023 Mike Bostock, sous la licence ISC reproduite dans [`os_helper/static/d3.LICENSE`](https://github.com/warith-harchaoui/os-helper/blob/main/os_helper/static/d3.LICENSE).
