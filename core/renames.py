"""Renaming many files so that it either works completely or changes nothing.

Every function that renames pages uses this, so there is only one place that has to be right.
"""
from contextlib import contextmanager


class Renames:
  """Remembers every rename that was done, so they can be undone."""

  def __init__(self):
    self._done, self._others = [], []

  def move(self, source, target):
    """Rename one file. Never replaces another file."""
    if target.exists():
      raise FileExistsError(f"{target.name} already exists")
    source.rename(target)
    self._done.append((source, target))

  def move_all(self, renames):
    """Rename [(file, new path)]. The new names may be in use by other files of the same list.

    That is why it takes two steps: first every file gets a temporary name, then its real one. The temporary
    names keep the reading order, so nothing gets mixed up even if the computer stops halfway.
    """
    waiting = []
    for i, (source, target) in enumerate(renames):
      temp = source.with_name(f"{i:06d}.__rename_tmp__{source.suffix}")
      self.move(source, temp)
      waiting.append((temp, target))
    for temp, target in waiting:
      self.move(temp, target)

  def on_undo(self, function):
    """Call this too when everything is undone. For a change that is not a rename."""
    self._others.append(function)

  def undo(self):
    for source, target in reversed(self._done):
      try:
        target.rename(source)
      except OSError:
        pass
    for function in self._others:
      try:
        function()
      except OSError:
        pass


@contextmanager
def undo_on_failure():
  """with undo_on_failure() as renames: ...   When anything fails in here (Ctrl+C too), all files get their old names."""
  renames = Renames()
  try:
    yield renames
  except BaseException:
    renames.undo()
    raise
