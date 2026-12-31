"""Reading much out of the memory of the game: most reads are a few bytes next to each other, so whole pages are read and kept for a while."""
import contextlib
import functools

PAGE, PAGES = 4096, 16384  # 64 MiB at most


class Pages:
    def __init__(self, read):
        """read(address, size): the bytes, or None"""
        self.read, self.use = read, True
        self.page = functools.lru_cache(maxsize=PAGES)(lambda at: read(at, PAGE))

    def __call__(self, at, size):
        start = at & (PAGE - 1)
        if self.use and at and 0 < size <= PAGE - start and (page := self.page(at - start)): return page[start:start + size]
        return self.read(at, size)  # over the edge of a page, or a page that cannot be read as a whole

    @contextlib.contextmanager
    def straight(self):
        """As the game has it now: what did not go well would be the same again from the pages that are kept."""
        self.use = False
        try: yield
        finally: self.use = True
