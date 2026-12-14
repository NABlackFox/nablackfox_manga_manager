import terminal.author_menu.shared.chapter_ranges as chapter_ranges
import terminal.author_menu.shared.merged_folder as merged_folder
import terminal.author_menu.shared.splice as splice

def build_add_new_plan(info, folder, file_plan):
  """Plan for adding new chapter folders after the last page.

  file_plan is the list from merge_manga.build_plan.
  Returns (plan, number of the first new chapter).
  """
  first_chapter = merged_folder.chapter_count(folder, info) + 1
  start = info.last_number + 1
  new_pages, _counts = chapter_ranges.mark_merged_pages(file_plan, first_chapter)
  plan = splice.build_splice_plan(info, start, start - 1, new_pages, 0)
  return plan, first_chapter