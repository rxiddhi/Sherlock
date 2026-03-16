#Detect likely self-transfers.


def is_round_amount(value: int) -> bool:
    return value > 0 and value % 100_000 == 0


def analyze(tx: dict, prevouts: list[dict]) -> dict:
    if tx.get("is_coinbase"):
        return {"detected": False}

    outputs = [output for output in tx["outputs"] if output["script_type"] != "op_return"]
    if not outputs or len(outputs) > 3:
        return {"detected": False}

    input_types = {prevout.get("script_type") for prevout in prevouts if prevout.get("script_type") not in {None, "unknown"}}
    if not input_types:
        return {"detected": False}
    if any(output["script_type"] not in input_types for output in outputs):
        return {"detected": False}
    if len(outputs) > 1 and any(is_round_amount(output["value"]) for output in outputs):
        return {"detected": False}
    return {"detected": True}
