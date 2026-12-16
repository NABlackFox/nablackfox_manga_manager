"""Admin page: convert images to WebP and fix page names, as a background job (same code as the terminal)."""
from collections import Counter

from core.webp.convert import convert_library
from web.shared.jobs import Stopped


class JobReport:
  """Turns the steps of convert_library into job progress. Folders with nothing to do are only counted."""

  def __init__(self, job, gate):
    self.job, self.gate = job, gate

  def marker_removed(self, key):
    pass                       # only bookkeeping: a folder that was finished once and is gone now

  def found(self, authors, chapters, removed):
    self.job.step(0, chapters, "Author pictures")

  def author_image(self, name, count):
    self.job.say("ok", f"{name}: author picture converted")

  def issue(self, kind, text):
    self.job.say(kind, text)

  def not_remembered(self, text):
    self.job.say("bad", text)

  def marked(self, index, total, key):
    self.job.check()
    self.gate.breathe()
    self.job.step(index, total, key)

  def progress(self, index, total, key, done, count):
    self.job.check()           # between two images: the same safe place as Ctrl+C in the terminal
    self.gate.breathe()        # the pages can still be opened while it runs
    self.job.step(index - 1, total, f"{key}  ({done} / {count})" if count else key)

  def folder_done(self, index, total, key, result):
    self.job.step(index, total, key)
    done = f"{key}: {result.converted} converted, {result.renamed} renamed"
    if result.skipped or result.failed:
      self.job.say("warn", f"{done}, {result.skipped} skipped, {result.failed} failed")
    elif result.converted or result.renamed:
      self.job.say("ok", done)

  def folder_stopped(self, key, result):
    self.job.say("warn", f"{key}: stopped, {result.converted} converted so far")


def start_convert(request):
  gate = request.jobs.gate

  def work(job):
    totals, stopped = Counter(), ""
    try:
      with gate.changing():
        convert_library(request.root, JobReport(job, gate), totals)
    except Stopped:
      stopped = "Stopped. The folders finished so far are remembered. "
    text = f"{stopped}{totals['converted']} images converted, {totals['renamed']} renamed"
    if totals["skipped"] or totals["failed"]:
      text += f", {totals['skipped']} skipped, {totals['failed']} failed"
    untouched = totals["folders_clean"] + totals["folders_marked"]
    return f"{text}. {totals['folders_converted']} folders changed, {untouched} had nothing to do."

  request.jobs.start("convert", work)
  return {}
