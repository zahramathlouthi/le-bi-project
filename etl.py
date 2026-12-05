"""ETL with pygrametl: load dimensions, then the fact table. Owner: Member 1."""


def run(cfg: dict, progress_cb=None, log_cb=None) -> dict:
    """Run the full ETL.

    progress_cb(fraction: float) – called with 0.0 → 1.0
    log_cb(message: str)         – called for each log line
    Returns stats: {"rows_loaded": {table: n}, "errors": [str], "duration_s": float}
    """
    raise NotImplementedError("ETL not implemented yet (Member 1)")
