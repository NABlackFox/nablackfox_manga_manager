# Manga Manager

A personal tool for keeping a **local manga library** tidy and reading it in your browser.

It has two parts that share one library folder, and it never connects to any website:

- **Terminal side** (the *Manager*): collects downloaded zips, unzips, merges, edits chapters, deletes pages, converts images to WebP.
- **Web side** (the *Reader*): a private reader that runs only on your own computer. Library, search, bookmarks, reading progress, a page/scroll reader.

Nothing is uploaded anywhere. The reader listens on `127.0.0.1` only, so no other device can reach it.

Downloading zips is **not part of this program**. There is a separate, optional program for it (*Manga Downloader*, its own folder and its own key). You can use this one without it: zips you get any other way work the same.

---

## 1. Requirements

- Python 3.10 or newer
- A terminal (Windows Terminal / PowerShell is what it was made for; it also runs on macOS and Linux)
- These Python packages:

```bash
pip install pillow python-dotenv prompt_toolkit send2trash
```

| Package | Used for |
|---|---|
| `pillow` | converting images to WebP, reading image sizes, making thumbnails |
| `python-dotenv` | reading the `.env` settings file |
| `prompt_toolkit` | the interactive menus and author picker in the terminal |
| `send2trash` | sending deleted folders and pages to the recycle bin instead of erasing them |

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
│   │   ├── meta.json                   <- optional: title, tags, likes ... (see 6.8)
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
- **`meta.json`** (optional) sits next to the pages and holds the gallery information (saved by the Manga Downloader): title, Japanese title, tags, likes, upload date. The reader shows it and searches it (6.8). A manga without one works exactly as before. A **merged** manga has a different form of the same file: instead of one `id` it lists the ids of all its chapters (see 6.8).
- **Hidden folders** (names starting with a dot) are ignored everywhere.

Files the program creates next to `main.py` (safe to delete; they just reset what they remember):

| File | What it remembers |
|---|---|
| `reader_progress.json` | the page you reached in each manga, and when |
| `bookmarks.json` | your bookmarks (which page of which manga) |
| `webp_converted.json` | which folders the WebP converter already finished |
| `favorites.json` | your favorites (the heart) |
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

Starts the web reader on a free local port, opens your browser at it, and keeps it running. **Press Enter in the terminal to stop it** and go back. (The address changes each time, but your progress and bookmarks are stored in files, so nothing is lost.)

### 5.2 Manager: choosing an author

- Type an author name (Tab completes it) and press Enter to open that author's menu.
- Type `admin` to open the Admin menu.
- Enter on an empty line refreshes the list. `Esc` goes back to the start menu. `Ctrl+C` exits.

### 5.3 Author menu (works on the chosen author's folder)

| # | Function | What it does |
|---|---|---|
| 1 | **Unzip manga** | Finds every `.zip` in the author folder that is not unzipped yet and unzips each into a folder with the zip's name (a single wrapper folder inside the zip is removed). A zip is deleted only after it unzipped successfully; failed zips are kept so you can try again. Before unzipping, every zip is **checked**: it may hold only page images (whose real bytes must be an image; a JPEG saved as .png is fine) and one `meta.json` that is valid, well-formed and belongs to the gallery in the zip's name. Anything else (programs, scripts, links, password protection, paths that escape the folder, absurd sizes) is refused, nothing is unzipped, and the zip is kept untouched. Asks before doing anything. |
| 2 | **Merge manga** | Pick several chapter folders **in the order you want**. Copies all pages into one new folder, numbered continuously from `001`, and marks the first page of every chapter (`001-chapter1`, `0xx-chapter2`, ...). The folder name is built from the first chapter's name plus `Chapters 1-N` (`nhentai-123 - [Artist] Title` becomes `[Artist] 123 Title Chapters 1-N`; any other name is kept as it is). It also writes a `meta.json` in the new folder with the ids of all the chapters and the tags of the first one (see 6.8). The source folders go to the recycle bin only after the copy is checked and that file is saved. Warns if the output folder already exists. The same merge service is also used by the web library's Merge mode. |
| 3 | **Edit Merged Chapters** | Opens the sub-menu below. |
| 4 | **Edit chapter marker** | Pick a merged folder, a chapter number and the page where that chapter should start. Shows the exact file renames first, asks to confirm, and rolls everything back if a rename fails. This is how a wrong marker is fixed. |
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
| 1 | **Grab zip file** | Scans `ZIP_SOURCE_FOLDER` for downloaded `nhentai*.zip` files, works out the author from the file name (the `[Group (Artist)]` part), and matches it to your author folders. Shows the full plan (matched / not matched) and moves the zips only after you confirm. **Right after moving, the zips just moved are unzipped automatically** (with the same safety check as *Unzip manga*); a zip that fails the check stays in the author folder untouched. For unmatched authors it offers to create a new author folder (zips are **not** moved then; run it again afterwards). |
| 2 | **Grab zip file (manual mode)** | You pick the zips by hand, pick the author by name, confirm, and they are moved and unzipped the same way. Repeats until you are done. |
| 3 | **Convert images to WebP and fix page names** | Goes through every chapter folder and does two things in order: (1) **type**: images that are not `.webp` are converted (an existing `.webp` is left alone, animated images are skipped); (2) **naming**: if the pages are not already `001.webp`, `002.webp`, ... (same digit count, at least 3) the whole folder is renamed that way in reading order, keeping any `-chapterN` marker on its page. Pages are renamed in two steps and everything is undone if one fails. Images directly in an author folder are converted but never renamed. Finished folders are remembered in `webp_converted.json`; delete that file to make it check everything again. |

---

## 6. Web functions (the reader)

### 6.1 Library (home page)

- Authors listed in sections with a **letter bar** (A–Z, `#`) to jump around. Each author shows one row with **Show more / Show less**.
- **Continue reading** row: the manga you are in the middle of, newest first. Clicking one resumes at the exact place you stopped. It hides while you search or filter, and finished manga are left out.
- **Search** (press `/`): filters across the whole library by title, author, tags and more (see 6.8 for tags, `-tag:`, `pages:>30` ...). `Enter` with exactly one match opens it. `Esc` clears.
- **Tags** button (or press `t`): a panel with every tag in the library and how many manga have it. Click a tag to show only manga that have it, click again to hide the ones that do, once more to clear it. It just edits the search box, so you can also type or edit the filter by hand.
- **Filter buttons**: All, Unread, In progress, Finished. Your choice is remembered.
- **Random** button (or press `r`): opens a random manga from what is currently shown (pick *Unread* first to get a random unread one).
- Each card shows the title from `meta.json` (the folder name when there is none), the page count, the likes (`♥ 13.5K`), a progress bar, a **Finished** badge when you reached the last page, and a star to **bookmark**. A bookmarked card shows where, for example `★ Chapter 3 · page 45`.
- `/?q=something` opens the library already filtered.

### 6.2 Author page

Same cards, filters, search and random button, limited to one author. **Merge mode** adds a browser interface for the merge operation: select at least two manga, the selection order becomes the initial chapter order, and the up/down controls let you adjust it. Preview the output folder and page count before confirming. After the merge is verified, the source folders are moved to the recycle bin. The terminal remains available for all other management functions.

### 6.3 Manga page

- Cover, author, the title and Japanese title, facts (pages, chapters, ID, likes, upload date, scanlator) and your **progress meter**.
- **Tags**, grouped as Groups, Parodies, Categories, Languages and Tags. Click any tag to see every manga with it. (Only for manga that have a `meta.json`.)
- **Start reading** / **Continue from page N**, and **From the start**.
- **Bookmark** star: bookmarking from here marks the **first chapter**. The button shows what is marked.
- **Go to bookmark**: opens the reader on the bookmarked page.
- **Mark as finished**: moves your saved place to the last page (asks first if you have progress).
- **Mark as unread**: forgets your saved page (bookmarks are kept).
- **Delete**: moves the manga folder to the recycle bin after you confirm, and forgets its saved place and bookmark. The same button (a trash icon, shown when you hover a cover) is on every manga card in the library, author pages and bookmarks, so you can remove duplicates while looking at thumbnails.
- **Page preview**: thumbnails of the pages, **Load 10 more** or **Load all** (images load as you scroll).
- **Search all manga** box (press `/`) that jumps to the library with the results.

### 6.4 Reader

- **Page mode** (one page at a time; click the left half to go back, the right half to go forward) and **Scroll mode** (a long vertical strip). Switch with `m`.
- **Chapter dropdown** and previous / next chapter buttons.
- **Fit screen / Fit width** (`w`) and **wider / narrower** (`+` / `-`).
- Fullscreen (`f`), and a top bar that hides itself (`h` locks it hidden). A thin progress line shows how far you are.
- **Info** button (`i`): title, facts and tags of the manga you are reading (only when it has a `meta.json`). A tag opens the filtered library in a new tab, so the reader keeps your place.
- Your position is **saved automatically** as you read.
- **Bookmark this page** (`b`): marks the page you are on. Click again on that page to remove it; click on another page to **move** the bookmark there. The star is filled on the bookmarked page and outlined when the bookmark is elsewhere.
- **+ Chapter** (`c`): starts a new chapter on the page you are reading (details below).

**+ Chapter rules** (for merged folders whose pages are numbered like `001.webp`):

- No chapter markers yet: the first page becomes Chapter 1 and the current page Chapter 2 (just Chapter 1 if you are on the first page).
- Markers already exist: the current page becomes *last chapter number + 1*, and only if it comes **after** the last chapter's start.
- A popup shows exactly which pages will be renamed and asks you to confirm. Only page file names change, never the folder name.
- It refuses (with a message) if the page already starts a chapter, comes before the last marker, is not numbered like `001.png`, or its number exists twice. A wrong marker can only be fixed from the terminal (*Edit chapter marker*).
- Note: if the folder name says `Chapters 1-X` and you add chapters beyond `X`, the name stays as it is. The terminal tools count the new chapters anyway, and *Add New Chapters* / *Add Missing Chapter* correct the name the next time you use them.

### 6.5 Bookmarks page

- Everything you bookmarked, with the marked chapter and page on each card.
- Clicking a card opens the reader **on the bookmarked page**.
- Filter box (press `/`), with the same search language as the library (6.8). The star on a card removes the bookmark (and brings it back as the first chapter if clicked again).
- A small counter next to **Bookmarks** in the top bar shows how many you have.


### 6.5b Favorites

Bookmarks are for what you plan to read or where you stopped. **Favorites** (the heart) are separate: manga you want to keep and check again later.

- **Heart button** on every manga card (hover a cover; always shown on touch screens and on favorites), on the manga page (*Add to favorites*), and in the reader (`v`).
- **Favorites page** (`/favorites`, *Favorites* in the top bar with a counter): all your favorites, newest first, with the same filter box as the library. An un-hearted card stays dimmed until you reload, so a slip can be undone.
- **Library filter:** the *Favorites* chip next to *All / Unread / In progress / Finished* shows only favorites (it is remembered).
- Stored in `favorites.json` next to `main.py`. Deleting a manga removes it from favorites too. Favorites and bookmarks are independent: a manga can be both.

### 6.6 Everywhere

- Press `?` on any page to see the keyboard shortcuts for that page.
- Footer link **Clear all reading progress**: forgets the progress of every manga (asks first; bookmarks are kept).

### 6.7 Keyboard shortcuts

| Where | Key | Action |
|---|---|---|
| Library | `/` | search |
| Library | `Enter` | open the match (when one is left) |
| Library | `Esc` | clear the search |
| Library | `r` | random manga |
| Library | `t` | show / hide the tag filter |
| Manga page | `/` | search all manga |
| Bookmarks | `/` | filter bookmarks |
| Reader (page mode) | `←` `→`, `PageUp` `PageDown`, `Space` | previous / next page (Shift+Space goes back) |
| Reader (page mode) | `Home` `End` | first / last page |
| Reader | `p` `n` (or `[` `]`) | previous / next chapter |
| Reader | `b` | bookmark this page |
| Reader | `i` | info: title, facts, tags |
| Reader | `c` | start a new chapter on this page |
| Reader | `m` | page mode / scroll mode |
| Reader | `w` | fit screen / fit width |
| Reader | `+` `-` | wider / narrower |
| Reader | `f` | fullscreen |
| Reader | `h` | lock the top bar hidden |
| Any page | `?` | show / hide the shortcut list |

### 6.8 Search language and `meta.json`

The search box on the library, author and bookmarks pages understands these. Several words can be combined; **all** of them must match.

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

- **Bookmarks and progress are different things.** Progress is where you stopped reading (automatic). A bookmark is a page you marked on purpose. Resetting progress never removes bookmarks.
- **Nothing expires.** Progress and bookmarks stay in their files until you change them; there is no timeout. Use *Mark as unread*, or *Clear all reading progress* in the footer, to reset.
- **Deleted means recycle bin.** Merging and page deletion use the recycle bin, so mistakes can be undone from there. Unzipping deletes the zip only after a successful unzip.
- **Back up the library** before the first run of *Convert images to WebP and fix page names* on a large library; it renames many files.
- **Page names matter.** Pages are shown in the order of the numbers in their file names, so keep names like `001`, `002`, ... (the WebP converter does this for you).
