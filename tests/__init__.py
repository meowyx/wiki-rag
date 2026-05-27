# Marks `tests` as a package so pytest's collection and basedpyright's
# include = ["src", "tests"] both treat it as one unit.
# Intentionally empty: no fixtures or helpers re-exported at the package level
# (those live in conftest.py, which pytest auto-discovers).
