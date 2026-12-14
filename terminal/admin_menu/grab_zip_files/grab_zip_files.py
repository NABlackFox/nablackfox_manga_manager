import re
import shutil
from collections import defaultdict
from pathlib import Path

from config import ZIP_SOURCE_FOLDER
from terminal.author_menu.unzip_manga.unzip_manga import auto_unzip
from terminal.shared.utils import GREEN, YELLOW, RED, DIM, RESET

FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.IGNORECASE)


def normalize_name(name):
    """Normalize text for case-insensitive, punctuation-tolerant matching."""
    folded = name.casefold()
    # A name without any a-z or 0-9 (fully Japanese) is compared as a whole, or all of those would look the same.
    return " ".join(re.findall(r"[a-z0-9]+", folded) or folded.split())


def extract_author_candidates(filename):
    """
    Extract author candidates from the first author bracket group.

    Handles:
        nhentai-325605 - (C94) [micro page (Kuromotokun)] ...
        nhentai-430708 - [micro page (Kuromotokun)] ...
        nhentai-516648 - [Gasoline Chahan (Edogawa Nitro King)] ...

    Returns:
        ["micro page", "Kuromotokun"]
        ["Gasoline Chahan", "Edogawa Nitro King"]
    """
    match = re.match(
        r"^nhentai-\d+\s*-\s*(?:\([^)]*\)\s*)*\[([^\]]+)\]",
        filename,
        flags=re.IGNORECASE,
    )

    if not match:
        return []

    group = match.group(1).strip()
    parenthesized = re.search(r"\(([^()]*)\)", group)

    if parenthesized:
        candidate_a = group[:parenthesized.start()].strip()
        candidate_b = parenthesized.group(1).strip()

        return [
            candidate
            for candidate in (candidate_a, candidate_b)
            if candidate
        ]

    return [group]


def find_matching_author(filename, author_folders):
    """Match candidate A exactly, then candidate B by whole-word prefix."""
    candidates = extract_author_candidates(filename)

    for index, candidate in enumerate(candidates):
        normalized_candidate = normalize_name(candidate)
        matching_folders = []

        for folder in author_folders:
            normalized_folder = normalize_name(folder.name)

            if not normalized_folder:
                continue

            if index == 0:
                matches = normalized_candidate == normalized_folder
            else:
                matches = (
                    normalized_candidate == normalized_folder
                    or normalized_candidate.startswith(
                        normalized_folder + " "
                    )
                )

            if matches:
                matching_folders.append(folder)

        if matching_folders:
            return max(
                matching_folders,
                key=lambda folder: len(normalize_name(folder.name)),
            )

    return None


# ---------- the work itself (no printing): used by the terminal screens and by the web Admin page ----------

def list_downloaded_zips(source_folder):
    """Every nhentai*.zip in the download folder. Raises OSError when it cannot be read."""
    return [
        file
        for file in source_folder.iterdir()
        if file.is_file()
        and file.suffix.casefold() == ".zip"
        and file.name.casefold().startswith("nhentai")
    ]


def move_zip(zip_file, author_folder):
    """Move one zip into an author folder, never over another file. Returns its new path."""
    destination = author_folder / zip_file.name

    if destination.exists():
        raise FileExistsError(f"Destination already exists: {destination}")

    shutil.move(str(zip_file), str(destination))
    return destination


def folder_name_problem(name):
    """Why this cannot be a folder name, or "" when it can. The name does not have to match any zip."""
    if not name:
        return "The folder name cannot be empty."
    if (
        FORBIDDEN.search(name)
        or name[0] == "."
        or name[-1] == "."
        or RESERVED.fullmatch(name)
        or len(name) > 120
    ):
        return f'"{name}" cannot be used as a folder name.'
    return ""


def group_by_author(zip_files):
    """Put the zips of one author together: [{"candidates": [names], "files": [zips]}].

    A zip without an author in its name is a group of its own, because each can be
    another author. Those come last and have no candidates.
    """
    named = {}
    unnamed = []

    for zip_file in zip_files:
        candidates = extract_author_candidates(zip_file.name)

        if not candidates:
            unnamed.append({"candidates": [], "files": [zip_file]})
            continue

        key = tuple(normalize_name(name) for name in candidates)
        named.setdefault(key, {"candidates": candidates, "files": []})
        named[key]["files"].append(zip_file)

    return [*named.values(), *unnamed]


def find_same_folder(manga_root, folder_name):
    """An author folder that already has this name (ignoring capitals and punctuation), or None."""
    normalized = normalize_name(folder_name)
    return next(
        (
            folder
            for folder in manga_root.iterdir()
            if folder.is_dir() and normalize_name(folder.name) == normalized
        ),
        None,
    )


# ---------- terminal screens ----------

def ask_folder_name(candidates):
    """Let the user choose the name of an author folder. None to skip."""
    if not candidates:
        print(f"{DIM}These file names do not say who the author is.{RESET}")
        return ask_custom_name("Folder name (Enter to skip): ")

    print(f"\n{GREEN}Choose the folder name:{RESET}")
    print(f"  1. Candidate A: {candidates[0]}")

    if len(candidates) > 1:
        print(f"  2. Candidate B: {candidates[1]}")

    print("  3. Enter a custom folder name")
    print("  0. Skip")

    while True:
        choice = input("Your choice: ").strip()

        if choice == "0":
            return None

        if choice in ("1", "2") and int(choice) <= len(candidates):
            name = candidates[int(choice) - 1]
            problem = folder_name_problem(name)
            if not problem:
                return name
            print(f"{RED}{problem} Enter a custom name instead.{RESET}")

        elif choice == "3":
            name = ask_custom_name("Enter custom folder name (Enter to go back): ")
            if name is not None:
                return name

        else:
            print(f"{RED}Invalid choice. Try again.{RESET}")


def ask_custom_name(question):
    """Ask until the text can be a folder name. None on an empty line."""
    while True:
        name = input(question).strip()
        if not name:
            return None
        problem = folder_name_problem(name)
        if not problem:
            return name
        print(f"{RED}{problem}{RESET}")


def ask_author_folder(candidates, manga_root):
    """Choose a name and make that folder, or use the one that exists. Returns (folder, created); (None, False) to skip."""
    while True:
        name = ask_folder_name(candidates)
        if name is None:
            return None, False

        try:
            existing_folder = find_same_folder(manga_root, name)

            if existing_folder is None:
                (manga_root / name).mkdir()
                print(f"{GREEN}[CREATED] Folder: {name}{RESET}")
                return manga_root / name, True

        except OSError as exc:
            print(f"{RED}[FAILED] Could not create folder: {exc}{RESET}")
            continue

        answer = input(
            f"{YELLOW}Folder already exists. Use the existing folder "
            f"{existing_folder.name}? [y/N]: {RESET}"
        ).strip().casefold()

        if answer == "y":
            return existing_folder, False


def move_and_unzip(zip_files, author_folder):
    """Move zips into one author folder and unzip them, one line for each. Returns how many were moved."""
    moved_files = []

    for zip_file in zip_files:
        try:
            moved_files.append(move_zip(zip_file, author_folder))
            print(
                f"{GREEN}[MOVED] {zip_file.name} "
                f"-> {author_folder.name}{RESET}"
            )
        except (OSError, shutil.Error) as exc:
            print(f"{RED}[FAILED] {zip_file.name}: {exc}{RESET}")

    auto_unzip(moved_files, indent="")
    return len(moved_files)


def prompt_create_missing_author_folders(unmatched, manga_root):
    """Offer an author folder for the zips that match none, and move the zips there.

    After every folder the zips that are left are matched again, so nothing that
    fits the new folder is asked about a second time.
    """
    waiting = [
        zip_file
        for zip_file, reason in unmatched
        if reason == "no matching author"
    ]

    if not waiting:
        return

    print(f"\n{YELLOW}{'=' * 45}{RESET}")
    print(f"{YELLOW}CREATE MISSING AUTHOR FOLDERS{RESET}")
    print(f"{YELLOW}Found {len(group_by_author(waiting))} possible new author(s).{RESET}")
    print(f"{YELLOW}{'=' * 45}{RESET}")

    created_count = moved_count = 0
    asked = set()

    while True:
        group = next(
            (g for g in group_by_author(waiting) if g["files"][0] not in asked),
            None,
        )
        if group is None:
            break

        files = group["files"]
        asked.update(files)

        print(f"\n{DIM}{'-' * 45}{RESET}")
        print(f"{GREEN}ZIP files for this author: {len(files)}{RESET}")

        for zip_file in files:
            print(f"  {zip_file.name}")

        answer = input(
            f"\n{YELLOW}Create a folder for these ZIPs and move them there? "
            f"[y/N, q = stop asking]: {RESET}"
        ).strip().casefold()

        if answer == "q":
            break

        author_folder, created = None, False
        if answer == "y":
            author_folder, created = ask_author_folder(group["candidates"], manga_root)

        if author_folder is None:
            print(f"{DIM}Skipped.{RESET}")
            continue

        created_count += created

        # Match again: zips of other groups can fit the new folder too.
        fitting = [
            zip_file
            for zip_file in waiting
            if zip_file in files
            or find_matching_author(zip_file.name, [author_folder])
        ]
        moved_count += move_and_unzip(fitting, author_folder)
        waiting = [zip_file for zip_file in waiting if zip_file not in fitting]

    left = sum(zip_file.exists() for zip_file, _reason in unmatched)
    print(f"\n{GREEN}Author folders created: {created_count}{RESET}")
    print(f"{GREEN}Moved: {moved_count}{RESET}")
    print(f"{YELLOW}Not moved, still in download folder: {left}{RESET}")


def grab_zip_files(manga_root):
    manga_root = Path(manga_root)
    source_folder = ZIP_SOURCE_FOLDER

    if not source_folder.is_dir():
        print(
            f"{RED}Download folder does not exist or is not accessible:"
            f"\n{source_folder}{RESET}"
        )
        input("\nPress Enter to return to the admin menu...")
        return

    if not manga_root.is_dir():
        print(
            f"{RED}Manga library folder does not exist or is not "
            f"accessible:\n{manga_root}{RESET}"
        )
        input("\nPress Enter to return to the admin menu...")
        return

    try:
        author_folders = [
            folder
            for folder in manga_root.iterdir()
            if folder.is_dir() and not folder.name.startswith(".")
        ]

        zip_files = list_downloaded_zips(source_folder)

    except OSError as exc:
        print(f"{RED}Cannot scan a folder: {exc}{RESET}")
        input("\nPress Enter to return to the admin menu...")
        return

    matched = defaultdict(list)
    unmatched = []

    for zip_file in sorted(zip_files, key=lambda p: p.name.casefold()):
        author_folder = find_matching_author(
            zip_file.name,
            author_folders,
        )

        if author_folder is None:
            unmatched.append((zip_file, "no matching author"))
            continue

        destination = author_folder / zip_file.name

        if destination.exists():
            unmatched.append(
                (zip_file, "destination file already exists")
            )
            continue

        matched[author_folder].append(zip_file)

    # Preview the complete plan before moving anything.
    print(f"\n{GREEN}ZIP files found: {len(zip_files)}{RESET}")
    print(f"Download folder: {source_folder}\n")

    for author_folder in sorted(
        matched,
        key=lambda folder: folder.name.casefold(),
    ):
        print(f"{GREEN}{author_folder.name}:{RESET}")

        for zip_file in matched[author_folder]:
            print(f"  {zip_file.name}")

        print()

    print(f"{YELLOW}None Match:{RESET}")

    if unmatched:
        for zip_file, reason in unmatched:
            print(f"  {zip_file.name} ({reason})")
    else:
        print("  None")

    total_matched = sum(len(files) for files in matched.values())

    print(f"\nMatched ZIP files: {total_matched}")
    print(f"Unmatched / conflicts: {len(unmatched)}")

    if not zip_files:
        print(f"\n{DIM}No matching ZIP files were found.{RESET}")
        input("\nPress Enter to return to the admin menu...")
        return

    if total_matched == 0:
        print(f"\n{YELLOW}Nothing can be moved safely.{RESET}")

        prompt_create_missing_author_folders(unmatched, manga_root)

        input("\nPress Enter to return to the admin menu...")
        return

    # One confirmation controls the entire move operation.
    answer = input(
        f"\nMove these {total_matched} ZIP file(s) "
        "to their author folders and unzip them? [y/N]: "
    ).strip().casefold()

    if answer != "y":
        print(f"\n{YELLOW}Operation cancelled. No files moved.{RESET}")
        input("\nPress Enter to return to the admin menu...")
        return

    moved = 0
    failed = 0
    moved_files = []

    print("\nMoving files...\n")

    for author_folder, files in matched.items():
        for zip_file in files:
            try:
                destination = move_zip(zip_file, author_folder)

                print(
                    f"{GREEN}[MOVED] {zip_file.name} "
                    f"-> {author_folder.name}{RESET}"
                )
                moved += 1
                moved_files.append(destination)

            except (OSError, shutil.Error) as exc:
                print(
                    f"{RED}[FAILED] {zip_file.name}: {exc}{RESET}"
                )
                failed += 1

    # The usual next step, done for you: unzip what was just moved (checked first, see Unzip manga).
    auto_unzip(moved_files, indent="")

    print("\n" + "=" * 45)
    print("ZIP grabbing summary")
    print("=" * 45)
    print(f"{GREEN}Moved: {moved}{RESET}")
    print(f"{RED}Failed: {failed}{RESET}")
    print(
        f"{YELLOW}Left in download folder: "
        f"{len(unmatched) + failed}{RESET}"
    )

    # Offer to create folders for unmatched authors.
    prompt_create_missing_author_folders(unmatched, manga_root)

    input("\nPress Enter to return to the admin menu...")