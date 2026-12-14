import terminal.author_menu.shared.chapter_ranges as chapter_ranges
import terminal.author_menu.shared.splice as splice

def build_add_new_plan(info, count, file_plan):
  """Plan for adding new chapter folders after the last page.

  count is how many chapters the merged folder holds now, file_plan the list from
  merge_manga.build_plan.
  Returns (plan, number of the first new chapter).
  """
  first_chapter = count + 1
  start = info.last_number + 1
  new_pages, _counts = chapter_ranges.mark_merged_pages(file_plan, first_chapter)
  plan = splice.build_splice_plan(info, start, start - 1, new_pages, 0)
  return plan, first_chapter