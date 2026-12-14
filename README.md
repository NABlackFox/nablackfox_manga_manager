# Manga Manager

A personal tool for keeping a **local manga library** tidy and reading it in your browser.

It has two parts that share one library folder, and it never connects to any website:

- **Terminal side** (the *Manager*): collects downloaded zips, unzips, merges, edits chapters, deletes pages, converts images to WebP.
- **Web side**: a private reader that runs only on your own computer. Library, search, a page/scroll reader, and the Manager's functions with buttons (they use the same code, so both sides do exactly the same thing).

Nothing is uploaded anywhere. The reader listens on `127.0.0.1` only, so no other device can reach it.

Downloading zips is **not part of this program**. There is a separate, optional program for it (*Manga Downloader*, its own folder and its own key). You can use this one without it: zips you get any other way work the same.

---

## 1. Requirements

- Python 3.10 or newer
- A terminal (Windows Terminal / PowerShell is what it was made for; it also runs on macOS and Linux)
- Four Python packages, listed in `requirements.txt`

Open a terminal in the project folder (the one with `main.py`) and install them:

```bash
py -m pip install -r requirements.txt         # Windows
python3 -m pip install -r requirements.txt    # macOS / Linux
```

You only need to do this once per computer. Run it again if you see `ModuleNotFoundError` after updating the program or Python. What each package is for:

| Package | Used for |
|---|---|
| `pillow` | converting images to WebP, reading image sizes, making thumbnails |
| `python-dotenv` | reading the `.env` settings file |
| `prompt_toolkit` | the interactive menus and author picker in the terminal |
| `send2trash` | sending deleted folders and pages to the recycle bin instead of erasing them |

**Optional: keep the packages inside this folder.** The command above installs them for all your Python programs. To keep them separate from your other projects, use a virtual environment instead (Windows):

```bash
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

Then always start the program with that last line. To undo it, delete the `.venv` folder.

---

## 2. Setting up the `.env` file

The `.env` file tells the program **where your manga is** and **where your downloaded zips are**.

1. Create a plain text file named exactly `.env` (with the dot, no `.txt`) in the **same folder as `main.py`**.
2. Put these two lines in it, changed to your own folders:

**Windows**

```env
MANGA_ROOT=D:\Manga
ZIP_SOURCE_FOLDER=C:\Users\YourName\Downloads
```

**macOS / Linux**

```env
MANGA_ROOT=/home/yourname/manga
ZIP_SOURCE_FOLDER=/home/yourname/Downloads
```

| Setting | What it is | If you leave it out |
|---|---|---|
| `MANGA_ROOT` | The "mother folder" of your library: one folder per author inside it | a folder called `manga` next to `main.py` |
| `ZIP_SOURCE_FOLDER` | Where your browser saves downloaded zips; used by *Grab zip file* | your user `Downloads` folder |

Tips:

- **Do not put quotes** around the paths. If you do want quotes, use forward slashes (`"D:/Manga"`), because a backslash followed by a letter such as `\n` is read as a special character inside quotes.
- `~` works (for example `~/manga`).
- If the program says *Library folder not found*, the `MANGA_ROOT` path is wrong or the folder does not exist yet. Create it, or fix the path.
- After editing `.env`, restart the program.

---

## 3. Folder structure

`MANGA_ROOT` holds **one folder per author**. Inside each author folder are the **manga folders** (one per manga or per merged manga), and inside those are the page images.

```text
Manga/                                  <- MANGA_ROOT
├── Kuromotokun/                        <- author folder
│   ├── author.webp                     <- optional: an image directly here is the author's picture
│   ├── nhentai-325605 - Some Title.zip <- zip waiting to be unzipped (Unzip manga)
│   ├── nhentai-430708 - Another Title/ <- an unzipped chapter: pages + meta.json
│   │   ├── meta.json                   <- optional: title, tags, likes ... (see 6.9)
│   │   ├── 001.webp
│   │   ├── 002.webp
│   │   └── 003.webp
│   └── [Kuromotokun] 325605 Some Title Chapters 1-3/   <- a MERGED manga
│       ├── 001-chapter1.webp           <- first page of chapter 1
│       ├── 002.webp
│       ├── 003.webp
│       ├── 004-chapter2.webp           <- first page of chapter 2
│       ├── 005.webp
│       └── 006-chapter3.webp           <- first page of chapter 3
└── Edogawa Nitro King/
    └── One Shot/
        ├── 001.webp
        └── 002.webp
```

How the names work:

- **Pages** are numbered `001`, `002`, `003`, ... (more digits only for 1000+ pages). The reader shows them in number order.
- **Chapter markers** are part of a page's file name: `004-chapter2.webp` means *chapter 2 starts on page 4*. This is how a merged manga knows where each chapter begins. A folder without markers is read as one long chapter.
- **Merged folder names** end with `Chapters 1-N`. The terminal tools use `N` or the highest chapter marker, whichever is higher, as the chapter count.
- **Author picture:** an image sitting directly in an author folder (not inside a manga folder) is used as the author's picture.
- **`meta.json`** (optional) sits next to the pages and holds the gallery information (saved by the Manga Downloader): title, Japanese title, tags, likes, upload date. The reader shows it and searches it (6.9). A manga without one works exactly as before. A **merged** manga has a different form of the same file: instead of one `id` it lists the ids of all its chapters (see 6.9).
- **Hidden folders** (names starting with a dot) are ignored everywhere.

Files the program creates next to `main.py` (safe to delete; they just reset what they remember):

| File | What it remembers |
|---|---|
| `webp_converted.json` | which folders the WebP converter already finished |
| `.reader_cache/` | small preview thumbnails so the library loads fast |

---

## 4. Starting the program

```bash
python main.py            # asks: 1 = Read, 2 = Manager
python main.py read       # open the reader straight away
python main.py manage     # open the Manager straight away
python main.py -h         # show the help
```

On Windows you can use `py main.py` instead of `python main.py`.

These spellings all work: `read`, `-read`, `--read`, `-r`; `manage`, `manager`, `-manage`, `--manage`, `-manager`, `--manager`, `-m`.

Started **without** an argument, you get the start menu (press `1` or `2`, `Esc` to exit). Started **with** an argument, the program does that one thing and exits when you are done.

---

## 5. Terminal functions

### 5.1 Read mode

Starts the web reader on a free local port, opens your browser at it, and keeps it running. **Press Enter in the terminal to stop it** and go back. (The address changes each time.)

### 5.2 Manager: choosing an author

- Type an author name (Tab completes it) and press Enter to open that author's menu.
- Type `admin` to open the Admin menu.
- Enter on an empty line refreshes the list. `Esc` goes back to the start menu. `Ctrl+C` exits.

### 5.3 Author menu (works on the chosen author's folder)

| # | Function | What it does |
|---|---|---|
| 1 | **Unzip manga** | Finds every `.zip` in the author folder that is not unzipped yet and unzips each into a folder with the zip's name (a single wrapper folder inside the zip is removed). A zip is deleted only after it unzipped successfully; failed zips are kept so you can try again. Before unzipping, every zip is **checked**: it may hold only page images (whose real bytes must be an image; a JPEG saved as .png is fine) and one `meta.json` that is valid, well-formed and belongs to the gallery in the zip's name. Anything else (programs, scripts, links, password protection, paths that escape the folder, absurd sizes) is refused, nothing is unzipped, and the zip is kept untouched. Asks before doing anything. |
| 2 | **Merge manga** | Pick several chapter folders **in the order you want**. Copies all pages into one new folder, numbered continuously from `001`, and marks the first page of every chapter (`001-chapter1`, `0xx-chapter2`, ...). The folder name is built from the first chapter's name plus `Chapters 1-N` (`nhentai-123 - [Artist] Title` becomes `[Artist] 123 Title Chapters 1-N`; any other name is kept as it is). It also writes a `meta.json` in the new folder with the ids of all the chapters and the tags of the first one (see 6.9). The source folders go to the recycle bin only after the copy is checked and that file is saved. Refuses to start if the output folder already exists and is not empty. If a merge fails halfway, the half-made folder goes to the recycle bin and the source folders stay untouched. The same merge service is also used by the web library's Merge mode. |
| 3 | **Edit Merged Chapters** | Opens the sub-menu below. |
| 4 | **Edit chapter marker** | Pick a folder with numbered pages, a chapter number and the page where that chapter should start. Shows the exact file renames first, asks to confirm, and rolls everything back if a rename fails. This is how a wrong marker is fixed. |
| 5 | **Delete pages** | Pick pages to delete by number (`2`, `1 3 5` or `4-7`). Three separate confirmations. Deleted pages go to the recycle bin, the remaining pages are renumbered from `001`, and chapter markers stay with their chapters. |

**Edit Merged Chapters** sub-menu:

| # | Function | What it does |
|---|---|---|
| 1 | **Add New Chapters** | Puts new chapter folders after the last page of a merged manga. A folder that is already merged keeps all its chapters (counted from its page markers). Their ids are added to its `meta.json`. |
| 2 | **Add Missing Chapter** | Inserts a chapter in the middle; the chapters after it shift. An already merged folder keeps all its chapters here too. |
| 3 | **Update Chapter** | Replaces a chapter with a longer or shorter version; the pages after it shift. |

### 5.4 Admin menu

| # | Function | What it does |
|---|---|---|
| 1 | **Grab zip file** | Scans `ZIP_SOURCE_FOLDER` for downloaded `nhentai*.zip` files, works out the author from the file name (the `[Group (Artist)]` part), and matches it to your author folders. Shows the full plan (matched / not matched) and moves the zips only after you confirm. **Right after moving, the zips just moved are unzipped automatically** (with the same safety check as *Unzip manga*); a zip that fails the check stays in the author folder untouched. For zips without a matching folder it offers to create one: use a name from the file name or **type any name you like** (also for zips with only the code in their name, which are asked one by one). Those zips are then moved and unzipped right away, and the zips that are left are matched again before the next question. A name you made up is not remembered for later zips. |
| 2 | **Grab zip file (manual mode)** | You pick the zips by hand, pick the author by name, confirm, and they are moved and unzipped the same way. Repeats until you are done. |
| 3 | **Convert images to WebP and fix page names** | Goes through every chapter folder and does two things in order: (1) **type**: images that are not `.webp` are converted (an existing `.webp` is left alone, animated images are skipped); (2) **naming**: if the pages are not already `001.webp`, `002.webp`, ... (same digit count, at least 3) the whole folder is renamed that way in reading order, keeping any `-chapterN` marker on its page. Pages are renamed in two steps and everything is undone if one fails. Images directly in an author folder are converted but never renamed. Finished folders are remembered in `webp_converted.json`; delete that file to make it check everything again. |

---

## 6. Web functions (the reader)

### 6.1 Library (home page)

- Authors listed in sections with a **letter bar** (A–Z, `#`) to jump around. Each author shows one row with **Show more / Show less**.
- **Search** (press `/`): filters across the whole library by title, author, tags and more (see 6.9 for tags, `-tag:`, `pages:>30` ...). `Enter` with exactly one match opens it. `Esc` clears.
- **Tags** button (or press `t`): a panel with every tag in the library and how many manga have it. Click a tag to show only manga that have it, click again to hide the ones that do, once more to clear it. It just edits the search box, so you can also type or edit the filter by hand.
- **Random** button (or press `r`): opens a random manga from what is currently shown.
- Each card shows the title from `meta.json` (the folder name when there is none), the page count and the likes (`♥ 13.5K`).
- `/?q=something` opens the library already filtered.

### 6.2 Author page

Same cards, filters, search and random button, limited to one author. **Merge mode** adds a browser interface for the merge operation: select at least two manga, the selection order becomes the initial chapter order, and the up/down controls let you adjust it. Preview the output folder and page count before confirming. After the merge is verified, the source folders are moved to the recycle bin. Unzipping is on the Admin page (6.5), chapters and pages on the Edit page (6.6).

### 6.3 Manga page

- Cover, author, the title and Japanese title, facts (pages, chapters, ID, likes, upload date, scanlator).
- **Tags**, grouped as Groups, Parodies, Categories, Languages and Tags. Click any tag to see every manga with it. (Only for manga that have a `meta.json`.)
- **Start reading**: opens the reader on page 1.
- **Edit**: opens the edit page (6.6).
- **Delete**: moves the manga folder to the recycle bin after you confirm. The same button (a trash icon, shown when you hover a cover) is on every manga card in the library and author pages, so you can remove duplicates while looking at thumbnails.
- **Page preview**: thumbnails of the pages, **Load 10 more** or **Load all** (images load as you scroll).
- **Search all manga** box (press `/`) that jumps to the library with the results.

### 6.4 Reader

- **Page mode** (one page at a time; click the left half to go back, the right half to go forward) and **Scroll mode** (a long vertical strip). Switch with `m`.
- **Chapter dropdown** and previous / next chapter buttons.
- **Fit screen / Fit width** (`w`) and **wider / narrower** (`+` / `-`).
- Fullscreen (`f`), and a top bar that hides itself (`h` locks it hidden). A thin progress line shows how far you are.
- **Info** button (`i`): title, facts and tags of the manga you are reading (only when it has a `meta.json`). A tag opens the filtered library in a new tab, so the reader keeps your place.
- Your place is **not saved**: the reader opens on page 1, or on the page you clicked on the manga page.
- **+ Chapter** (`c`): starts a new chapter on the page you are reading (details below).

**+ Chapter rules** (any folder whose pages are numbered like `001.webp`):

- No chapter markers yet: the first page becomes Chapter 1 and the current page Chapter 2 (just Chapter 1 if you are on the first page).
- The current page comes after the last chapter's start: it becomes *last chapter number + 1*.
- The current page is in the middle of an earlier chapter: the new chapter goes right after that one, and every later chapter moves up by one.
- A popup shows exactly which pages will be renamed and asks you to confirm. Only page file names change, never the folder name.
- It refuses (with a message) if the page already starts a chapter, comes before the first chapter, is not numbered like `001.png`, or its number exists twice. A wrong marker can be fixed on the edit page (6.6) or in the terminal (*Edit chapter marker*).
- Note: if the folder name says `Chapters 1-X` and you add chapters beyond `X`, the name stays as it is. The terminal tools count the new chapters anyway, and *Add New Chapters* / *Add Missing Chapter* correct the name the next time you use them.

### 6.5 Admin page

Open it with **Admin** at the top of the library. It does the same as the Admin menu in the terminal.

- **Grab zip files**: lists every `nhentai*.zip` in `ZIP_SOURCE_FOLDER` with the author folder it belongs to. Ticked zips are moved and unzipped after you confirm. To choose an author yourself (the terminal's *manual mode*), type or pick another name in the box. When no folder matches, you can create one there with any name; it is filled in for all zips of that author, and nothing moves until you press the button.
- **Unzip manga**: the zips that already wait in author folders, for all authors at once. An author page shows an **Unzip** button when that author has some.
- **Convert to WebP and fix page names**: the same as in the terminal (5.4), with the same memory of finished folders. Stopping is safe at any moment.

Long work runs in the background with a progress bar and a **Stop** button; you can close the page meanwhile. Only one change to the library runs at a time, and pressing Enter in the terminal waits until the current step is finished.

### 6.6 Edit page

Open it with **Edit** on a manga page. It shows where every chapter starts and all pages with their numbers.

- **Chapters** (the terminal's *Edit chapter marker*): type the page where a chapter should start and press *Move* (or *Set* when it has no marker yet). The file renames are shown before anything happens, and are undone if one fails.
- **Add or replace chapters** (the terminal's *Edit Merged Chapters*; only for a merged manga): add folders after the last chapter, insert them in the middle, or replace one chapter with another version. Choose the folders on the left and put them in order on the right. One question shows the new chapters, the pages that shift and the new folder name; everything is rolled back if a step fails.
- **Delete pages**: click the pages to delete (Shift-click for a whole range) or type them (`2, 5-7`). One question shows what will happen, including chapters that would lose every page. Deleted pages go to the recycle bin, the rest is renumbered from `001`, and chapter markers stay with their chapters.

If the folder was changed somewhere else in the meantime (another tab, the terminal), an edit is refused and asks you to reload, so it can never hit the wrong page.

### 6.7 Everywhere

- Press `?` on any page to see the keyboard shortcuts for that page.

### 6.8 Keyboard shortcuts

| Where | Key | Action |
|---|---|---|
| Library | `/` | search |
| Library | `Enter` | open the match (when one is left) |
| Library | `Esc` | clear the search |
| Library | `r` | random manga |
| Library | `t` | show / hide the tag filter |
| Manga page | `/` | search all manga |
| Reader (page mode) | `←` `→`, `PageUp` `PageDown`, `Space` | previous / next page (Shift+Space goes back) |
| Reader (page mode) | `Home` `End` | first / last page |
| Reader | `p` `n` (or `[` `]`) | previous / next chapter |
| Reader | `i` | info: title, facts, tags |
| Reader | `c` | start a new chapter on this page |
| Reader | `m` | page mode / scroll mode |
| Reader | `w` | fit screen / fit width |
| Reader | `+` `-` | wider / narrower |
| Reader | `f` | fullscreen |
| Reader | `h` | lock the top bar hidden |
| Any page | `?` | show / hide the shortcut list |

### 6.9 Search language and `meta.json`

The search box on the library and author pages understands these. Several words can be combined; **all** of them must match.

| Type | It finds |
|---|---|
| `glasses` | a word in the folder name, either title, author, scanlator, ID or any tag |
| `"big breasts"` | a phrase (quotes) |
| `tag:glasses` | has a tag containing "glasses" (any kind of tag). With quotes, `tag:"glasses"`, only that exact tag |
| `artist:` `group:` `parody:` `character:` `language:` `category:` | the same, limited to that kind of tag |
| `-tag:ahegao`, `-glasses` | **without** it: a minus works in front of anything |
| `title:` `author:` `scanlator:` | search only that field (`author:` is the library folder) |
| `pages:>30`, `pages:20-40`, `pages:<=12` | number of pages |
| `favorites:>1k` (also `likes:`) | likes. `k` = thousand, `m` = million |
| `year:2021`, `year:2019-2021` | year it was uploaded |
| `id:374818` | the gallery ID. A merged manga is found by the id of **any** of its chapters |
| `has:meta`, `-has:meta` | only manga with / without a `meta.json` (handy for finding old ones) |

Example: `tag:glasses -tag:ahegao language:english pages:>20 favorites:>1k`.

Notes: capitals do not matter. A half-typed term such as `tag:` or `pages:>` is ignored until it is complete. A word with a prefix that is not in the list (such as `re:zero`) is searched as an ordinary word. Press `?` on these pages for this list.

What the reader reads from `meta.json`: `id`, `title.english` / `title.japanese` / `title.pretty`, `upload_date`, `num_favorites`, `scanlator` and `tags` (each with a `type` and a `name`). Pages come from the real image count, not `num_pages`. The file comes from the internet, so every value is checked and shortened, shown only as plain text, and a missing or broken file simply means "no information". Files over 2 MB are ignored.

**Merged manga.** *Merge manga* writes a `meta.json` in the new folder too. It has the same shape, but lists every chapter's id:

```json
{"id": 374818, "ids": [374818, 374819, 374820], "tags": [...], "upload_date": 1632817586}
```

- `ids` holds the gallery id of every original chapter (order does not matter); `id` is the first one, so a tool that only knows the single form still sees one. `id` may also be a list, and `ids` alone is fine. All of these are read.
- A chapter downloaded before `meta.json` existed still counts: its id is read from its folder name (`nhentai-<id> ...`).
- **Tags are not merged.** They are copied from the first chapter that has any; chapters of one series have similar tags, so a missing one does not matter. The title and likes are left out, so a merged manga shows its folder name (`... Chapters 1-3`) instead of the first chapter's title.
- *Add New Chapters*, *Add Missing Chapter* and *Update Chapter* add the new chapters' ids to the file (and give an older merged folder without one its first `meta.json`). An id is never removed, so replacing a chapter keeps the old version's id too: the downloader will not offer it again.
- If the file cannot be saved, nothing is recycled, so no id is lost.
- Merged folders made **before** this change have no `meta.json`; they get one the next time you add or update a chapter in them.

---

## 7. Getting zips

The Manager only picks up zips that are already in `ZIP_SOURCE_FOLDER` (*Admin > Grab zip file*). Put them there however you like, or use the separate **Manga Downloader** program, which saves them there for you and includes a `meta.json` in each zip (title, tags, likes) that the reader shows and searches.

---

## 8. Good to know

- **Deleted means recycle bin.** Merging and page deletion use the recycle bin, so mistakes can be undone from there. Unzipping deletes the zip only after a successful unzip.
- **Back up the library** before the first run of *Convert images to WebP and fix page names* on a large library; it renames many files.
- **Page names matter.** Pages are shown in the order of the numbers in their file names, so keep names like `001`, `002`, ... (the WebP converter does this for you).
