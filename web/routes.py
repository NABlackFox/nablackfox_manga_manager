"""Which function answers which address. A new web function needs one line here.

Every function gets a Request (shared/requests.py). An ActionError becomes a message on the page.
"""
from web.admin import add_chapters, convert, edit, names, zips
from web.library import changes, library, pictures
from web.reader import new_chapter
from web.shared import jobs

# address: template file
PAGES = {
    "/": "library.html",
    "/author": "library.html",
    "/manga": "manga.html",
    "/read": "reader.html",
    "/admin": "admin.html",
    "/edit": "edit.html",
}

# GET, never changes anything. Returns what is sent back as JSON.
# address: (function, does it read the library?)   Reading waits while files are being changed.
READS = {
    "/api/library": (library.library, True),
    "/api/author": (library.author, True),
    "/api/manga": (library.manga, True),
    "/api/edit": (edit.view, True),
    "/api/admin/downloads": (zips.downloads, True),
    "/api/admin/waiting": (zips.waiting, True),
    "/api/admin/names": (names.check, True),
    "/api/job": (jobs.job_status, False),           # shows the progress of a change, so it must not wait for it
}

# GET. Returns (bytes, content type).
PICTURES = {
    "/thumb": pictures.cover,
    "/pthumb": pictures.page_thumb,
    "/img": pictures.page,
}

# POST. Returns what is sent back as JSON.
# address: (function, does it change the library?)   A change runs alone; one that starts a job takes its own turn.
ACTIONS = {
    "/api/manga/delete": (changes.manga_delete, True),
    "/api/merge/plan": (changes.merge_plan, False),
    "/api/merge/run": (changes.merge_run, True),
    "/api/chapter/plan": (new_chapter.chapter_plan, False),
    "/api/chapter/mark": (new_chapter.chapter_mark, True),
    "/api/edit/marker/plan": (edit.marker_plan, False),
    "/api/edit/marker/run": (edit.marker_run, True),
    "/api/edit/kind/plan": (edit.kind_plan, False),
    "/api/edit/kind/run": (edit.kind_run, True),
    "/api/edit/chapters/plan": (add_chapters.chapters_plan, False),
    "/api/edit/chapters/run": (add_chapters.chapters_run, True),
    "/api/edit/delete/plan": (edit.delete_plan, False),
    "/api/edit/delete/run": (edit.delete_run, True),
    "/api/admin/author": (zips.create_author, True),
    "/api/admin/grab": (zips.start_grab, False),
    "/api/admin/unzip": (zips.start_unzip, False),
    "/api/admin/convert": (convert.start_convert, False),
    "/api/admin/names/fix": (names.run_fix, True),
    "/api/job/stop": (jobs.job_stop, False),
}
