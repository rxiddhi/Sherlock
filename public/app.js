const state = {
  datasets: [],
  selectedStem: null,
  selectedData: null,
  selectedTxid: null,
  classificationFilter: "",
  heuristicFilter: "",
};
const els = {
  dashboard: document.getElementById("dashboard"),
  healthText: document.getElementById("health-text"),
  datasetList: document.getElementById("dataset-list"),
  fileMeta: document.getElementById("file-meta"),
  summaryCards: document.getElementById("summary-cards"),
  scriptChart: document.getElementById("script-chart"),
  feeChart: document.getElementById("fee-chart"),
  suspiciousList: document.getElementById("suspicious-list"),
  classificationFilter: document.getElementById("classification-filter"),
  heuristicFilter: document.getElementById("heuristic-filter"),
  detailCard: document.getElementById("detail-card"),
  consoleOutput: document.getElementById("console-output"),
  cleanGraph: document.getElementById("clean-graph"),
  xrayCanvas: document.getElementById("xray-graph"),
  btnUpload: document.getElementById("btn-upload"),
  btnExport: document.getElementById("btn-export"),
  btnReadable: document.getElementById("btn-readable"),
  btnCloseReadable: document.getElementById("btn-close-readable"),
  readableModal: document.getElementById("readable-modal"),
  readableBackdrop: document.getElementById("readable-backdrop"),
  readableMeta: document.getElementById("readable-meta"),
  readableSummary: document.getElementById("readable-summary"),
  readableTableBody: document.getElementById("readable-table-body"),
  searchTx: document.getElementById("search-tx"),
  searchStatus: document.getElementById("search-status"),
  uploadModal: document.getElementById("upload-modal"),
  uploadBlk: document.getElementById("upload-blk"),
  uploadRev: document.getElementById("upload-rev"),
  uploadXor: document.getElementById("upload-xor"),
  btnSubmitUpload: document.getElementById("btn-submit-upload"),
};
let simulation;
function addConsoleLine(text) {
  els.consoleOutput.innerHTML = `> ${escapeHtml(text)}`;
}
function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
async function fetchJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Request failed: ${response.status}`);
  return response.json();
}
function formatNumber(value) {
  return new Intl.NumberFormat().format(value ?? 0);
}
function formatPercent(value) {
  return `${(value * 100).toFixed(1)}%`;
}
function formatTimestamp(timestamp) {
  if (!timestamp) return "Unknown";
  return new Intl.DateTimeFormat(undefined, { dateStyle: "short", timeStyle: "short" }).format(new Date(timestamp * 1000));
}
function setSearchStatus(message, isError = false) {
  if (!els.searchStatus) return;
  els.searchStatus.textContent = message;
  els.searchStatus.style.color = isError ? "var(--neon-orange)" : "";
}
function firstBlock() { return state.selectedData?.blocks?.[0] || null; }
function firstBlockTransactions() { return firstBlock()?.transactions || []; }
function detectedHeuristics(tx) {
  return Object.entries(tx.heuristics || {})
    .filter(([, details]) => details && details.detected)
    .map(([name]) => name);
}
function suspiciousScore(tx) {
  const heuristics = detectedHeuristics(tx);
  let score = heuristics.length * 20;
  if (tx.classification && tx.classification !== "simple_payment") score += 25;
  return Math.min(score, 99);
}

function riskDetails(tx) {
  const score = suspiciousScore(tx);
  const heuristics = detectedHeuristics(tx);
  let level = "Low";
  if (score >= 85) level = "Critical";
  else if (score >= 60) level = "High";
  else if (score >= 30) level = "Medium";

  const reasons = [];
  if (heuristics.length) {
    reasons.push(`${heuristics.length} heuristic${heuristics.length === 1 ? "" : "s"} triggered`);
  } else {
    reasons.push("No heuristics triggered");
  }
  if (tx.classification && tx.classification !== "simple_payment") {
    reasons.push(`classified as ${tx.classification}`);
  } else {
    reasons.push("classified as simple_payment");
  }

  return {
    score,
    level,
    reasoning: `${level} risk: ${reasons.join(", ")}.`,
  };
}
window.updateLens = function(event) {
  if (window.innerWidth <= 1400) return;
  const rect = els.dashboard.getBoundingClientRect();
  const x = event.clientX - rect.left;
  const y = event.clientY - rect.top;
  els.dashboard.style.setProperty("--mask-x", `${x}px`);
  els.dashboard.style.setProperty("--mask-y", `${y}px`);
};
window.toggleHud = function(headerEl) {
  const body = headerEl.nextElementSibling;
  const icon = headerEl.querySelector('.toggle-icon');
  if (body.style.display === "none") {
    body.style.display = "flex";
    icon.textContent = "−";
  } else {
    body.style.display = "none";
    icon.textContent = "+";
  }
};
function renderDatasetList() {
  if (!state.datasets.length) {
    els.datasetList.innerHTML = "<div class='muted-text'>No datasets found.</div>";
    return;
  }
  els.datasetList.innerHTML = state.datasets.map(dataset => {
    const ratio = dataset.total_transactions ? dataset.flagged_transactions / dataset.total_transactions : 0;
    const tooltip = `${formatNumber(dataset.flagged_transactions || 0)} flagged transactions out of ${formatNumber(dataset.total_transactions || 0)} total transactions in this dataset.`;
    return `
      <button class="dataset-btn ${state.selectedStem === dataset.stem ? "active" : ""}" data-stem="${escapeHtml(dataset.stem)}">
        <div style="display:flex; flex-direction:column; gap:4px;">
          <strong>${escapeHtml(dataset.file || dataset.stem)}</strong>
          <span class="muted-text" style="font-size:0.7rem;">${formatNumber(dataset.total_transactions || 0)} TXs</span>
        </div>
        <div class="dataset-flag" data-tooltip="${escapeHtml(tooltip)}" title="${escapeHtml(tooltip)}">${formatPercent(ratio)} Flagged</div>
      </button>
    `;
  }).join("");
  document.querySelectorAll(".dataset-btn").forEach(btn => {
    btn.addEventListener("click", () => loadDataset(btn.dataset.stem));
  });
}
function renderSummary() {
  const data = state.selectedData;
  const block = firstBlock();
  if (!data || !block) {
    els.summaryCards.innerHTML = '';
    els.fileMeta.textContent = "Select dataset to load statistics.";
    return;
  }
  const summary = data.analysis_summary || {};
  const flagged = summary.flagged_transactions || 0;
  const flaggedRatio = summary.total_transactions_analyzed ? flagged / summary.total_transactions_analyzed : 0;
  const ratioTooltip = `${formatNumber(flagged)} flagged transactions out of ${formatNumber(summary.total_transactions_analyzed || 0)} total transactions across all parsed blocks in this dataset.`;
  els.fileMeta.innerHTML = `BLK: ${formatNumber(block.block_height)} | ${formatTimestamp(block.timestamp)}`;
  els.summaryCards.innerHTML = `
    <div class="metric"><span class="metric-lbl">BLOCKS</span><span class="metric-val">${formatNumber(data.block_count)}</span></div>
    <div class="metric"><span class="metric-lbl">TX COUNT</span><span class="metric-val">${formatNumber(summary.total_transactions_analyzed || 0)}</span></div>
    <div class="metric"><span class="metric-lbl">FLAGGED</span><span class="metric-val ${flagged ? 'bad' : ''}">${formatNumber(flagged)}</span></div>
    <div class="metric"><span class="metric-lbl">RISK RATIO</span><span class="metric-val metric-hint ${flagged ? 'bad' : ''}" data-tooltip="${escapeHtml(ratioTooltip)}" title="${escapeHtml(ratioTooltip)}">${formatPercent(flaggedRatio)}</span></div>
  `;
}
function renderScriptChart() {
  const distribution = state.selectedData?.analysis_summary?.script_type_distribution;
  if (!distribution) return els.scriptChart.textContent = "No data loaded.";
  els.scriptChart.innerHTML = Object.entries(distribution)
    .sort((a, b) => b[1] - a[1])
    .map(([label, count]) => `<div class="row-item"><span>${escapeHtml(label)}</span><strong>${formatNumber(count)}</strong></div>`)
    .join("");
}
function renderFeeChart() {
  const fee = state.selectedData?.analysis_summary?.fee_rate_stats;
  if (!els.feeChart) return;
  if (!fee) {
    els.feeChart.style.display = "block";
    els.feeChart.innerHTML = "<div class='muted-text'>No fee data.</div>";
    return;
  }
  els.feeChart.style.display = "block";
  els.feeChart.innerHTML = `
    <div class="chart-title">FEE RATE SNAPSHOT</div>
    <div class="row-item"><span>MIN</span><strong>${escapeHtml(String(fee.min_sat_vb ?? 0))} sat/vB</strong></div>
    <div class="row-item"><span>MEDIAN</span><strong>${escapeHtml(String(fee.median_sat_vb ?? 0))} sat/vB</strong></div>
    <div class="row-item"><span>MEAN</span><strong>${escapeHtml(String(fee.mean_sat_vb ?? 0))} sat/vB</strong></div>
    <div class="row-item"><span>MAX</span><strong>${escapeHtml(String(fee.max_sat_vb ?? 0))} sat/vB</strong></div>
  `;
}
function updateFilters() {
  const txs = firstBlockTransactions();
  const classes = new Set();
  const heuristics = new Set();
  txs.forEach(tx => {
    classes.add(tx.classification);
    detectedHeuristics(tx).forEach(h => heuristics.add(h));
  });
  els.classificationFilter.innerHTML = ['<option value="">Class: All</option>']
    .concat([...classes].filter(Boolean).map(v => `<option value="${escapeHtml(v)}">${escapeHtml(v)}</option>`)).join("");
  els.heuristicFilter.innerHTML = ['<option value="">Heuristics: All</option>']
    .concat([...heuristics].filter(Boolean).map(v => `<option value="${escapeHtml(v)}">${escapeHtml(v)}</option>`)).join("");
  els.classificationFilter.value = state.classificationFilter;
  els.heuristicFilter.value = state.heuristicFilter;
}
function filteredTransactions() {
  return firstBlockTransactions().filter(tx => {
    const classMatch = !state.classificationFilter || tx.classification === state.classificationFilter;
    const heurMatch = !state.heuristicFilter || detectedHeuristics(tx).includes(state.heuristicFilter);
    return classMatch && heurMatch;
  });
}
function renderSuspiciousList(rows = filteredTransactions()) {
  const counts = new Map();
  rows.forEach(tx => detectedHeuristics(tx).forEach(n => counts.set(n, (counts.get(n) || 0) + 1)));
  const top = [...counts.entries()].sort((a,b) => b[1] - a[1]).slice(0, 4);
  if (!top.length) return els.suspiciousList.innerHTML = "<div class='muted-text'>No suspicious flows detected.</div>";
  els.suspiciousList.innerHTML = top.map(([name, count]) => `
    <div class="row-item hot">
      <span>${escapeHtml(name)}</span>
      <strong>${formatNumber(count)} HITS</strong>
    </div>
  `).join("");
}
function renderDetail(tx) {
  if (!tx) {
    els.detailCard.innerHTML = "No transaction selected. Click a node in the clustered first-block view to inspect its details.";
    return;
  }
  const heuristics = detectedHeuristics(tx);
  const risk = riskDetails(tx);
  const badgeHtml = heuristics.map(h => {
    let tooltip = "Flagged due to anomalous cluster behavior.";
    if (h === 'change_address_anomaly' || h.includes('change')) tooltip = "Change output detected with reused or anomalous signatures.";
    else if (h === 'round_number_payment' || h.includes('round')) tooltip = "Payment amount contains unnaturally low entropy.";
    else if (h === 'address_reuse' || h.includes('reuse')) tooltip = "Address appears in multiple unexpected inputs.";
    else if (tx.heuristics[h] && tx.heuristics[h].confidence) tooltip = `System Confidence: ${tx.heuristics[h].confidence}`;
    return `<span class="badge" data-tooltip="${escapeHtml(tooltip)}">${escapeHtml(h.replaceAll("_", " "))}</span>`;
  }).join("");
  els.detailCard.innerHTML = `
    <div style="margin-bottom: 8px;">
      <strong style="color:var(--text-primary)">TXID</strong><br/>
      <span style="font-size:0.75rem">${escapeHtml(tx.txid)}</span>
    </div>
    <div style="display:flex; gap: 10px; margin-bottom: 8px;">
      <div><strong>CLASS</strong><br/><span style="color:var(--phosphor-green)">${escapeHtml(tx.classification)}</span></div>
      <div>
        <strong>RISK</strong><br/>
        <span class="risk-pill risk-${risk.level.toLowerCase()}" data-tooltip="${escapeHtml(risk.reasoning)}">${escapeHtml(risk.level)}</span>
      </div>
    </div>
    <div style="border-top: 1px dotted var(--border-dim); padding-top: 8px; margin-top: 8px;">
      <strong>TRIGGERS:</strong><br/>
      ${heuristics.length ? badgeHtml : "NONE"}
    </div>
  `;
}
function renderReadableOutput(rows = filteredTransactions()) {
  const data = state.selectedData;
  const block = firstBlock();
  const summary = data?.analysis_summary || {};
  els.readableMeta.textContent = data
    ? `${data.file || state.selectedStem} · Block ${block?.block_height ?? "Unknown"} · Showing ${formatNumber(rows.length)} sampled first-block transactions`
    : "No dataset loaded.";
  els.readableSummary.innerHTML = data ? `
    <div class="metric"><span class="metric-lbl">TOTAL TX</span><span class="metric-val">${formatNumber(summary.total_transactions_analyzed || 0)}</span></div>
    <div class="metric"><span class="metric-lbl">FLAGGED</span><span class="metric-val ${summary.flagged_transactions ? "bad" : ""}">${formatNumber(summary.flagged_transactions || 0)}</span></div>
    <div class="metric"><span class="metric-lbl">BLOCKS</span><span class="metric-val">${formatNumber(data.block_count || 0)}</span></div>
    <div class="metric"><span class="metric-lbl">FILTERED ROWS</span><span class="metric-val">${formatNumber(rows.length)}</span></div>
  ` : "";
  if (!rows.length) {
    els.readableTableBody.innerHTML = "<tr><td colspan='4'>No transactions match the current filters.</td></tr>";
    return;
  }
  const topRows = rows
    .slice()
    .sort((a, b) => suspiciousScore(b) - suspiciousScore(a))
    .slice(0, 80);
  els.readableTableBody.innerHTML = topRows.map((tx) => {
    const heuristics = detectedHeuristics(tx);
    const risk = riskDetails(tx);
    return `
      <tr data-txid="${escapeHtml(tx.txid)}">
        <td class="txid-cell">${escapeHtml(tx.txid)}</td>
        <td>${escapeHtml(tx.classification || "unknown")}</td>
        <td>${escapeHtml(heuristics.join(", ") || "none")}</td>
        <td><span class="risk-pill risk-${escapeHtml(risk.level.toLowerCase())}" data-tooltip="${escapeHtml(risk.reasoning)}">${escapeHtml(risk.level)}</span></td>
      </tr>
    `;
  }).join("");
  els.readableTableBody.querySelectorAll("tr[data-txid]").forEach((row) => {
    row.addEventListener("click", () => {
      const txid = row.dataset.txid;
      const tx = firstBlockTransactions().find((item) => item.txid === txid);
      if (!tx) return;
      state.selectedTxid = tx.txid;
      renderDetail(tx);
      renderGraphD3(filteredTransactions());
      closeReadableOutput();
      addConsoleLine(`READABLE VIEW JUMPED TO: ${tx.txid.slice(0, 10)}...`);
    });
  });
}
function openReadableOutput() {
  renderReadableOutput();
  els.readableModal.classList.remove("hidden");
  els.readableModal.setAttribute("aria-hidden", "false");
}
function closeReadableOutput() {
  els.readableModal.classList.add("hidden");
  els.readableModal.setAttribute("aria-hidden", "true");
}
function buildGraphModel(rows) {
  const sample = rows.slice(0, 60);
  const clusters = new Map();
  sample.forEach((tx) => {
    const key = tx.classification || "unknown";
    if (!clusters.has(key)) clusters.set(key, []);
    clusters.get(key).push(tx);
  });
  const nodes = [
    { id: "hub", label: firstBlock() ? `BLK_${firstBlock().block_height}` : "BLOCK", type: "hub" }
  ];
  const links = [];
  [...clusters.keys()].forEach((key) => {
    const txs = clusters.get(key) || [];
    const suspiciousCount = txs.filter((tx) => suspiciousScore(tx) >= 30).length;
    const clusterId = `cluster-${key}`;
    nodes.push({
      id: clusterId,
      label: key.toUpperCase(),
      subLabel: `${txs.length}TX`,
      type: "cluster",
      suspicious: suspiciousCount > 0
    });
    links.push({ source: "hub", target: clusterId, suspicious: suspiciousCount > 0 });
    txs.forEach((tx) => {
      const score = suspiciousScore(tx);
      const txId = `tx-${tx.txid}`;
      nodes.push({
        id: txId,
        txid: tx.txid,
        label: tx.txid.slice(0, 4),
        type: "tx",
        clusterKey: key, 
        suspicious: score >= 30,
        selected: tx.txid === state.selectedTxid
      });
      links.push({ source: clusterId, target: txId, suspicious: score >= 30 });
    });
  });
  return { nodes, links };
}
function renderGraphD3(rows = filteredTransactions()) {
  els.cleanGraph.innerHTML = ''; 
  if (simulation) simulation.stop();
  if (!rows.length) return;
  const model = buildGraphModel(rows);
  const width = els.cleanGraph.clientWidth || 800;
  const height = els.cleanGraph.clientHeight || 600;
  els.xrayCanvas.width = width;
  els.xrayCanvas.height = height;
  const ctx = els.xrayCanvas.getContext("2d");
  const svg = d3.select("#clean-graph");
  svg.append("defs").selectAll("marker")
    .data(["arrow", "arrow-hot"])
    .enter().append("marker")
      .attr("id", d => d)
      .attr("viewBox", "0 -5 10 10")
      .attr("refX", 15)
      .attr("refY", 0)
      .attr("markerWidth", 6)
      .attr("markerHeight", 6)
      .attr("orient", "auto")
    .append("path")
      .attr("d", "M0,-5L10,0L0,5")
      .attr("fill", d => d === 'arrow-hot' ? 'var(--neon-orange)' : 'var(--text-muted)');
  const link = svg.append("g")
      .selectAll("path")
      .data(model.links)
      .enter().append("path")
      .attr("class", d => `link ${d.suspicious ? "suspicious" : ""}`)
      .attr("marker-end", d => `url(#${d.suspicious ? 'arrow-hot' : 'arrow'})`);
  const node = svg.append("g")
      .selectAll("circle")
      .data(model.nodes)
      .enter().append("circle")
      .attr("class", d => `node ${d.type} ${d.suspicious ? "suspicious" : ""}`)
      .attr("fill", null)
      .attr("stroke", d => d.selected ? 'var(--phosphor-green)' : null)
      .attr("stroke-width", d => d.selected ? 3 : null)
      .on("click", (event, d) => {
         if (d.txid) {
           state.selectedTxid = d.txid;
           renderDetail(rows.find(tx => tx.txid === d.txid));
           renderGraphD3(rows); 
           addConsoleLine(`INSPECTING TXID: ${d.txid}`);
         }
      })
      .call(d3.drag()
          .on("start", dragstarted)
          .on("drag", dragged)
          .on("end", dragended));
  const labels = svg.append("g").selectAll("text")
      .data(model.nodes.filter(n => n.type !== 'tx'))
      .enter().append("text")
      .attr("class", "node-icon")
      .text(d => d.type === 'hub' ? '⛓' : '❖');
  simulation = d3.forceSimulation(model.nodes)
      .force("link", d3.forceLink(model.links).id(d => d.id).distance(d => d.target.type === 'tx' ? 30 : 120))
      .force("charge", d3.forceManyBody().strength(d => d.type === 'hub' ? -600 : (d.type === 'cluster' ? -300 : -50)))
      .force("center", d3.forceCenter(width / 2, height / 2))
      .on("tick", ticked);
  function ticked() {
    link.attr("d", d => {
        const dx = d.target.x - d.source.x;
        const dy = d.target.y - d.source.y;
        const dr = Math.sqrt(dx * dx + dy * dy) * 2; 
        return `M${d.source.x},${d.source.y}A${dr},${dr} 0 0,1 ${d.target.x},${d.target.y}`;
    });
    node.attr("cx", d => d.x).attr("cy", d => d.y);
    labels.attr("x", d => d.x).attr("y", d => d.y);
    ctx.clearRect(0, 0, width, height);
    ctx.strokeStyle = "rgba(51, 255, 0, 0.4)";
    ctx.lineWidth = 1;
    const hubNode = model.nodes.find((node) => node.type === "hub");
    model.links.forEach((l) => {
        ctx.beginPath();
        ctx.moveTo(l.source.x, l.source.y);
        ctx.lineTo(l.target.x, l.target.y);
        ctx.stroke();
    });
    ctx.fillStyle = "#33FF00";
    ctx.font = "10px 'JetBrains Mono', monospace";
    function drawLabelBox(text, x, y, align = "center", accent = false) {
        const paddingX = 8;
        const metrics = ctx.measureText(text);
        const boxWidth = metrics.width + paddingX * 2;
        const boxHeight = 20;
        let left = x - boxWidth / 2;
        if (align === "left") {
            left = x;
        } else if (align === "right") {
            left = x - boxWidth;
        }
        left = Math.max(10, Math.min(left, width - boxWidth - 10));
        const top = y - boxHeight / 2;
        ctx.save();
        ctx.fillStyle = "rgba(10, 10, 12, 0.82)";
        ctx.strokeStyle = accent ? "rgba(255, 170, 0, 0.45)" : "rgba(51, 255, 0, 0.35)";
        ctx.lineWidth = 1;
        ctx.fillRect(left, top, boxWidth, boxHeight);
        ctx.strokeRect(left, top, boxWidth, boxHeight);
        ctx.fillStyle = accent ? "#ffb347" : "#33FF00";
        ctx.textAlign = "left";
        ctx.textBaseline = "middle";
        const textX = left + paddingX;
        ctx.fillText(text, textX, y);
        ctx.restore();
    }
    model.nodes.forEach((n) => {
        const s = n.type === 'hub' ? 16 : (n.type === 'cluster' ? 10 : 4);
        ctx.fillRect(n.x - s/2, n.y - s/2, s, s);
        let row1 = n.type === 'hub' ? `BLK: ${n.label}` : (n.type === 'cluster' ? `CLUSTER: ${n.label}` : "");
        let row2 = n.suspicious ? "RISK: HIGH" : "STATUS: OK";
        if (n.type === 'hub') {
           ctx.textAlign = "center";
           if (row1) ctx.fillText(row1, n.x, n.y - 26);
           ctx.fillText(row2, n.x, n.y - 12);
        } else if (n.type === 'cluster') {
           const dx = n.x - (hubNode?.x ?? width / 2);
           const dy = n.y - (hubNode?.y ?? height / 2);
           const distance = Math.hypot(dx, dy) || 1;
           const ux = dx / distance;
           const uy = dy / distance;
           const labelX = n.x + ux * 88;
           const labelY = n.y + uy * 88;
           row1 = n.label.replaceAll("_", " ");
           drawLabelBox(row1, labelX, labelY, ux >= 0 ? "left" : "right");
           drawLabelBox(row2, labelX, labelY + 24, ux >= 0 ? "left" : "right", true);
        } else {
           ctx.textAlign = "center";
           ctx.textBaseline = "alphabetic";
        }
        if (n.txid && n.selected) {
           ctx.fillText(`0x${n.txid.slice(0, 8).toUpperCase()}`, n.x, n.y + 14);
        }
    });
  }
  function dragstarted(event, d) {
    if (!event.active) simulation.alphaTarget(0.3).restart();
    d.fx = d.x; d.fy = d.y;
  }
  function dragged(event, d) {
    d.fx = event.x; d.fy = event.y;
  }
  function dragended(event, d) {
    if (!event.active) simulation.alphaTarget(0);
    d.fx = null; d.fy = null;
  }
}
function renderAll() {
  const rows = filteredTransactions();
  if (rows.length > 0 && !rows.find(tx => tx.txid === state.selectedTxid)) {
      state.selectedTxid = rows[0].txid;
      renderDetail(rows[0]);
  } else if (rows.length === 0) {
      state.selectedTxid = null;
      renderDetail(null);
  } else if (state.selectedTxid) {
      renderDetail(rows.find(tx => tx.txid === state.selectedTxid));
  }
  renderSuspiciousList(rows);
  renderGraphD3(rows);
  if (!els.readableModal.classList.contains("hidden")) {
    renderReadableOutput(rows);
  }
}
function performTxSearch(rawQuery, options = {}) {
  const query = String(rawQuery ?? "").trim().toLowerCase();
  const announceNoMatch = Boolean(options.announceNoMatch);
  const txs = firstBlockTransactions();

  if (!query) {
    setSearchStatus("SEARCH SCOPE: FIRST-BLOCK TXIDS");
    return false;
  }
  if (query.length < 3) {
    setSearchStatus("TYPE AT LEAST 3 CHARACTERS TO SEARCH FIRST-BLOCK TXIDS.");
    return false;
  }
  if (!txs.length) {
    setSearchStatus("NO FIRST-BLOCK TRANSACTION DATA AVAILABLE FOR SEARCH.", true);
    if (announceNoMatch) {
      addConsoleLine("SEARCH UNAVAILABLE: FIRST-BLOCK TRANSACTION DATA NOT LOADED.");
    }
    return false;
  }

  const exactMatch = txs.find((tx) => tx.txid.toLowerCase() === query);
  const partialMatch = exactMatch || txs.find((tx) => tx.txid.toLowerCase().includes(query));
  if (!partialMatch) {
    setSearchStatus(`NO FIRST-BLOCK TXID MATCH FOR "${query.slice(0, 18)}${query.length > 18 ? "..." : ""}"`, true);
    if (announceNoMatch) {
      addConsoleLine(`SEARCH MISS: ${query.slice(0, 12)}...`);
    }
    return false;
  }

  state.selectedTxid = partialMatch.txid;
  renderDetail(partialMatch);
  renderGraphD3(filteredTransactions());
  setSearchStatus(`MATCHED FIRST-BLOCK TXID: ${partialMatch.txid.slice(0, 16)}...`);
  addConsoleLine(`SEARCH MATCH: ${partialMatch.txid.substring(0, 8)}...`);
  return true;
}
async function loadDataset(stem) {
  addConsoleLine(`LOADING DATASET: ${stem}`);
  try {
    state.selectedStem = stem;
    renderDatasetList();
    state.selectedData = await fetchJson(`/api/blocks/${stem}`);
    state.selectedTxid = null;
    renderSummary();
    renderScriptChart();
    renderFeeChart();
    updateFilters();
    if (els.searchTx) {
      els.searchTx.value = "";
    }
    setSearchStatus("SEARCH SCOPE: FIRST-BLOCK TXIDS");
    renderAll();
    addConsoleLine(`DATASET LOADED. ${formatNumber(state.selectedData?.block_count)} BLOCKS VALIDATED.`);
  } catch (err) {
    addConsoleLine(`ERROR LOADING DATASET: ${err.message}`);
  }
}
async function refresh() {
  addConsoleLine("SCANNING API HEALTH...");
  try {
    const health = await fetchJson("/api/health");
    els.healthText.textContent = health.ok ? "PARSER: ACTIVE" : "PARSER: ERROR";
  } catch (error) {
    els.healthText.textContent = "API OFFLINE";
  }
  const payload = await fetchJson("/api/blocks");
  state.datasets = payload.blocks || [];
  if (!state.selectedStem && state.datasets.length) {
    state.selectedStem = state.datasets[0].stem;
  }
  renderDatasetList();
  if (state.selectedStem) {
    await loadDataset(state.selectedStem);
  }
}

els.btnUpload.addEventListener("click", () => {
    els.uploadModal.classList.remove('hidden');
    els.uploadModal.setAttribute('aria-hidden', 'false');
});

els.btnSubmitUpload?.addEventListener('click', async () => {
    const blkFile = els.uploadBlk.files[0];
    const revFile = els.uploadRev.files[0];
    const xorFile = els.uploadXor.files[0];

    if (!blkFile || !xorFile) {
        alert("Block data (.dat) and XOR key (xor.dat) are required.");
        return;
    }

    addConsoleLine("READING FILES...");

    const readBase64 = (file) => new Promise((resolve) => {
        if (!file) return resolve("");
        const reader = new FileReader();
        reader.onload = e => {
            const result = e.target.result;
            // Handle both data URI and raw string formats
            resolve(result.includes(',') ? result.split(',')[1] : btoa(result));
        };
        reader.readAsDataURL(file);
    });

    els.btnSubmitUpload.innerText = "ANALYZING...";

    try {
        const blk_b64 = await readBase64(blkFile);
        const rev_b64 = await readBase64(revFile);
        const xor_b64 = await readBase64(xorFile);
        
        const stem = blkFile.name.replace(/\.[^/.]+$/, "");

        addConsoleLine("UPLOADING FOR ANALYSIS...");
        const res = await fetch("/api/analyze", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ stem, blk_dat: blk_b64, rev_dat: rev_b64, xor_dat: xor_b64 })
        });
        
        const data = await res.json();
        if (!data.ok) throw new Error(data.error?.message || "Analysis failed");

        addConsoleLine("ANALYSIS COMPLETE. REFRESHING.");
        els.uploadModal.classList.add('hidden');
        els.uploadModal.setAttribute('aria-hidden', 'true');
        
        state.selectedStem = stem;
        await refresh();
    } catch (err) {
        alert("Upload failed: " + err.message);
        addConsoleLine("ERROR: UPLOAD FAILED");
    } finally {
        els.btnSubmitUpload.innerText = "ANALYZE";
    }
});

els.classificationFilter.addEventListener("change", (e) => { state.classificationFilter = e.target.value; renderAll(); });
els.heuristicFilter.addEventListener("change", (e) => { state.heuristicFilter = e.target.value; renderAll(); });
els.btnExport.addEventListener("click", () => {
    if (!state.selectedData) return addConsoleLine("ERROR: NO DATA LOADED TO EXPORT.");
    const md = [
        `# Sherlock Analysis Report`,
        `**Source:** ${state.selectedStem || 'Unknown'}`,
        `**Analyzed TXs:** ${state.selectedData.analysis_summary?.total_transactions_analyzed || 0}`,
        ``,
        `## Flagged/Suspicious Transactions`
    ];
    const rows = firstBlockTransactions().filter(tx => suspiciousScore(tx) >= 30);
    if (!rows.length) md.push("*No highly suspicious transactions detected.*");
    rows.forEach(tx => {
        const risk = riskDetails(tx);
        
        // Calculate total output value
        let totalOut = 0;
        if (tx.outputs) {
            tx.outputs.forEach(out => { totalOut += (out.value || 0); });
        }
        const totalBtc = (totalOut / 100000000).toFixed(8);
        
        md.push(`### \`${tx.txid}\``);
        md.push(`- **Classification:** ${tx.classification}`);
        md.push(`- **Total Value:** ${totalBtc} BTC`);
        if (tx.fee_rate_sat_vb !== undefined && tx.fee_rate_sat_vb !== null) {
             md.push(`- **Fee Rate:** ${tx.fee_rate_sat_vb.toFixed(1)} sat/vB`);
        }
        md.push(`- **Triggers:** ${detectedHeuristics(tx).join(", ") || 'Manual'}`);
        md.push(`- **Risk:** ${risk.level} (${risk.score}/99)`);
        md.push(`- **Reasoning:** ${risk.reasoning}`);
        md.push(``);
    });
    const blob = new Blob([md.join("\n")], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `SherlockReport_${state.selectedStem || 'export'}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    addConsoleLine("REPORT EXPORTED AS MARKDOWN.");
});
els.btnReadable.addEventListener("click", () => {
    if (!state.selectedData) {
        addConsoleLine("ERROR: LOAD A DATASET BEFORE OPENING READABLE OUTPUT.");
        return;
    }
    openReadableOutput();
    addConsoleLine("OUTPUT PANEL OPENED.");
});
els.btnCloseReadable.addEventListener("click", closeReadableOutput);
els.readableBackdrop.addEventListener("click", closeReadableOutput);
els.searchTx.addEventListener("input", (e) => {
    performTxSearch(e.target.value);
});
els.searchTx.addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    performTxSearch(event.target.value, { announceNoMatch: true });
});
window.addEventListener('resize', () => {
    if (state.selectedData) renderGraphD3(filteredTransactions());
});
window.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !els.readableModal.classList.contains("hidden")) {
        closeReadableOutput();
    }
});
refresh().catch(err => addConsoleLine(`FATAL: ${err.message}`));

// Global Tooltip Logic
const globalTooltip = document.createElement("div");
globalTooltip.className = "global-tooltip";
document.body.appendChild(globalTooltip);

document.addEventListener("mouseover", (e) => {
  const target = e.target.closest("[data-tooltip]");
  if (!target) {
    globalTooltip.classList.remove("visible");
    return;
  }
  const text = target.getAttribute("data-tooltip");
  if (!text) return;

  globalTooltip.innerHTML = text;
  globalTooltip.classList.add("visible");
  
  const rect = target.getBoundingClientRect();
  let left = rect.left + rect.width / 2;
  let top = rect.top;
  
  globalTooltip.style.left = `${left}px`;
  globalTooltip.style.top = `${top}px`;
  
  // Prevent off-screen
  const tipRect = globalTooltip.getBoundingClientRect();
  if (left - tipRect.width / 2 < 10) {
    globalTooltip.style.left = `${tipRect.width / 2 + 10}px`;
  } else if (left + tipRect.width / 2 > window.innerWidth - 10) {
    globalTooltip.style.left = `${window.innerWidth - tipRect.width / 2 - 10}px`;
  }
});

document.addEventListener("mouseout", (e) => {
  const target = e.target.closest("[data-tooltip]");
  if (target) {
    // Check if moving to tooltip itself to avoid flicker (though pointer-events is none)
    globalTooltip.classList.remove("visible");
  }
});

window.addEventListener("scroll", () => {
    globalTooltip.classList.remove("visible");
}, true);
