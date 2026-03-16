# Detect round-number payment outputs.


ROUND_THRESHOLDS = [
    (100_000_000, "1_btc"),
    (10_000_000, "0.1_btc"),
    (1_000_000, "0.01_btc"),
]


def analyze(tx: dict, prevouts: list[dict]) -> dict:
    if tx.get("is_coinbase"):
        return {"detected": False}
    matches = []
    for output in tx["outputs"]:
        if output["script_type"] == "op_return" or output["value"] <= 0:
            continue
        for threshold, label in ROUND_THRESHOLDS:
            if output["value"] % threshold == 0:
                matches.append(
                    {
                        "index": output["index"],
                        "value_sats": output["value"],
                        "value_btc": output["value"] / 100_000_000,
                        "round_level": label,
                    }
                )
                break
    if not matches:
        return {"detected": False}
    return {"detected": True, "round_count": len(matches), "round_outputs": matches}
