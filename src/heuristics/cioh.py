#Common Input Ownership Heuristic.


def analyze(tx: dict, prevouts: list[dict]) -> dict:
    if tx.get("is_coinbase"):
        return {"detected": False}
    input_count = tx.get("input_count", len(tx.get("inputs", [])))
    return {"detected": input_count > 1}
