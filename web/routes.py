"""Which function answers which address. A new web function needs one line here.

Every function gets a Request (shared/requests.py). An ActionError becomes a message on the page.
"""
from web.admin import convert, duplicates, edit, info, names, new_chapter, rearrange, replace_chapter, zips
from web.download import download
from web.library import changes, library, pictures
from web.shared import jobs

# address: template file
PAGES = {
    "/": "library.html",
    "/author": "library.html",
    "/admin": "admin.html",
    "/edit": "edit.html",
    "/download": "download.html",
}

# GET, never changes anything. Returns what is sent back as JSON.
# address: (function, does it read the library?)   Reading waits while files are being changed.
READS = {
    "/api/library": (library.library, True),
    "/api/author": (library.author, True),
    "/api/edit": (edit.view, True),
    "/api/admin/downloads": (zips.downloads, True),
    "/api/admin/waiting": (zips.waiting, True),
    "/api/admin/names": (names.check, True),
    "/api/admin/duplicates": (duplicates.look, True),
    "/api/job": (jobs.job_status, False),           # shows the progress of a change, so it must not wait for it
    "/api/download/state": (download.state, False),
    "/api/download/list": (download.downloads, False),
}

# GET. Returns (bytes, content type).
PICTURES = {
    "/thumb": pictures.cover,
    "/pthumb": pictures.page_thumb,
    "/img": pictures.page,
}

# GET. Like PICTURES, but from the site: does not touch the library, and the browser may not save it.
SITE_PICTURES = {
    "/api/download/cover": download.cover,
    "/api/download/thumb": download.thumb,
}

# POST. Returns what is sent back as JSON.
# address: (function, does it change the library?)   A change runs alone; one that starts a job takes its own turn.
ACTIONS = {
    "/api/manga/delete": (changes.manga_delete, True),
    "/api/merge/plan": (changes.merge_plan, False),
    "/api/merge/run": (changes.merge_run, True),
    "/api/edit/new/plan": (new_chapter.new_plan, False),
    "/api/edit/new/run": (new_chapter.new_run, True),
    "/api/edit/marker/plan": (edit.marker_plan, False),
    "/api/edit/marker/run": (edit.marker_run, True),
    "/api/edit/kind/plan": (edit.kind_plan, False),
    "/api/edit/kind/run": (edit.kind_run, True),
    "/api/edit/rearrange/plan": (rearrange.rearrange_plan, False),
    "/api/edit/rearrange/run": (rearrange.rearrange_run, True),
    "/api/edit/replace/plan": (replace_chapter.replace_plan, False),
    "/api/edit/replace/run": (replace_chapter.replace_run, True),
    "/api/edit/delete/plan": (edit.delete_plan, False),
    "/api/edit/delete/run": (edit.delete_run, True),
    "/api/admin/author": (zips.create_author, True),
    "/api/admin/grab": (zips.start_grab, False),
    "/api/admin/unzip": (zips.start_unzip, False),
    "/api/admin/convert": (convert.start_convert, False),
    "/api/admin/names/fix": (names.run_fix, True),
    "/api/admin/info/plan": (info.info_plan, False),
    "/api/admin/info/run": (info.info_run, False),            # asks the site first, and only then takes its turn
    "/api/job/stop": (jobs.job_stop, False),
    "/api/download/connect": (download.connect, False),       # only this one starts to connect
    "/api/download/disconnect": (download.disconnect, False),
    "/api/download/search": (download.search, False),
    "/api/download/suggest": (download.suggest, False),
    "/api/download/recent": (download.recent, False),
    "/api/download/authors/plan": (download.authors_plan, False),
    "/api/download/authors/run": (download.authors_run, False),
    "/api/download/preview": (download.preview, False),       # POST, so no other website can make us ask the site
    "/api/download/add": (download.add, False),
    "/api/download/stop": (download.stop, False),
    "/api/download/resume": (download.resume, False),
    "/api/download/retry": (download.retry, False),
    "/api/download/clear": (download.clear, False),
}
