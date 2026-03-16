"""Deterministic Markdown report generation."""

from __future__ import annotations

from datetime import datetime, timezone


def format_timestamp(timestamp: int | None) -> str:
    if not timestamp:
        return "Unknown"
    return datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def generate_report(result: dict) -> str:
    summary = result["analysis_summary"]
    lines = [
        f"# Chain Analysis Report: {result['file']}",
        "",
        "## File Overview",
        "",
        f"- **Source file:** `{result['file']}`",
        f"- **Number of blocks:** {result['block_count']}",
        f"- **Total transactions analyzed:** {summary['total_transactions_analyzed']}",
        f"- **Flagged transactions:** {summary['flagged_transactions']}",
        "",
        "## Summary Statistics",
        "",
        "### Fee Rate Distribution",
        "",
        "| Metric | Value (sat/vB) |",
        "|---|---:|",
        f"| Minimum | {summary['fee_rate_stats']['min_sat_vb']} |",
        f"| Median | {summary['fee_rate_stats']['median_sat_vb']} |",
        f"| Mean | {summary['fee_rate_stats']['mean_sat_vb']} |",
        f"| Maximum | {summary['fee_rate_stats']['max_sat_vb']} |",
        "",
        "### Script Type Breakdown",
        "",
        "| Script Type | Count |",
        "|---|---:|",
    ]
    for script_type, count in sorted(summary["script_type_distribution"].items(), key=lambda item: (-item[1], item[0])):
        lines.append(f"| {script_type} | {count} |")

    lines.extend(["", "### Heuristic Coverage", "", ", ".join(f"`{item}`" for item in summary["heuristics_applied"]), ""])

    for index, block in enumerate(result["blocks"], start=1):
        block_summary = block["analysis_summary"]
        lines.extend(
            [
                "---",
                "",
                f"## Block {index}",
                "",
                f"- **Block hash:** `{block['block_hash']}`",
                f"- **Block height:** {block['block_height']}",
                f"- **Timestamp:** {format_timestamp(block.get('timestamp'))}",
                f"- **Transaction count:** {block['tx_count']}",
                f"- **Flagged transactions:** {block_summary['flagged_transactions']}",
                "",
                "### Heuristic Findings",
                "",
                "| Heuristic | Fired On Transactions |",
                "|---|---:|",
            ]
        )

        txs = block.get("transactions", [])
        heuristic_counts = dict(block_summary.get("_heuristic_counts", {}))
        if not heuristic_counts:
            heuristic_counts = {heuristic: 0 for heuristic in block_summary["heuristics_applied"]}
            for tx in txs:
                for heuristic, details in tx["heuristics"].items():
                    if details.get("detected"):
                        heuristic_counts[heuristic] = heuristic_counts.get(heuristic, 0) + 1
        classification_counts = dict(block_summary.get("_classification_counts", {}))
        if not classification_counts:
            for tx in txs:
                classification_counts[tx["classification"]] = classification_counts.get(tx["classification"], 0) + 1
        for heuristic, count in sorted(heuristic_counts.items(), key=lambda item: (-item[1], item[0])):
            lines.append(f"| {heuristic} | {count} |")

        lines.extend(["", "### Transaction Classification", "", "| Classification | Count |", "|---|---:|"])
        for classification, count in sorted(classification_counts.items(), key=lambda item: (-item[1], item[0])):
            lines.append(f"| {classification} | {count} |")

        fee_stats = block_summary["fee_rate_stats"]
        lines.extend(
            [
                "",
                "### Block Fee Rate Statistics",
                "",
                f"- Min: {fee_stats['min_sat_vb']} sat/vB",
                f"- Median: {fee_stats['median_sat_vb']} sat/vB",
                f"- Mean: {fee_stats['mean_sat_vb']} sat/vB",
                f"- Max: {fee_stats['max_sat_vb']} sat/vB",
                "",
            ]
        )

        notable = block.get("_notable_transactions")
        if notable is None:
            notable = [tx for tx in txs if tx["classification"] in {"coinjoin", "consolidation", "self_transfer", "batch_payment"}][:12]
        if notable:
            lines.extend(["### Notable Transactions", "", "| Transaction | Classification | Total Value (BTC) | Fee Rate (sat/vB) | Triggered Heuristics |", "|---|---|---:|---:|---|"])
            for tx in notable:
                triggered = [name for name, details in tx["heuristics"].items() if details.get("detected")]
                total_out = sum((out.get("value") or 0) for out in tx.get("outputs", []))
                total_btc = f"{total_out / 100000000:.8f}"
                fee_rate_str = f"{tx['fee_rate_sat_vb']:.1f}" if tx.get("fee_rate_sat_vb") is not None else "Unknown"
                lines.append(f"| `{tx['txid'][:18]}...` | {tx['classification']} | {total_btc} | {fee_rate_str} | {', '.join(triggered[:5])} |")
            lines.append("")

    lines.extend(["---", "", "Report generated by the Sherlock Chain Analysis Engine.", ""])
    return "\n".join(lines)
