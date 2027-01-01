# Manga Manager

Keeps a **local manga library** tidy. You manage it in your browser or in the terminal. It runs only on your own computer: no other device can open the pages, and nothing connects to the internet until you press **Connect** on the optional [Download page](#download-search-and-download).

![The library page](docs/images/library.png)

There are two ways to use it. They share one library folder and the same code, so both do exactly the same thing:

- **In the browser** ("Browser"): search and manage with buttons.
- **In the terminal** ("Manager"): the same functions with menus.

*(The manga in these pictures are made up.)*

**Contents**

- [Quick start](#quick-start)
- [Using it in the browser](#using-it-in-the-browser)
- [Using it in the terminal](#using-it-in-the-terminal)
- [Reference](#reference): [folders and file names](#folders-and-file-names), [search language](#search-language), [keyboard shortcuts](#keyboard-shortcuts), [meta.json](#metajson), [good to know](#good-to-know)
- [Changing and extending the program](#changing-and-extending-the-program)

---

## Quick start

You need **Python 3.10 or newer**. The commands below are for Windows.

**1. Install** (once). Open a terminal in the folder with `main.py`:

```bash
py -m pip install -r requirements.txt
```

**2. Say where your manga are.** Create a text file named exactly `.env` (with the dot, no `.txt`) next to `main.py`, with your own two folders in it:

```env
MANGA_ROOT=D:\Manga
ZIP_SOURCE_FOLDER=C:\Users\YourName\Downloads
```

| Setting | What it is | If you leave it out |
|---|---|---|
| `MANGA_ROOT` | Your library: one folder per author inside it | a folder `manga` next to `main.py` |
| `ZIP_SOURCE_FOLDER` | Where your browser or another program saves zips. They are only taken from there | your own `Downloads` folder |
| `DOWNLOAD_FOLDER` | Where the [Download page](#download-search-and-download) saves its zips. **Grab zip files** looks in both folders | your own `Downloads` folder |
| `NHENTAI_API_KEY` | Optional, only for the [Download page](#download-search-and-download) | that page cannot connect, everything else works |

**3. Start.**

```bash
py main.py            # asks: 1 = Browser, 2 = Manager (terminal)
py main.py web        # opens the library in your browser straight away
py main.py manage     # opens the terminal menus straight away
py main.py -h         # help
```

While the browser side is open, the terminal has to stay open too. **Press Enter or Esc in the terminal to stop it.** The address is a different one every time.

<details>
<summary><b>macOS and Linux</b></summary>

Use `python3` instead of `py`, and paths such as `/home/yourname/manga`:

```bash
python3 -m pip install -r requirements.txt
python3 main.py
```

The program was made for Windows Terminal / PowerShell, but runs there as well.
</details>

<details>
<summary><b>Something does not work</b></summary>

- *Library folder not found*: the `MANGA_ROOT` path is wrong, or the folder does not exist yet. Create it or fix the path, then restart the program.
- `ModuleNotFoundError`: run the install command again. This can happen after updating the program or Python.
- **No quotes** around the paths in `.env`. If you do want quotes, use forward slashes (`"D:/Manga"`): inside quotes, a backslash followed by a letter such as `\n` is read as a special character.
- `~` works (for example `~/manga`).
- These spellings are all accepted: `web`, `-web`, `--web`, `-w`, and the old name `read`, `-read`, `--read`, `-r`; `manage`, `manager`, `-manage`, `--manage`, `-manager`, `--manager`, `-m`.
</details>

<details>
<summary><b>What is installed, and how to keep it inside this folder</b></summary>

| Package | Used for |
|---|---|
| `pillow` | converting images to WebP, thumbnails |
| `python-dotenv` | reading the `.env` file |
| `prompt_toolkit` | the menus and the author list in the terminal |
| `send2trash` | moving deleted things to the recycle bin instead of erasing them |

The install command adds them for all your Python programs. To keep them separate, use a virtual environment:

```bash
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

Then always start the program with the last line. To undo it, delete the `.venv` folder.
</details>

---

## Using it in the browser

| I want to ... | Go to |
|---|---|
| find a manga | [Library](#library-find-a-manga) |
| filter by tag | [Search by tag](#search-by-tag) |
| put downloaded zips into the library | [Admin](#admin-get-new-manga-into-the-library) |
| search the site and download new manga | [Download](#download-search-and-download) |
| put several parts into one manga | [Author page](#author-page-merge-manga) |
| see the facts and tags of a manga, fix chapters, look at pages, delete | [Edit page](#edit-page-one-manga) |

The top of every page has the same menu: **Library**, **Download** and **Admin**. The box next to it searches your library from anywhere. Press `?` on any page to see its keyboard shortcuts.

### Library: find a manga

The first page (picture at the top). Every author has a row of manga; **Show more** opens the rest, and the letters at the top jump to an author.

- **Search** (`/`): type a word from a title, an author or a tag. `Enter` opens the manga when only one is left, `Esc` clears the box. [Much more is possible](#search-language).
- **Delete**: move the mouse over a cover and press the trash icon. It asks first, and the folder goes to the recycle bin. Handy for removing duplicates while looking at the covers.

A card shows the title, the number of pages and the likes (`♥ 13.5K`). Without a `meta.json` it shows the folder name.

An image that lies directly in an author folder is shown as a small picture next to the author's name, here and on the author page.

### Search by tag

![The tag panel, filtered by "space"](docs/images/tags.png)

1. Press **Tags** (or `t`). You see every tag and how many manga have it.
2. Click a tag: only manga **with** it are shown.
3. Click it again: only manga **without** it are shown. A third click clears it.

You can combine several tags. The panel only writes into the search box, so you can also type there yourself. An address like `/?q=tag:space` opens the library already filtered.

### Admin: get new manga into the library

![Admin: four downloaded zips, three with a known author](docs/images/admin.png)

Press **Admin** at the top of any page.

**Grab new zips**

1. Download the zips as usual. The list shows every `nhentai*.zip` in your download folders and the author folder it will go to.
2. Check the names in the boxes. To choose another author, type or pick one.
3. A zip without a folder? Press one of the suggested names, or **Another name…** for any name you like. It is filled in for all zips of that author.
4. Press **Move**. Nothing is moved before that. The zips are not unzipped yet; they now wait under **Unzip manga**.

**Unzip manga** lists the zips that sit in author folders. Tick what you want and press **Unzip**. An author page also shows an **Unzip** button when that author has some.

**Convert to WebP and fix page names** goes through the whole library, turns other images into WebP and names the pages `0001`, `0002`, ... Folders that are done are remembered and skipped the next time. [What it does exactly](#good-to-know).

**Check chapter names** finds manga whose folder name does not fit their chapters, for example `Chapters 1-3` with four chapters in it. Press **Check the library**; that only looks. Then tick what you want and press **Rename**. Only the `Chapters 1-N` part is changed or added.

- A name that counts **more** chapters than are marked is not ticked for you: maybe the name is right and a marker is missing.
- Broken markers (a chapter is missing, marked twice, or in the wrong order, also sub chapters) are only shown, with a link to the Edit page. Fix the markers there and check again.

**Find duplicates** lists manga that are in the library twice, next to each other, with cover, pages, likes and language:

- **Same number**: the same gallery is in two folders, also when it is a chapter of a merged manga.
- **Same title**: two manga of one author with the same title. `[ ]`, `{ }` and `( )` do not count, except a `( )` with a number in it, such as `(Part 2)`. Two different languages are not duplicates.

Looking changes nothing and nothing is chosen for you. **Delete** asks first and moves that folder to the recycle bin. A number of a chapter that you [replaced](#replace-a-chapter) stays with the merged manga, so its old version is shown here too when it is still in the library.

**Fill in manga info** gets the title, tags, likes and date of manga that you already have from the site and saves them in their [meta.json](#metajson). Useful for manga without a `meta.json`, and for new uploads that had no artist tag yet when you downloaded them.

1. Press **Connect** on the [Download page](#download-search-and-download).
2. Choose manga without tags, manga without an artist or group tag, or all manga of one author. Press **Look**: it says how many there are and how long it takes. Nothing is changed or asked yet. With `-has:tags` in the search box of the library you can see the manga without tags.
3. Press **Start** and leave the page open. It asks for at most 8 manga a minute and shares the limit with your searches, so it slows down while you search. **Stop** ends it after the current manga. What is done is saved, and the next **Look** only finds the rest.

- Chapters and everything else in the `meta.json` stay. A broken file is left alone.
- A merged manga only gets the tags and the date of its first chapter, because the title and the likes would be wrong for the whole book.
- The gallery number comes from the `meta.json` or the folder name (`nhentai-<id> ...`). Without one, nothing can be asked.
- The next WebP conversion looks at these folders again, which changes nothing in them.

Long work shows a progress bar and a **Stop** button. Stopping is always safe, and you can close the page meanwhile. Only one change runs at a time, and pressing Enter in the terminal waits until the current step is finished.

<details>
<summary><b>How a zip is checked before it is unzipped</b></summary>

A zip may only hold page images and one `meta.json`. The images must really be images (a JPEG saved as `.png` is fine), and the `meta.json` must be valid and belong to the gallery number in the zip's name. Anything else is refused: programs, scripts, links, passwords, paths that lead out of the folder or to another drive, names with a special meaning in Windows (`CON.png`, `note.txt:001.png`), two files with the same name, absurd sizes. Then nothing is unzipped and the zip stays where it is.

After unzipping, every picture is opened completely. If one is broken or incomplete, the message names it, the new folder is removed and the zip stays: download it again. (Of an animated GIF only the first picture is checked.)

A zip is deleted only after it was unzipped successfully.
</details>

### Download: search and download

Search nhentai.net, tick what you want and download the zips. It replaces the separate *Manga Downloader*.

1. Make an API key in your account settings on the site, and add the line `NHENTAI_API_KEY=your key` to the `.env` file. Restart the program.
2. Press **Download** at the top of any page, then **Connect**. The site often drops a connection, so it tries up to 6 times, about 35 seconds at most. **Cancel** stops it.
3. Choose **Artist**, **Group** or **Any text**, type the name and press `Enter`. Under it you can choose the order (newest first, or the most popular of all time, this month, this week or today) and the language. **Load more** shows the next ones. **Search the site** on an author page fills in the name for you.
   To find somebody new, press **Show recent** instead, see [Recent manga](#recent-manga). For new manga by the authors you have, press **New from my authors**, see [there](#new-from-my-authors).
4. A click on a manga opens its [preview](#preview). **In library** and **Zip waiting** mark what you already have, also the chapters of merged manga. A ★ with a name means that this author has a folder in your library. The flag shows the language: English, Japanese or Chinese.
5. Tick the circle on a cover, or press **Select all new**, then **Download**. The zips go to `DOWNLOAD_FOLDER`.
6. Afterwards, **Admin > Grab zip files** moves them to their authors, see [Admin](#admin-get-new-manga-into-the-library).
7. Press **Disconnect** when you are done. Closing the program does that too.

**Like on the site**, the last choice next to the search box, is for searching by tags. What you type is the search itself, in the language of the site:

| Type | Finds |
|---|---|
| `tag:glasses`, `tag:"school uniform"` | manga with this tag. Names of more than one word need quotes |
| `artist:` `group:` `parody:` `character:` `category:` `language:` | the same for the other kinds of tags |
| `-tag:glasses`, `-word` | everything without it |
| `word`, `"some words"` | words in the title or a tag |
| `pages:>20`, `favorites:>=100`, `uploaded:<7d` | number of pages, likes, and how long ago it was uploaded |

After two letters it suggests tags: click one, or use the arrow keys and `Enter`. While you type a name of two words, start with the quote, like `tag:"school u`. The order, the language and **Hide tags** count here too, but a `language:` you type goes before the chosen language. The suggestions are the only thing sent to the site without a click: while you are connected, what you type for a tag is sent after a short pause. They are not stored anywhere, and at most 20 a minute are asked for, apart from the searches.

**Hide tags** takes names or tag numbers, with commas in between. The site leaves out the named ones itself, so only the ones hidden by number or by the blacklist of your account are counted as hidden.

The same search is remembered for 10 minutes, and at most 12 searches, pages of recent manga and previews a minute go to the site (together with [Fill in manga info](#admin-get-new-manga-into-the-library) and [New from my authors](#new-from-my-authors)), so it has no reason to block you. Covers and preview pictures are only kept in memory (100 MB at most) and are gone when the program stops; none is saved on the disk.

#### Recent manga

**Show recent** lists the newest manga of the whole site, in all languages or only in English, Japanese or Chinese. The order next to it is only for searches. **Load more** goes on where the list ends: 100 at a time, or 25 with a language or a hidden tag name.

1. Click a manga that looks interesting. Its [preview](#preview) opens.
2. Click the artist or the group at the top of the preview to see everything they made, in all languages and the newest first.
3. **Back to ...**, or the Back button of the browser, returns to the same place in the list. This also works over several steps, and for normal searches. What you ticked stays ticked.

**Only my authors** hides everything that is not by an author with a folder in your library. **Load more** then looks further, and the count says how many manga were looked through. For the newest manga this choice is remembered.

A line in the list shows where it began the last time, so you know where you can stop. It is remembered for every language, in your browser.

<details>
<summary><b>How an author is recognised</b></summary>

- By the artist tag that most manga in the author folder have. When they have no artist in common, the group tag that most of them have. When several tags fit, the one with the same name as the folder is used.
- A manga without such a tag, which is common for new uploads, is recognised by its title, with the same rule as **Grab zip files**.
- Nothing more is asked from the site for this. The author's manga need a `meta.json` for the first rule.
</details>

The lists are gone when the page is loaded again or closed.

#### New from my authors

**New from my authors** asks the site for every author in your library, one after the other, and shows what you do not have. Use it when you have not looked at the recent manga for a while. The language and **Hide tags** count here too.

- It shows what is **newer** than the newest manga you have of that author. Switch off **Only newer ones** to see the older ones too, for example when you left one out. Zips that wait are not shown.
- It asks for at most 8 authors a minute, so 100 take about 13 minutes. You can use the page meanwhile, also search and open previews, but leave it open. **Stop** ends it after the current author and **Go on** continues, also after a broken connection.
- An author is asked for by the artist or group tag of their manga, see *How an author is recognised* above. Authors without such a tag are named at the end; [Fill in manga info](#admin-get-new-manga-into-the-library) can get the tags.
- New uploads often have no artist tag for a while. These are not found here, only by their title with **Show recent**.
- Only the newest 25 of every author are looked at. When all of these are newer than yours, the author is named at the end.

#### Preview

Shows the small pictures of all pages and the tags in a window over the results, to see what is in a manga before you download it. It is for choosing, not for reading: there are no big pictures.

- A click on an **artist** or a **group** at the top searches for that name. When the site has no tag for one of them, which is common for new uploads, the names in the `[ ]` of the title are shown as **From the title**. These search for **Any text**.
- Below are the date, the likes and the tags. A click on a **tag** adds it to **Hide tags** and strikes it through: from the next search on, manga with it are left out. A second click takes it out again. The results behind the preview stay as they are.
- **Select for download** does the same as the circle on the cover.
- **Open on the site** opens the manga there, in a new tab. Ctrl-click or the middle mouse button on a cover does that too.
- **Close**, `Esc`, a click outside or the Back button of the browser closes it. The results are still there, at the same place.
- The pictures load while you scroll. Opening the same preview again asks the site for nothing new.

**The list of downloads**

- Two run at the same time, never more. The site allows 5 downloads in 5 minutes, so the next one waits and shows a countdown. That makes about 60 in an hour. The program forgets this count when it is restarted, so right after a restart the site may still say that it was too much.
- **Stop** ends the running ones at once and deletes their unfinished files. They keep their place and start from the beginning after **Resume**. Disconnect does the same.
- When the site says there were too many requests, the running downloads still finish and the waiting ones pause. Wait, connect again and press **Resume**.
- A download that broke is deleted and waits for **Try again**. When the connection broke, the waiting ones pause too.
- **Clear saved** and **Clear failed** only tidy the list, no file is touched. The list is gone when the program stops.
- A zip gets its name only after it was checked: a whole zip with nothing but page images and a `meta.json`. Until then it is called `nhentai-... .unfinished`. What a crash leaves behind is deleted at the next start, and nothing else in that folder.

<details>
<summary><b>What happens with the API key</b></summary>

The key is like a password: never put it in a chat, a screenshot or a shared folder.

- The servers of the covers, the previews and the zips never get it. A download link to any other website is refused. Only servers of the site are ever asked, and only real pictures are passed on to your browser.
- It is only sent to `nhentai.net`, always encrypted, and only after the certificate of the site was checked. If the certificate is wrong, nothing is sent and the page says so.
- It is never passed on when the site redirects to another address.
- It is not in any page, message or log. The `.env` file is not part of git.
- Nothing connects by itself. Other websites open in your browser cannot press Connect.
- When the site says there were too many requests, Connect stays off until the time it asked for is over.
- The site sees your IP address and which account the key belongs to. That cannot be avoided.
</details>

### Author page: merge manga

![Merge mode with three parts selected](docs/images/merge.png)

Click an author's name to see only their manga. **Search the site** opens the [Download page](#download-search-and-download) with the name filled in. The name is the artist in the first `meta.json` on the page, or the group when there is no artist. The folder name is never used.

To put several parts into one manga:

1. Press **Merge mode**. A click on a manga now selects it instead of opening it (Ctrl-click still opens it in a new tab).
2. Click the parts in the order you want to read them. The covers show the number of each part, and the bar at the bottom shows the order as a list: drag the rows to change it, or use `Tab` and the arrow keys. **×** takes one out.
3. Press **Merge**. The question shows the new folder name and the number of pages. Nothing is changed before you confirm.

The pages are copied into one new folder and numbered from `0001`. Every part becomes a full chapter; a part that already has [sub chapters](#sub-chapters) keeps them. The old folders go to the recycle bin only after the copy was checked. If something fails, the half-made folder goes to the recycle bin and your old folders stay as they were. A folder that already exists and is not empty is never merged into.

### Edit page: one manga

Click a manga in the library. Everything about it is on this one page.

At the top are the cover, the title, the folder name when it is different, and the facts. **Tags** opens the list of tags; click one to see every manga that has it. **Delete this manga** moves the whole folder to the recycle bin (it asks first).

Below that are the buttons **Chapters**, **Re-arrange chapters** and **Replace a chapter**. Each opens its tool, and the same button closes it again; the browser remembers which one was open. Only the buttons that make sense for this manga are there. A red **!** on **Chapters** means that something is wrong with the chapter starts; hold the mouse over it to see what. Under the buttons are all the pages.

![Edit: where chapters start](docs/images/edit-chapters.png)

**Fix where a chapter starts:** press **Chapters**, type another page number next to the chapter and press **Move** (or **Set** when it has no start yet).

#### Sub chapters

An extra between two chapters does not have to count as a full chapter. It can be a **sub chapter** of the chapter before it: 2.5, then 2.6, up to 2.9. The folder name counts only the full chapters.

Merging makes every part a full chapter, so this is where you correct it. Press **Make sub chapter** next to the chapter, or click any page of the chapter and use [**Edit chapter**](#pages-look-closely-edit-chapters-delete) in the bar at the bottom:

| | Chapters | Folder name |
|---|---|---|
| after merging | 1, 2, 3, 4, 5 | `Chapters 1-5` |
| make chapter 3 a sub chapter | 1, 2, 2.5, 3, 4 | `Chapters 1-4` |
| make the new chapter 3 a sub chapter too | 1, 2, 2.5, 2.6, 3 | `Chapters 1-3` |

**Make full chapter** goes the other way: 2.5 becomes 3 and the later chapters move up. The first chapter is always a full one, and a chapter that has sub chapters of its own cannot become one.

#### Prologue

A part before chapter 1 can be the **prologue**, chapter 0. Switch the bar at the bottom to **Edit chapter**, click the **first page** and press **Make this the prologue** (afterwards the button is **Make this chapter 1**):

| | Chapters | Folder name |
|---|---|---|
| no chapters yet | 0, up to the end of the manga. The next chapter you start is 1 | stays |
| after merging: 1, 2, 3, 4 | 0, 1, 2, 3 | `Chapters 1-4` becomes `Chapters 1-3` |
| the same once more | 1, 2, 3, 4 | `Chapters 1-4` again |

The folder name does not count the prologue. There is only one, and it has no sub chapters. When you merge, a prologue stays one only in the first folder; anywhere else it becomes a full chapter.

#### Pages: look closely, edit chapters, delete

![Edit: three pages selected for deletion](docs/images/edit-pages.png)

**Look closely:** press the magnifier on a page to see it as a big picture. Click the picture for its full size, click again to fit it to the screen. The big picture has the buttons **Start chapter here** and **Delete this page**, only for this page. `Esc` closes it.

The bar at the bottom stays on the screen while you scroll. Its switch has two sides: **Delete**, which is on when you open the page, and **Edit chapter**.

**Edit chapter:** click one page. The bar shows which chapter it is in and where that chapter starts.

- **Start chapter here** starts a new chapter on this page.
- **Make chapter 3 a sub chapter** (or **a full chapter**) changes the chapter this page is in, see [Sub chapters](#sub-chapters). It is not shown when the chapter cannot change.

Afterwards you are still at the same page. To move the start of a chapter, use the list under **Chapters**.

<details>
<summary><b>What "Start chapter here" does exactly</b></summary>

It works for every manga whose pages are numbered like `0001.webp`. A question lets you choose **Full chapter** or **Sub chapter** and shows what will happen before anything is changed.

A full chapter:

- No chapters yet: page 1 becomes chapter 1 and this page chapter 2.
- This is the first page: it becomes the [prologue](#prologue), or chapter 1 again if it is the prologue already. To mark page 1 as chapter 1 and nothing else, use **Set** under **Chapters**.
- This page is after the start of the last chapter: it becomes the next chapter.
- This page is inside an earlier chapter: the new chapter comes right after that one, and all later chapters move up by one. Sub chapters behind this page then belong to the new chapter.

A sub chapter belongs to the chapter this page is in: it becomes 2.5 in chapter 2, or 2.6 behind 2.5. Later sub chapters of chapter 2 move up. Without any chapters, page 1 becomes chapter 1 and this page 1.5. The prologue cannot have one.

For both:

- It refuses, with the reason, when the page already starts a chapter (except on the first page), stands before the first chapter, has no number, or its number exists twice. A wrong chapter start can be fixed under **Chapters**.
- The folder name follows: `Book Chapters 1-3` becomes `Book Chapters 1-4`, and a folder without that ending gets it (`Book` becomes `Book Chapters 1-2`). The rest of the name never changes. The name stays as it is when there is only one full chapter, when it already counts enough chapters, or when another folder has the new name; the chapter is added anyway.
</details>

**Delete pages:**

1. Leave the switch on **Delete** and click the pages. Shift-click selects everything in between. You can also type them: `2, 5-7`.
2. Press **Delete**. The question tells you what will happen, also when a chapter would lose all its pages.

The deleted pages go to the recycle bin, the rest is numbered from `0001` again, and chapters keep their start. Full chapters also keep their numbers; sub chapters are counted from .5 again.

#### Re-arrange chapters

Merged in the wrong order? Every manga with at least two chapters (sub chapters and the prologue count too) has the button **Re-arrange chapters**:

1. Drag the chapters into the order they should be read. While you move them they keep the names they have now; the ones you moved are colored. With the keyboard: `Tab` to a chapter, then the arrow keys. **Reset** goes back.
2. Press **Continue**. The question shows which chapter gets which number. Only after you confirm do they get their new numbers.

The chapter numbers stay where they are and the pages move between them. The folder keeps its name:

| | Chapter 1 | Chapter 1.5 | Chapter 2 |
|---|---|---|---|
| before | pages of A | pages of B | pages of C |
| 1.5 dragged above 1 | pages of B | pages of A | pages of C |

Pages before the first chapter stay in front. When a chapter has no start page, or the chapters are marked in the wrong order, the page says so; fix that first under **Chapters**.

**Adding a chapter:** [merge](#author-page-merge-manga) the manga with the folder of the new chapter. It comes last; if it belongs in the middle, drag it there. A part that belongs in front of chapter 1: drag it to the top, then make it the [prologue](#prologue). Merging counts the marked chapters, not the number in the folder name, so give an old merged manga without markers its chapter starts first.

#### Replace a chapter

For a better or longer version of one chapter (only for a merged manga, its name ends in `Chapters 1-N`):

1. Click the folder with the new version on the left and choose the chapter on the right.
2. Press **Continue**. The question shows the pages that are taken out and the pages that shift. The old pages and the folder go to the recycle bin.

Every change on this page is shown first, and undone if copying, renaming or saving fails. If the folder was changed somewhere else meanwhile (another tab, the terminal), the page asks you to reload instead, so a change can never hit the wrong page.

---

## Using it in the terminal

Start with `py main.py manage`. In all menus: press the number of a function, `Esc` goes back, `Ctrl+C` exits.

It is the same in every question: `y` or `n` without Enter, and **`Esc` goes one step back**, to the question before. `n` does the same, so you can correct a choice before anything is changed.

```text
  Authors (4)

  A
    Aoi Lantern (5)

  M
    Mori Teacup (6)

  P
    Paper Comet (4)

  S
    Sumi Fox (6)

  Author >
```

Type an author's name (Tab completes it) to open the **author menu**, or `admin` for the **Admin menu**. `web` opens the browser side. Enter on an empty line looks for new folders.

### Author menu

```text
  Author: Sumi Fox

  Contents (6 folders, 0 zips)

  nhentai-500184 - [Sumi Fox] Fox Wedding Season/
  nhentai-500401 - [Sumi Fox] Mountain Post Office 1/
  ...

  Functions

  1  Unzip manga
  2  Merge manga
  3  Edit Merged Chapters
  4  Edit chapter marker
  5  Delete pages
```

| Function | What it does | Same in the browser |
|---|---|---|
| **Unzip manga** | Unzips every zip in this author's folder, after [checking it](#admin-get-new-manga-into-the-library) | Admin |
| **Merge manga** | Puts several folders into one manga | Author page, Merge mode |
| **Edit Merged Chapters** | Opens the menu below | Edit page |
| **Edit chapter marker** | Changes the page where a chapter starts, also of a sub chapter (type `2.5`) or the prologue (type `0`). Making those is only possible in the browser, where you see the pages | Edit page |
| **Delete pages** | Deletes pages by number. Asks three times | Edit page |

**Choosing folders or pages:** type the numbers from the list, in the order you want: `3`, `1 4 2` or `5-9`. Press Enter on an empty line when you are done. You always see the plan before anything changes:

```text
  Merge order

  1. nhentai-500401 - [Sumi Fox] Mountain Post Office 1 (8 pages, 1 chapter)
  2. nhentai-500402 - [Sumi Fox] Mountain Post Office 2 (10 pages, 1 chapter)
  3. nhentai-500403 - [Sumi Fox] Mountain Post Office 3 (9 pages, 1 chapter)

  Output folder

  [Sumi Fox] 500401 Mountain Post Office 1 Chapters 1-3

  27 pages and 3 chapter(s) in total. After merging, the 3 source folder(s)
  are moved to the recycle bin.

  Continue? (y/n)
```

**Edit Merged Chapters** has its own menu:

```text
  1  Update Chapter  - replace a chapter with a longer or shorter version
  2  Re-arrange Chapters  - put the chapters in another order
```

For the new order, type all chapters as they should be read: `2 1 3`, or `5 1-4`. A range also has the sub chapters in it. To add a chapter, merge first and then re-arrange.

### Admin menu

```text
  1  Grab zip file
  2  Grab zip file (manual mode)
  3  Convert images to WebP and fix page names
  4  Check chapter names
```

| Function | What it does |
|---|---|
| **Grab zip file** | Finds the author of every downloaded zip, shows the plan, and moves them after you said yes. It does not unzip them: use **Unzip manga** in the author menu, or the Admin page for all authors at once. For zips without a folder it offers to create one, with a name from the file or **any name you type**. Zips with only a number in their name are asked one by one. `n` skips the zips of one author, `Esc` stops asking. After each new folder the remaining zips are matched again. A name you made up is not remembered for later zips |
| **Grab zip file (manual mode)** | You pick the zips and the author yourself. Also only moves them. Repeats until you are done |
| **Convert images to WebP and fix page names** | The same as in the browser. It asks once before it starts |
| **Check chapter names** | The same as in the browser. It asks once for the sure ones and once for names that count too many chapters |

---

## Reference

### Folders and file names

```text
Manga/                                  <- MANGA_ROOT
├── Mori Teacup/                        <- one folder per author
│   ├── author.webp                     <- optional: an image directly here is the author's picture
│   ├── nhentai-500310 - Some Title.zip <- a zip that waits to be unzipped
│   ├── nhentai-500303 - Another Title/ <- one manga
│   │   ├── meta.json                   <- optional: title, tags, likes, and where the chapters start
│   │   ├── 0001.webp
│   │   └── 0002.webp
│   └── [Mori Teacup] 500300 Clockwork Garden Chapters 1-3/    <- a MERGED manga
│       ├── meta.json                   <- says that chapter 2 starts on page 3
│       ├── 0001.webp
│       ├── 0002.webp
│       └── 0003.webp
└── Sumi Fox/
    └── ...
```

- **Pages** are numbered `0001`, `0002`, ... (more digits only for 10000+ pages) and shown in the order of their numbers. Names with fewer digits (`001`) are read just the same; **Convert to WebP and fix page names** or the next change of their pages gives them 4 digits.
- **Chapter markers** are saved in the [meta.json](#metajson). A folder without markers is one long chapter. Sub chapters are 2.5 to 2.9, the prologue is 0.
- **Old manga** have their markers in the page names: `003-chapter2.webp` means *chapter 2 starts on page 3*, `009-chapter2-5.webp` means 2.5, `001-chapter0.webp` is the prologue. They still work. The first change of their chapters or pages moves the markers into `meta.json` and gives the pages plain names.
- **Do not rename or delete pages by hand.** The markers know only the page number and do not move along. Use the Edit page.
- **Merged manga** have names that end in `Chapters 1-N`. The number of chapters is `N` or the highest marker, whichever is higher; sub chapters and the prologue do not count. The name is made from the first part: `nhentai-123 - [Artist] Title` becomes `[Artist] 123 Title Chapters 1-N`; any other name is kept as it is.
- **Hidden folders** (names that start with a dot) are ignored.

Two things are created next to `main.py`. Both are safe to delete; the program then only forgets what it remembered:

| File | What it remembers |
|---|---|
| `webp_converted.json` | folders the WebP conversion already finished |
| `.reader_cache/` | small preview pictures, so the library loads fast. The ones that were not shown for 30 days are deleted when the browser side starts |

### Search language

Works in the search box of the library and the author pages. Several words can be combined, and **all** of them must match.

| Type | It finds |
|---|---|
| `glasses` | the word in the folder name, a title, the author, scanlator, ID or any tag |
| `"paper boats"` | a phrase |
| `tag:glasses` | a tag that contains "glasses". With quotes, `tag:"glasses"`, only that exact tag |
| `artist:` `group:` `parody:` `character:` `language:` `category:` | the same, but only that kind of tag |
| `title:` `author:` `scanlator:` | only that field (`author:` is the author folder) |
| `-tag:school`, `-glasses` | everything **without** it. A minus works in front of anything |
| `pages:>30`, `pages:20-40`, `pages:<=12` | number of pages |
| `favorites:>1k` (or `likes:`) | likes. `k` = thousand, `m` = million |
| `year:2021`, `year:2019-2021` | year of the upload |
| `id:374818` | the gallery number. A merged manga is found by the number of **any** of its chapters |
| `has:meta`, `-has:meta` | manga with / without a `meta.json` |

Example: `tag:space -tag:school language:english pages:>20 favorites:>1k`

Capitals do not matter. A half-typed term such as `tag:` is ignored until it is complete. A prefix that is not in the list (such as `re:zero`) is searched as an ordinary word.

### Keyboard shortcuts

| Where | Key | Action |
|---|---|---|
| Library, author | `/` | search |
| | `Enter` | open the match (when one is left) |
| | `Esc` | clear the search |
| | `t` | show / hide the tags |
| Edit page, Admin | `/` | search the library |
| Download | `/` | search the site |
| Every page | `?` | show / hide the shortcuts |

### meta.json

An optional file next to the pages with the title, tags, likes and upload date. The browser side shows and searches it. A manga without one works just as well.

Read from it: `id`, `title.english` / `title.japanese` / `title.pretty`, `upload_date`, `num_favorites`, `scanlator` and `tags` (each with a `type` and a `name`). The number of pages is counted, not read. Because the file comes from the internet, every value is checked and shortened and only shown as plain text. A broken file, or one over 2 MB, simply counts as "no information".

**Chapters** are saved in a block of their own, `manga_manager`. The rest of the file stays as it was:

```json
{
  "id": 374818,
  "title": {"english": "..."},
  "manga_manager": {
    "chapters": [{"chapter": 1, "page": 1}, {"chapter": 2, "page": 9}, {"chapter": 2.5, "page": 17}]
  }
}
```

- `"chapter": 0` is the prologue.
- A manga without a `meta.json` gets a small one with only this block when its first chapter is marked.
- When the block is there, it counts, and markers in file names do not.
- **Deleting the file, or replacing it with a fresh one from the site, deletes the chapters.**
- A broken `meta.json` is never overwritten: chapters cannot be changed until it is repaired or deleted.

A **merged manga** gets a file of its own with the numbers of all its chapters:

```json
{"id": 500300, "ids": [500300, 500301, 500302], "tags": [], "upload_date": 1632817586}
```

<details>
<summary><b>Details about merged manga</b></summary>

- `ids` holds the gallery number of every chapter, `id` is the first one. `id` may also be a list, and `ids` alone is fine; all of these are read.
- A chapter without a `meta.json` still counts: its number is read from its folder name (`nhentai-<id> ...`).
- **Tags are not merged.** They are copied from the first chapter that has any. Title and likes are left out, so a merged manga shows its folder name.
- Replacing a chapter adds the new numbers, and creates the file if there was none. A number is never removed, so the downloader will not offer a replaced version again.
- If the file cannot be saved, nothing goes to the recycle bin, so no number is lost.
</details>

### Good to know

- **Deleted means recycle bin.** Manga, pages and the old folders after a merge can all be restored from there. Only two things are really deleted: a zip after it was unzipped successfully, and an original image after its WebP version was checked.
- **Back up the library** before the first *Convert to WebP and fix page names* on a large library, because it renames many files.
- **What the conversion does:** (1) images that are not WebP are converted; an existing WebP file is left alone and animated images are skipped. Several images are converted at the same time (half of what your processor can do, at least 4 and at most 16), with a low priority, so other programs go first; (2) if the pages of a folder are not already named `0001`, `0002`, ..., the whole folder is renamed: pages that only miss zeros keep their number (`001` becomes `0001`), otherwise they are numbered from 1 in reading order. Chapters stay on their pages, and everything is undone if one rename fails. An author's picture is converted but never renamed. To check everything again, delete `webp_converted.json`.
- **Downloading is optional.** Everything else works without an API key and without the internet. The [Download page](#download-search-and-download) saves zips with a `meta.json` inside, but zips from anywhere else work too.

---

## Changing and extending the program

### How it is built

```text
main.py          start, and the words behind "py main.py"
config.py        reads the .env file
core/            DOES the work
  files.py       folders, images, natural order, recycle bin
  pages.py       the pages of a manga, the rule for their names, and reading old markers (007-chapter2.webp)
  pictures.py    open a picture, only of the image types we use
  renames.py     rename many files, and undo everything when one fails
  gallery_meta.py  meta.json of merged manga
  owned.py       which galleries are already in the library or wait as a zip
  known_authors.py  is a manga on the site by an author who has a folder
  zips/          find the author of a zip, move it, check and unzip it
  chapters/      chapter markers, sub chapters and folder names; re-arrange and replace chapters
  manga/         merge manga, delete pages, find duplicates, fill in information
  webp/          convert images, remember finished folders
  site/          the only code that connects to the internet, and only after Connect was pressed
terminal/        SHOWS it in the terminal
  main_menu.py   start menu and author list
  shared/        menu.py (every menu), prompts.py (every question), ui.py (colors, banner)
  author_menu/   one file per function
  admin_menu/    one file per function
web/             SHOWS it in the browser
  routes.py      which address calls which function
  server.py      receives and answers, nothing else
  shared/        what all pages use: finding the manga, background jobs, common.js, dialog.js (popups), base.css, and the top menu in templates/partials/
  library/  admin/  download/    the pages. Each has its Python files, templates/ and static/
tests/           checks every function from the outside
docs/images/     the pictures in this file
```

**The one rule:** `core` does the work. It never prints, asks a question, or knows about the web. `terminal` and `web` only ask, show, and call `core`. That is why both sides always do the same thing, and why a fix in `core` fixes both. A test checks this rule.

### Where do I look for ...?

| I want to change ... | Open |
|---|---|
| how a zip finds its author | `core/zips/author_match.py` |
| when a manga on the site counts as one of my authors | `core/known_authors.py` |
| what a zip may contain | `core/zips/unzip.py` |
| how many images are converted at the same time, and their quality | `WORKERS` and `QUALITY` in `core/webp/convert.py` |
| which files in the download folder are seen | `list_downloaded_zips` in `core/zips/downloads.py` |
| how pages are named | `core/pages.py` |
| where the chapter markers are saved | `core/chapters/marks.py` |
| the name of a merged folder | `merged_name` in `core/chapters/merged_folder.py` |
| putting chapters in another order | `core/chapters/rearrange.py` |
| replacing a chapter | `core/chapters/replace_chapter.py` |
| when a chapter name counts as wrong | `core/chapters/check_names.py` |
| when two manga count as duplicates | `core/manga/duplicates.py` |
| which manga need information, and what is saved | `core/manga/info.py`, and `with_info` in `core/gallery_meta.py` |
| how fast it and **New from my authors** ask the site | `EVERY_SECONDS` and `SPARE` in `core/site/search.py` |
| what counts as new from my authors | `core/site/new_manga.py` |
| where *Start chapter here* puts a chapter | `core/chapters/new_chapter.py` |
| making a sub chapter or a full chapter | `core/chapters/kind.py`, and `renumber.py` for the new numbers |
| which numbers sub chapters can have | `core/chapters/number.py`, and `PAGE_RE` in `core/pages.py` |
| the order or text of a terminal menu | the `ITEMS` list in `author_menu.py`, `admin_menu.py` or `edit_merged_menu.py` |
| what one terminal function asks and prints | its own file in `terminal/author_menu/` or `terminal/admin_menu/` |
| colors and banner in the terminal | `terminal/shared/ui.py` |
| which address does what | `web/routes.py` |
| how a page looks | its `templates/` and `static/css/`; shared colors in `web/shared/static/css/base.css` |
| the menu and the search box at the top | `nav.html` and `search.html` in `web/shared/templates/partials/` |
| what a button in the browser does | its page's `static/js/` |
| what a popup in the browser asks | the `MM.ask` or `MM.tell` in its page's `static/js/` |
| the Admin page | `admin.js` in `web/admin/static/js/`, and `admin-….js` for a tool of its own |
| the Edit page | `edit.js` in `web/admin/static/js/`, and one `edit-….js` file per tool |
| lists whose rows can be dragged (merge mode, Re-arrange) | `web/shared/static/js/drag.js` |
| merge mode | `web/library/static/js/merge.js` |
| how all popups look and behave | `web/shared/static/js/dialog.js`, and `.dialog` in `web/shared/static/css/base.css` |
| the search language | `web/shared/static/js/meta.js` |
| size of the preview pictures, and how long they are kept | `THUMB_WIDTH` and `KEEP_DAYS` in `web/library/thumbs.py` |
| how many searches and previews a minute, how many recent manga at once, how long searches are remembered | the numbers at the top of `core/site/search.py` |
| how many covers and preview pictures at once, and how much memory for them | the numbers at the top of `core/site/covers.py` |
| going back to earlier results on the Download page | `openView` and `showView` in `web/download/static/js/download.js` |
| which pages, names and tags a preview shows | `core/site/previews.py`; the window itself is `showPreview` in `web/download/static/js/download.js` |
| how many downloads at once, and how many in 5 minutes | `AT_ONCE`, `LINKS` and `LINKS_SECONDS` in `core/site/downloads.py` |
| how many tags are suggested, and how often a minute | the numbers at the top of `core/site/suggest.py` |
| in which order a search can be shown | `SORTS` in `core/site/search.py`, and the list `sort` in `web/download/templates/download.html` |
| which languages get a flag | `LANGUAGES` in `core/site/search.py`, and `FLAGS` in `web/download/static/js/download.js` |
| how often and how long it tries to connect | the numbers at the top of `core/site/connection.py` |
| settings in `.env` | `config.py` |

### Running the tests

```bash
py -m unittest                                # everything, about a minute and a half
py -m unittest tests.test_terminal_author     # one file
```

They type into the menus and call the web addresses like a user would, in a temporary library with a pretend recycle bin. **They never touch your real manga,** never use your API key and never connect to the internet. Run them before and after every change: `OK` at the end means nothing they check is broken.

| File | Tests |
|---|---|
| `tests/test_terminal_menus.py` | start menu, author list, menus |
| `tests/test_terminal_author.py` | functions of the author menu |
| `tests/test_terminal_admin.py` | functions of the Admin menu |
| `tests/test_web.py` | every web address |
| `tests/test_download.py` | the Download page with a fake site, and that the API key stays secret |
| `tests/test_sub_chapters.py` | sub chapters, in every function |
| `tests/test_prologue.py` | the prologue (chapter 0), in every function |
| `tests/test_structure.py` | the one rule, that the web only uses its own popup, and that the terminal only asks with `prompts.py` |
| `tests/support.py` | helpers: fake manga, typed keys, web requests |

The tests do not click through the browser pages. After changing JavaScript or CSS, start `py main.py web` and look at the page.

### Changing a function

Example: *Delete pages* asks three times in the terminal, and you only want one question.

1. **Find it.** It is about a question, not about the work, so it is in `terminal`: `terminal/author_menu/delete_pages.py`. `core/manga/delete_pages.py` stays as it is.
2. **Change it.** In `_warn_three_times`, the list `warnings` has three entries. Delete the first two and write `WARNING` instead of `WARNING 3/3` in the one that stays.
3. **Run the tests.** Three of them fail now, because they still answer three questions:

   ```text
   FAIL: test_delete (tests.test_terminal_author.DeletePagesTest.test_delete)
   ```

4. **Decide:** did the test find a mistake, or did you change this on purpose? Here it was on purpose, so the tests have to learn the new behaviour. In `DeletePagesTest` in `tests/test_terminal_author.py`, type one `"y"` instead of three, expect `WARNING: FINAL` instead of `WARNING 3/3`, and remove the two cases of `test_cancel` that say no to the second and the third question.
5. Run the tests again until they say `OK`.

### Adding a function

Example: a new function **Rename manga**, in the terminal and in the browser. This is the complete code.

**1. The work**, in a new file. It only gets what it needs, and when something is not possible it raises an error with a text that can be shown to the user.

```python
# core/manga/rename.py
"""Give a manga folder another name."""
from core.zips.downloads import folder_name_problem


class RenameError(Exception):
  """Nothing was changed. The text can be shown as it is."""


def rename_manga(folder, name):
  """Returns the folder under its new name."""
  name = name.strip()
  problem = folder_name_problem(name)
  if not problem and (folder.parent / name).exists():
    problem = f'"{name}" already exists.'
  if problem:
    raise RenameError(problem)
  try:
    return folder.rename(folder.parent / name)
  except OSError as exc:
    raise RenameError(f"Could not rename it: {exc}") from exc
```

**2. The terminal screen**, also a new file. `Screen` draws the top, and `prompts.py` has a function for every kind of question. They give `None` when the user presses Esc, and `ask_steps` then asks the question before again. Every step gets the answers so far.

```python
# terminal/author_menu/rename.py
"""Author menu > Rename manga."""
from core.files import list_subfolders
from core.manga.rename import RenameError, rename_manga
from terminal.shared.prompts import ask_one, ask_steps, read_text, show_message
from terminal.shared.ui import Screen


def run_rename(author, library):
  screen = Screen(library, "Rename manga", author)
  folders = list_subfolders(library / author)
  if not folders:
    show_message(screen, "This author has no manga folders.")
    return
  answers = ask_steps(
      lambda: ask_one(screen, folders, "Choose the manga to rename."),
      lambda folder: read_text("  New name > "),
  )
  if answers is None:
    return
  folder, name = answers
  try:
    renamed = rename_manga(folder, name)
  except RenameError as exc:
    show_message(screen, str(exc))
  else:
    show_message(screen, f"Renamed to {renamed.name}")
```

**3. Two lines in the menu**, in `terminal/author_menu/author_menu.py`: the import at the top, and one entry at the end of `ITEMS`. Its number is its place in the list.

```python
from terminal.author_menu.rename import run_rename
```
```python
    MenuItem("Rename manga", run_rename),
```

The terminal side is finished. For the browser:

**4. The web function**, in `web/library/changes.py`: the import at the top, the function at the end. `require_manga` finds the folder the page means, and the text of an `ActionError` is shown on the page.

```python
from core.manga.rename import RenameError, rename_manga
```
```python
def manga_rename(request):
  try:
    folder = rename_manga(require_manga(request), str(request.data.get("name", "")))
  except RenameError as exc:
    raise ActionError(str(exc)) from exc
  return {"name": folder.name}
```

**5. One line in `web/routes.py`**, in `ACTIONS`. `True` means "this changes files", so nothing else changes or reads them at that moment.

```python
    "/api/manga/rename": (changes.manga_rename, True),
```

**6. The button.** In `web/admin/templates/edit.html`, above the button **Delete this manga**:

```html
      <button class="btn ghost" id="rename" type="button">Rename</button>
```

and in `web/admin/static/js/edit.js`, above `$("delete").onclick`:

```js
  $("rename").onclick = async () => {
    const name = await MM.ask({ title: "New folder name", input: manga, button: "Rename" });
    if (!name) return;
    try {
      const done = await post("/api/manga/rename?" + query, { name });
      location.replace("/edit?" + mangaQuery(author, done.name));
    } catch (error) { MM.tell({ title: "It was not renamed", text: error.message, bad: true }); }
  };
```

**7. A test**, so it still works after the next change. `self.author(...)` opens an author and types the answers, one per question. `self.ok(...)` and `self.refused(...)` call a web address.

```python
# tests/test_rename.py
from tests.support import ENTER, ESC, LIBRARY, TerminalTest, WebTest, make_manga, manga, names


class RenameTerminalTest(TerminalTest):
  def test_rename(self):
    make_manga("Alpha", "Old", 2)
    self.author("Alpha", "6", "1" + ENTER, "New" + ENTER, ENTER)
    self.assertShown("Renamed to New")
    self.assertEqual(["New"], names(LIBRARY / "Alpha"))
    self.author("Alpha", "6", "1" + ENTER, ESC, ESC)


class RenameWebTest(WebTest):
  def test_rename(self):
    make_manga("Alpha", "Old", 2)
    make_manga("Alpha", "Other", 2)
    self.refused(400, "/api/manga/rename" + manga("Alpha", "Old"), {"name": "Other"}, "already exists")
    self.ok("/api/manga/rename" + manga("Alpha", "Old"), {"name": "New"})
    self.assertEqual(["New", "Other"], names(LIBRARY / "Alpha"))
```

**8. Run `py -m unittest`**, restart the program, and try it.

Some things that help with bigger functions:

- **Renaming many files?** Do it inside `undo_on_failure()` from `core/renames.py`. If one rename fails, all the others are undone.
- **Deleting?** Use `recycle` from `core/files.py`, so it can be restored from the recycle bin.
- **It changes many files?** Make two functions, as in `core/chapters/rearrange.py`: a `plan_...` that only looks and says what would happen, and an `apply_...` that does it. Then both sides can show the plan before they ask.
- **A question or message in the browser?** `await MM.ask({ ... })` and `await MM.tell({ ... })`. What you can put in is at the top of `web/shared/static/js/dialog.js`; you need no HTML or CSS for it.
- **It takes long?** See `core/webp/convert.py` and `web/admin/convert.py`: `core` reports every step, the terminal prints it, and the browser shows it as a job with a progress bar and a Stop button.
- **It is for the whole library?** Then it belongs in `terminal/admin_menu/` and on the Admin page.
