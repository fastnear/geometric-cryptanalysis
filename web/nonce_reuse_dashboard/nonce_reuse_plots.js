// nonce_reuse_plots.js
// Minimal CSV -> r/s extraction -> duplicate-r plots (Plotly). No external deps.
// Ground truth: PS3 nonce reuse shows vertical columns in s-vs-r scatter.
// Android weak RNG shows similar pattern (fewer duplicates but still present).

/**
 * Draw nonce reuse visualizations from CSV data.
 *
 * Ground Truth Invariants:
 * - PS3 (2010): Vertical columns in scatter (many sigs share identical r due to k reuse)
 * - Android CVE-2013-7372: Some duplicate-r groups (weak PRNG)
 * - Secure baseline: Diffuse cloud, no columns (all r values unique)
 *
 * @param {string} csvText - CSV content with r,s columns (hex format)
 * @param {object} outIds - DOM element IDs: {scatter, bars, table}
 * @returns {object} Analysis results: {nRows, nUniqueR, nDupGroups, topGroups}
 */
export function drawNonceReuseFromCsv(csvText, outIds = {
  scatter: 'plot-rs',
  scatter3d: 'plot-rs-3d',
  bars: 'plot-dup-bars',
  table: 'dup-table'
}) {
  const rows = parseCSV(csvText.trim());
  if (rows.length < 2) {
    throw new Error('CSV must have at least header + 1 data row');
  }

  // Heuristic column names
  const colR = guessCol(rows[0], ['r', 'R', 'sig_r', 'signature_r', 'ecdsa_r', 'r_hex']);
  const colS = guessCol(rows[0], ['s', 'S', 'sig_s', 'signature_s', 'ecdsa_s', 's_hex']);

  if (colR < 0 || colS < 0) {
    throw new Error(`Could not find r/s columns. Headers: ${rows[0].join(', ')}`);
  }

  // Parse data rows
  const data = rows.slice(1).map((r, i) => ({
    idx: i,
    rHex: String(r[colR]).replace(/^0x/, '').toLowerCase(),
    sHex: String(r[colS]).replace(/^0x/, '').toLowerCase()
  })).filter(d => d.rHex && d.sHex && d.rHex !== 'nan' && d.sHex !== 'nan');

  if (data.length === 0) {
    throw new Error('No valid data rows found');
  }

  // hex -> BigInt -> Number (lower 53 bits safe for scatter)
  // We only use low bits for visualization; grouping uses full hex
  const toNum = (hex) => {
    try {
      return Number(BigInt('0x' + hex) & ((1n << 53n) - 1n));
    } catch (e) {
      console.warn(`Failed to parse hex: ${hex}`, e);
      return 0;
    }
  };

  data.forEach(d => {
    d.rNum = toNum(d.rHex);
    d.sNum = toNum(d.sHex);
  });

  // Group by rHex (full precision for duplicate detection)
  const groups = new Map();
  data.forEach(d => {
    if (!groups.has(d.rHex)) {
      groups.set(d.rHex, []);
    }
    groups.get(d.rHex).push(d);
  });

  // Build scatter traces: one per group with size>1 (highlight) + a "singletons" trace
  const singles = [];
  const multiTraces = [];
  const colors = generateColors(20); // Color palette for duplicate groups
  let colorIdx = 0;

  // Sort groups by size (largest first) for consistent coloring
  const sortedGroups = Array.from(groups.entries())
    .sort((a, b) => b[1].length - a[1].length);

  for (const [rHex, arr] of sortedGroups) {
    if (arr.length === 1) {
      singles.push(arr[0]);
      continue;
    }

    // Each duplicate-r group gets its own trace (creates vertical column in scatter)
    multiTraces.push({
      x: arr.map(p => p.rNum),
      y: arr.map(p => p.sNum),
      mode: 'markers',
      type: 'scattergl',
      name: `r=${short(rHex)} ×${arr.length}`,
      marker: {
        size: 8,
        opacity: 0.7,
        color: colors[colorIdx % colors.length]
      },
      text: arr.map(p => `Index: ${p.idx}<br>r: ${short(rHex)}<br>s: ${short(p.sHex)}`),
      hoverinfo: 'text'
    });
    colorIdx++;
  }

  // Singletons (unique r values) - should be all points for secure baseline
  const singleTrace = {
    x: singles.map(p => p.rNum),
    y: singles.map(p => p.sNum),
    mode: 'markers',
    type: 'scattergl',
    name: `unique r (${singles.length})`,
    marker: {
      size: 4,
      opacity: 0.4,
      color: 'rgba(150,150,150,0.5)'
    },
    text: singles.map(p => `Index: ${p.idx}<br>r: ${short(p.rHex)}<br>s: ${short(p.sHex)}`),
    hoverinfo: 'text'
  };

  const traces = multiTraces.concat(singleTrace);

  // Plot 1: Scatter (vertical columns = duplicate r = nonce reuse)
  Plotly.newPlot(outIds.scatter, traces, {
    title: {
      text: 'ECDSA Nonce Reuse Detection: s vs r<br><sub>Vertical columns indicate duplicate r (same nonce k)</sub>',
      font: { size: 16 }
    },
    xaxis: {
      title: 'r (low 53 bits for display)',
      type: 'linear'
    },
    yaxis: {
      title: 's (low 53 bits for display)',
      type: 'linear'
    },
    legend: {
      orientation: 'v',
      x: 1.02,
      y: 1,
      xanchor: 'left'
    },
    margin: { l: 60, r: 200, t: 80, b: 60 },
    hovermode: 'closest'
  }, { responsive: true });

  // Plot 1b: 3D Scatter showing vertical stacking (duplicate r = nonce reuse in 3D)
  if (outIds.scatter3d && document.getElementById(outIds.scatter3d)) {
    // Create 3D traces
    const traces3d = [];
    const indices = data.map((_, i) => i);

    // Multitraces for duplicate groups (vertical columns in 3D)
    for (const [rHex, arr] of sortedGroups) {
      if (arr.length === 1) continue;

      traces3d.push({
        x: arr.map(p => p.rNum),
        y: arr.map(p => p.sNum),
        z: arr.map(p => p.idx),
        mode: 'markers',
        type: 'scatter3d',
        name: `r=${short(rHex)} ×${arr.length}`,
        marker: {
          size: 5,
          opacity: 0.8,
          color: colors[traces3d.length % colors.length]
        },
        text: arr.map(p => `Index: ${p.idx}<br>r: ${short(rHex)}<br>s: ${short(p.sHex)}`),
        hoverinfo: 'text'
      });
    }

    // Singletons (unique r values)
    if (singles.length > 0) {
      traces3d.push({
        x: singles.map(p => p.rNum),
        y: singles.map(p => p.sNum),
        z: singles.map(p => p.idx),
        mode: 'markers',
        type: 'scatter3d',
        name: `unique r (${singles.length})`,
        marker: {
          size: 3,
          opacity: 0.5,
          color: 'rgba(150,150,150,0.5)'
        },
        text: singles.map(p => `Index: ${p.idx}<br>r: ${short(p.rHex)}<br>s: ${short(p.sHex)}`),
        hoverinfo: 'text'
      });
    }

    Plotly.newPlot(outIds.scatter3d, traces3d, {
      title: {
        text: '3D View: Vertical Stacking = Nonce Reuse<br><sub>Points with same r-value stack vertically across signature indices</sub>',
        font: { size: 16 }
      },
      scene: {
        xaxis: { title: 'r (low 53 bits)', type: 'linear' },
        yaxis: { title: 's (low 53 bits)', type: 'linear' },
        zaxis: { title: 'Signature Index', type: 'linear' },
        camera: {
          eye: { x: 1.5, y: 1.5, z: 1.3 }
        }
      },
      legend: {
        orientation: 'v',
        x: 1.02,
        y: 1,
        xanchor: 'left'
      },
      margin: { l: 0, r: 200, t: 80, b: 0 },
      hovermode: 'closest'
    }, { responsive: true });
  }

  // Plot 2: Histogram of group sizes
  const counts = Array.from(groups.values()).map(arr => arr.length);
  const hist = countBy(counts);
  const sizes = Object.keys(hist).map(k => Number(k)).sort((a, b) => a - b);

  const bars = [{
    x: sizes,
    y: sizes.map(k => hist[k]),
    type: 'bar',
    name: 'group size',
    marker: {
      color: sizes.map(s => s === 1 ? 'rgba(150,150,150,0.6)' : 'rgba(220,50,50,0.8)')
    },
    text: sizes.map(k => `Size ${k}: ${hist[k]} groups`),
    hoverinfo: 'text'
  }];

  Plotly.newPlot(outIds.bars, bars, {
    title: {
      text: 'Duplicate R Group Sizes<br><sub>Secure baseline: all groups size 1 (no duplicates)</sub>',
      font: { size: 16 }
    },
    xaxis: {
      title: 'Group size (signatures sharing identical r)',
      type: 'linear'
    },
    yaxis: {
      title: 'Frequency (number of groups)',
      type: 'log'
    },
    margin: { l: 60, r: 20, t: 80, b: 60 },
    bargap: 0.1
  }, { responsive: true });

  // Table: top duplicate r bins
  const dupRows = Array.from(groups.entries())
    .filter(([, arr]) => arr.length > 1)
    .sort((a, b) => b[1].length - a[1].length)
    .slice(0, 20)
    .map(([rHex, arr]) => ({
      rHex: rHex,
      count: arr.length,
      sampleIdx: arr.slice(0, 8).map(x => x.idx).join(', ') + (arr.length > 8 ? ', ...' : '')
    }));

  renderTable(dupRows, outIds.table);

  // Return analysis summary
  return {
    nRows: data.length,
    nUniqueR: groups.size,
    nDupGroups: dupRows.length,
    maxGroupSize: dupRows.length > 0 ? dupRows[0].count : 1,
    topGroups: dupRows.slice(0, 5)
  };
}

// ---------- Helper Functions ----------

/**
 * Parse CSV text into array of arrays.
 * Simple parser (no quoted fields with commas).
 */
function parseCSV(text) {
  const lines = text.split(/\r?\n/);
  return lines
    .filter(l => l.trim().length > 0)
    .map(line => {
      // Minimal CSV (no complex quoting); adequate for test datasets
      return line.split(',').map(s => s.trim());
    });
}

/**
 * Guess column index by name (case-insensitive).
 */
function guessCol(headerRow, names) {
  const low = headerRow.map(s => s.toLowerCase());
  for (const n of names) {
    const i = low.indexOf(n.toLowerCase());
    if (i >= 0) return i;
  }
  return -1;
}

/**
 * Shorten hex string for display.
 */
function short(h) {
  if (!h) return '(null)';
  return '0x' + (h.length > 12 ? h.slice(0, 10) + '…' : h);
}

/**
 * Count occurrences in array.
 */
function countBy(arr) {
  const m = {};
  for (const v of arr) {
    m[v] = (m[v] || 0) + 1;
  }
  return m;
}

/**
 * Generate distinct colors for traces.
 */
function generateColors(n) {
  const colors = [
    'rgba(220,50,50,0.8)',    // red
    'rgba(50,120,220,0.8)',   // blue
    'rgba(50,180,80,0.8)',    // green
    'rgba(220,120,50,0.8)',   // orange
    'rgba(150,50,220,0.8)',   // purple
    'rgba(220,180,50,0.8)',   // yellow
    'rgba(50,180,180,0.8)',   // cyan
    'rgba(220,50,150,0.8)',   // magenta
    'rgba(120,180,50,0.8)',   // lime
    'rgba(180,50,120,0.8)',   // pink
    'rgba(50,80,180,0.8)',    // navy
    'rgba(180,120,50,0.8)',   // brown
    'rgba(80,180,180,0.8)',   // teal
    'rgba(180,80,180,0.8)',   // violet
    'rgba(180,180,50,0.8)',   // olive
    'rgba(220,80,80,0.8)',    // coral
    'rgba(80,140,220,0.8)',   // sky
    'rgba(140,80,220,0.8)',   // indigo
    'rgba(220,140,80,0.8)',   // tan
    'rgba(80,220,140,0.8)'    // mint
  ];
  return colors;
}

/**
 * Render duplicate-r table.
 */
function renderTable(rows, tableId) {
  const el = document.getElementById(tableId);
  if (!el) {
    console.warn(`Table element #${tableId} not found`);
    return;
  }

  if (rows.length === 0) {
    el.innerHTML = '<p class="text-green-600 font-semibold p-4">✓ No duplicate r-values detected (secure baseline)</p>';
    return;
  }

  const html = [
    '<div class="overflow-x-auto">',
    '<table class="min-w-full text-sm border-collapse">',
    '<thead class="bg-gray-100">',
    '<tr>',
    '<th class="text-left px-3 py-2 border">R Value (hex)</th>',
    '<th class="text-left px-3 py-2 border">Count</th>',
    '<th class="text-left px-3 py-2 border">Sample Indices</th>',
    '</tr>',
    '</thead>',
    '<tbody>',
    ...rows.map((r, i) => {
      const bgClass = i % 2 === 0 ? 'bg-white' : 'bg-gray-50';
      const severity = r.count > 10 ? 'text-red-700 font-bold' : r.count > 3 ? 'text-orange-600' : 'text-gray-700';
      return `<tr class="${bgClass}">
        <td class="px-3 py-2 border font-mono text-xs">${short(r.rHex)}</td>
        <td class="px-3 py-2 border ${severity}">${r.count}</td>
        <td class="px-3 py-2 border text-xs">${r.sampleIdx}</td>
      </tr>`;
    }),
    '</tbody>',
    '</table>',
    '</div>'
  ].join('');

  el.innerHTML = html;
}
