"""One change at a time, and long work in the background.

Everything that changes the library goes through `Jobs`: a short change holds the lock while it runs, a long one
(unzipping, converting) runs as a job that the page follows with /api/job. Two changes can therefore never
touch the same files together, and close() waits for the running one before the reader stops.
"""
import threading
from contextlib import contextmanager

MAX_LINES = 5000


class ActionError(Exception):
  """Something the page can show to the user as it is."""

  def __init__(self, message, status=400):
    super().__init__(message)
    self.status = status


class Stopped(Exception):
  """Raised inside a job when the user pressed Stop (or the reader is closing)."""


class Job:
  """What a running job tells the page."""

  def __init__(self, number, kind):
    self.number, self.kind = number, kind
    self.running, self.stopping = True, False
    self.done = self.total = 0
    self.now = ""          # what it is working on
    self.summary = ""      # one sentence when it is finished
    self.lines = []        # [(kind, text)]: "ok", "warn", "bad" or "info"

  def say(self, kind, text):
    if len(self.lines) < MAX_LINES:
      self.lines.append((kind, text))

  def step(self, done, total, now=""):
    self.done, self.total, self.now = done, total, now

  def check(self):
    """Call this between two safe steps."""
    if self.stopping:
      raise Stopped

  def view(self, start=0):
    return {"number": self.number, "kind": self.kind, "running": self.running, "stopping": self.stopping,
            "done": self.done, "total": self.total, "now": self.now, "summary": self.summary,
            "lines": self.lines[max(0, start):], "next": len(self.lines)}


class Jobs:
  def __init__(self):
    self._lock = threading.Lock()
    self._closing = False
    self._count = 0
    self.job = None

  @property
  def busy(self):
    return self._lock.locked()

  def _take(self):
    if self._closing:
      raise ActionError("The reader is closing.", 409)
    if not self._lock.acquire(blocking=False):
      raise ActionError("Something else is still running. Wait for it to finish and try again.", 409)

  @contextmanager
  def change(self):
    """Hold the library for one short change."""
    self._take()
    try:
      yield
    finally:
      self._lock.release()

  def start(self, kind, work):
    """Run work(job) in the background. It returns the closing sentence."""
    self._take()
    self._count += 1
    self.job = job = Job(self._count, kind)

    def run():
      try:
        job.summary = work(job) or "Done."
      except Stopped:
        job.summary = job.summary or "Stopped."
      except Exception as exc:
        job.say("bad", str(exc) or type(exc).__name__)
        job.summary = "Failed. See the last line."
      finally:
        job.running = False
        self._lock.release()

    try:
      threading.Thread(target=run, daemon=True).start()
    except BaseException:
      job.running = False
      self._lock.release()
      raise
    return job

  def stop(self):
    if self.job and self.job.running:
      self.job.stopping = True

  def close(self):
    """Ask the running job to stop and wait until nothing changes the library any more."""
    self._closing = True
    self.stop()
    while not self._lock.acquire(timeout=0.3):      # short waits, so Ctrl+C still works
      pass
    self._lock.release()
