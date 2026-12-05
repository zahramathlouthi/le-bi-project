"""OLAP operations (atoti or cube). Owner: Member 2."""
import pandas as pd


def pivot(measure: str, levels: list[str], filters: dict | None = None) -> pd.DataFrame:
    """Return a pivot table of `measure` at the given dimension levels.

    Roll-up = fewer/coarser levels, drill-down = more/finer levels,
    slice = one fixed value in filters, dice = several values in filters.
    """
    raise NotImplementedError("OLAP not implemented yet (Member 2)")
