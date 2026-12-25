(() => {
  const state = {
    data: null,
    nodeMap: new Map(),
    view: {
      centerLat: 21.046,
      centerLon: 105.7875,
      pxPerMeter: 0.65,
      mPerDegLat: 111132.0,
      mPerDegLon: 111320.0 * Math.cos((21.046 * Math.PI) / 180),
    },
    layers: {
      buildings: true,
      oneway: true,
      labels: true,
      nodes: false,
    },
    pickTarget: "start", // "start" | "goal"
    startSpec: null, // { nodeId, clickLat, clickLon, snapped, distanceM, label }
    goalSpec: null,
    algo: "compare", // "compare" | "astar" | "dijkstra" | "bfs"
    visitedInspect: "astar", // "astar" | "dijkstra" | "bfs" | "none"
    routeResponse: null,
    hoverNode: null,
    drag: {
      active: false,
      moved: false,
      startX: 0,
      startY: 0,
      startCenterLat: 0,
      startCenterLon: 0,
    },
  };

  const canvas = document.getElementById("mapCanvas");
  const ctx = canvas.getContext("2d");

  const el = {
    statsBar: document.getElementById("networkStatsBar"),
    pickModeHint: document.getElementById("pickModeHint"),
    boxStart: document.getElementById("boxStart"),
    boxGoal: document.getElementById("boxGoal"),
    snapTagStart: document.getElementById("snapTagStart"),
    snapTagGoal: document.getElementById("snapTagGoal"),
    metaStart: document.getElementById("metaStart"),
    metaGoal: document.getElementById("metaGoal"),
    selectStartLandmark: document.getElementById("selectStartLandmark"),
    selectGoalLandmark: document.getElementById("selectGoalLandmark"),
    selectScenario: document.getElementById("selectScenario"),
    scenarioNote: document.getElementById("scenarioNote"),
    algoTabs: document.getElementById("algoTabs"),
    statusBanner: document.getElementById("statusBanner"),
    straightDistBadge: document.getElementById("straightDistBadge"),
    resultsTableWrap: document.getElementById("resultsTableWrap"),
    insightWrap: document.getElementById("insightWrap"),
    visitedInspectorRow: document.getElementById("visitedInspectorRow"),
    visitedAlgoBtns: document.getElementById("visitedAlgoBtns"),
    stepsList: document.getElementById("stepsList"),
    mapCoords: document.getElementById("mapCoords"),
    chkBuildings: document.getElementById("chkBuildings"),
    chkOneway: document.getElementById("chkOneway"),
    chkLabels: document.getElementById("chkLabels"),
    chkNodes: document.getElementById("chkNodes"),
  };

  function updateMetersPerDeg(lat) {
    state.view.mPerDegLat = 111132.0;
    state.view.mPerDegLon = 111320.0 * Math.cos((lat * Math.PI) / 180.0);
  }

  function latLonToScreen(lat, lon) {
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    const dxMeters = (lon - state.view.centerLon) * state.view.mPerDegLon;
    const dyMeters = (lat - state.view.centerLat) * state.view.mPerDegLat;
    return [
      w * 0.5 + dxMeters * state.view.pxPerMeter,
      h * 0.5 - dyMeters * state.view.pxPerMeter,
    ];
  }

  function screenToLatLon(x, y) {
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    const dxMeters = (x - w * 0.5) / state.view.pxPerMeter;
    const dyMeters = (h * 0.5 - y) / state.view.pxPerMeter;
    return [
      state.view.centerLat + dyMeters / state.view.mPerDegLat,
      state.view.centerLon + dxMeters / state.view.mPerDegLon,
    ];
  }

  function fitToBounds(bounds, padRatio = 0.08) {
    const w = Math.max(canvas.clientWidth, 320);
    const h = Math.max(canvas.clientHeight, 320);
    const centerLat = 0.5 * (bounds.minlat + bounds.maxlat);
    const centerLon = 0.5 * (bounds.minlon + bounds.maxlon);
    updateMetersPerDeg(centerLat);
    const spanLonM = (bounds.maxlon - bounds.minlon) * state.view.mPerDegLon;
    const spanLatM = (bounds.maxlat - bounds.minlat) * state.view.mPerDegLat;
    const usableW = w * (1.0 - 2 * padRatio);
    const usableH = h * (1.0 - 2 * padRatio);
    state.view.centerLat = centerLat;
    state.view.centerLon = centerLon;
    state.view.pxPerMeter = Math.min(usableW / spanLonM, usableH / spanLatM);
    draw();
  }

  function focusEPU() {
    fitToBounds(
      {
        minlat: 21.0442,
        maxlat: 21.0485,
        minlon: 105.7812,
        maxlon: 105.7892,
      },
      0.08
    );
  }

  function resizeCanvas() {
    const rect = canvas.parentElement.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.max(1, Math.floor(rect.width * dpr));
    canvas.height = Math.max(1, Math.floor(rect.height * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    draw();
  }

  function setPickTarget(target) {
    state.pickTarget = target;
    el.boxStart.classList.toggle("active-pick", target === "start");
    el.boxGoal.classList.toggle("active-pick", target === "goal");
    el.pickModeHint.textContent = target === "start" ? "Đang chọn A" : "Đang chọn B";
  }

  function updateEndpointUI() {
    if (state.startSpec) {
      const n = state.nodeMap.get(state.startSpec.nodeId);
      el.snapTagStart.textContent = state.startSpec.snapped
        ? `Snap ${state.startSpec.distanceM.toFixed(1)} m`
        : `Nút #${state.startSpec.nodeId}`;
      el.snapTagStart.classList.toggle("snapped", !!state.startSpec.snapped);
      const labelPart = state.startSpec.label ? `${state.startSpec.label} · ` : "";
      el.metaStart.textContent = `${labelPart}Node ${state.startSpec.nodeId} (${n.lat.toFixed(5)}, ${n.lon.toFixed(5)})`;
    } else {
      el.snapTagStart.textContent = "Chưa chọn";
      el.snapTagStart.classList.remove("snapped");
      el.metaStart.textContent = "Bấm bản đồ hoặc chọn địa điểm để gắn nút gần nhất.";
    }

    if (state.goalSpec) {
      const n = state.nodeMap.get(state.goalSpec.nodeId);
      el.snapTagGoal.textContent = state.goalSpec.snapped
        ? `Snap ${state.goalSpec.distanceM.toFixed(1)} m`
        : `Nút #${state.goalSpec.nodeId}`;
      el.snapTagGoal.classList.toggle("snapped", !!state.goalSpec.snapped);
      const labelPart = state.goalSpec.label ? `${state.goalSpec.label} · ` : "";
      el.metaGoal.textContent = `${labelPart}Node ${state.goalSpec.nodeId} (${n.lat.toFixed(5)}, ${n.lon.toFixed(5)})`;
    } else {
      el.snapTagGoal.textContent = "Chưa chọn";
      el.snapTagGoal.classList.remove("snapped");
      el.metaGoal.textContent = "Bấm bản đồ hoặc chọn địa điểm để gắn nút gần nhất.";
    }
  }

  async function runRouting() {
    if (!state.startSpec || !state.goalSpec) {
      state.routeResponse = null;
      renderResults();
      draw();
      return;
    }

    const params = new URLSearchParams();
    if (state.startSpec.snapped) {
      params.set("start_lat", String(state.startSpec.clickLat));
      params.set("start_lon", String(state.startSpec.clickLon));
    } else {
      params.set("start_node", String(state.startSpec.nodeId));
    }
    if (state.goalSpec.snapped) {
      params.set("end_lat", String(state.goalSpec.clickLat));
      params.set("end_lon", String(state.goalSpec.clickLon));
    } else {
      params.set("end_node", String(state.goalSpec.nodeId));
    }
    params.set("algo", state.algo);

    const resp = await fetch(`/api/route?${params.toString()}`);
    if (!resp.ok) {
      const err = await resp.json();
      el.statusBanner.className = "status-banner fail";
      el.statusBanner.textContent = `Lỗi truy vấn: ${err.error || resp.statusText}`;
      return;
    }
    const payload = await resp.json();
    state.routeResponse = payload;

    // Sync snapped details from server response
    if (payload.snap_start) {
      state.startSpec.nodeId = payload.snap_start.node_id;
      state.startSpec.distanceM = payload.snap_start.distance_m;
    }
    if (payload.snap_end) {
      state.goalSpec.nodeId = payload.snap_end.node_id;
      state.goalSpec.distanceM = payload.snap_end.distance_m;
    }
    updateEndpointUI();

    // Ensure visitedInspect points to an available algorithm result
    const keys = Object.keys(payload.results || {});
    if (state.visitedInspect !== "none" && !keys.includes(state.visitedInspect)) {
      state.visitedInspect = keys.includes("astar") ? "astar" : keys[0];
    }

    renderResults();
    draw();
  }

  function formatMeters(m) {
    if (m === null || m === undefined) return "—";
    return `${m.toLocaleString("vi-VN", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} m`;
  }

  function renderResults() {
    const resp = state.routeResponse;
    if (!resp) {
      el.straightDistBadge.style.display = "none";
      el.statusBanner.className = "status-banner idle";
      el.statusBanner.textContent = "Chưa thực hiện truy vấn tuyến đường.";
      el.resultsTableWrap.innerHTML = "";
      el.insightWrap.innerHTML = "";
      el.visitedInspectorRow.style.display = "none";
      el.stepsList.innerHTML = '<li class="step-sub">Lộ trình từng chặng phố sẽ hiển thị tại đây.</li>';
      return;
    }

    el.straightDistBadge.style.display = "inline-block";
    el.straightDistBadge.textContent = `Chim bay: ${formatMeters(resp.straight_line_m)}`;

    const results = resp.results || {};
    const order = ["astar", "dijkstra", "bfs"].filter((k) => results[k]);
    const anyFound = order.some((k) => results[k].found);

    if (anyFound) {
      const opt = results.astar || results.dijkstra || results[order[0]];
      el.statusBanner.className = "status-banner ok";
      el.statusBanner.textContent = `Tìm thấy tuyến đường: ${formatMeters(opt.total_length_m)} (${opt.segment_count} đoạn cung)`;
    } else {
      el.statusBanner.className = "status-banner fail";
      el.statusBanner.textContent =
        "Không tồn tại đường đi có hướng từ A tới B (bị chặn bởi chiều một chiều / khác thành phần liên thông mạnh SCC).";
    }

    // Build comparison table
    const labels = { astar: "A* (Haversine)", dijkstra: "Dijkstra", bfs: "BFS (Ít đoạn)" };
    let html = `
      <table class="cmp-table">
        <thead>
          <tr>
            <th>Thuật toán</th>
            <th>Độ dài</th>
            <th>Số đoạn</th>
            <th>Đã xét</th>
            <th>Mở rộng</th>
            <th>TG (ms)</th>
          </tr>
        </thead>
        <tbody>
    `;
    for (const k of order) {
      const r = results[k];
      html += `
        <tr>
          <td><span class="algo-pill ${k}">${labels[k]}</span></td>
          <td>${r.found ? formatMeters(r.total_length_m) : "Không thấy"}</td>
          <td>${r.found ? r.segment_count : "—"}</td>
          <td>${r.visited_count}</td>
          <td>${r.generated_count}</td>
          <td>${r.elapsed_ms.toFixed(3)}</td>
        </tr>
      `;
    }
    html += "</tbody></table>";
    el.resultsTableWrap.innerHTML = html;

    // Insight message
    let insightHtml = "";
    if (anyFound && results.astar && results.dijkstra) {
      const red = resp.comparison?.astar_visited_reduction_vs_dijkstra_pct ?? 0;
      insightHtml += `<div class="highlight-insight">
        <strong>A* và Dijkstra</strong> cùng tìm ra đường tối ưu <strong>${formatMeters(results.astar.total_length_m)}</strong>;
        A* xét <strong>${results.astar.visited_count}</strong> nút so với <strong>${results.dijkstra.visited_count}</strong> nút của Dijkstra
        (giảm <strong>${red}%</strong>).
      </div>`;
    }
    if (anyFound && results.bfs && (results.astar || results.dijkstra)) {
      const opt = results.astar || results.dijkstra;
      const diff = results.bfs.total_length_m - opt.total_length_m;
      if (diff > 0.5) {
        insightHtml += `<div class="highlight-insight warn">
          <strong>Lưu ý BFS:</strong> Tuyến BFS có ít đoạn hơn (${results.bfs.segment_count} vs ${opt.segment_count} đoạn)
          nhưng tổng quãng đường dài hơn tối ưu <strong>+${formatMeters(diff)}</strong>!
        </div>`;
      }
    }
    el.insightWrap.innerHTML = insightHtml;

    // Visited node inspector buttons
    el.visitedInspectorRow.style.display = "flex";
    const buttons = el.visitedAlgoBtns.querySelectorAll("button");
    buttons.forEach((btn) => {
      const v = btn.dataset.v;
      const available = v === "none" || Boolean(results[v]);
      btn.style.display = available ? "inline-block" : "none";
      btn.classList.toggle("is-active", state.visitedInspect === v);
    });

    // Street-by-street instructions (prefer A* -> Dijkstra -> BFS)
    const primaryRes = results.astar || results.dijkstra || results.bfs;
    if (!primaryRes || !primaryRes.found || !primaryRes.instructions.length) {
      el.stepsList.innerHTML =
        '<li class="step-sub">Không có lộ trình hợp lệ theo chiều đường quy định.</li>';
    } else {
      el.stepsList.innerHTML = primaryRes.instructions
        .map(
          (st, idx) => `
          <li class="step-item">
            <div>
              <div class="step-street">${idx + 1}. ${escapeHtml(st.street)}</div>
              <div class="step-sub">${st.segment_count} đoạn · ${st.is_oneway ? "Một chiều →" : "Hai chiều ↔"}</div>
            </div>
            <div class="step-dist">${formatMeters(st.length_m)}</div>
          </li>
        `
        )
        .join("");
    }
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function drawPolygonList(items, fill, stroke, matchHighlightFn = null) {
    for (const item of items) {
      const coords = item.coords;
      if (!coords || coords.length < 3) continue;
      ctx.beginPath();
      const [x0, y0] = latLonToScreen(coords[0][0], coords[0][1]);
      ctx.moveTo(x0, y0);
      for (let i = 1; i < coords.length; i++) {
        const [xi, yi] = latLonToScreen(coords[i][0], coords[i][1]);
        ctx.lineTo(xi, yi);
      }
      ctx.closePath();
      if (matchHighlightFn && matchHighlightFn(item)) {
        ctx.fillStyle = "rgba(14, 165, 233, 0.22)";
        ctx.strokeStyle = "#0284c7";
        ctx.lineWidth = 1.4;
      } else {
        ctx.fillStyle = fill;
        ctx.strokeStyle = stroke;
        ctx.lineWidth = 0.7;
      }
      ctx.fill();
      ctx.stroke();
    }
  }

  function drawArrowHead(x1, y1, x2, y2, size, color) {
    const angle = Math.atan2(y2 - y1, x2 - x1);
    const mx = 0.5 * (x1 + x2);
    const my = 0.5 * (y1 + y2);
    ctx.save();
    ctx.translate(mx, my);
    ctx.rotate(angle);
    ctx.beginPath();
    ctx.moveTo(size, 0);
    ctx.lineTo(-size * 0.75, size * 0.58);
    ctx.lineTo(-size * 0.45, 0);
    ctx.lineTo(-size * 0.75, -size * 0.58);
    ctx.closePath();
    ctx.fillStyle = color;
    ctx.fill();
    ctx.restore();
  }

  function drawRoutePolyline(edges, color, width, dashed = false, drawArrows = false) {
    if (!edges || !edges.length) return;
    ctx.save();
    ctx.lineCap = "round";
    ctx.lineJoin = "round";

    // White halo under solid routes
    if (!dashed) {
      ctx.beginPath();
      for (const e of edges) {
        const g = e.geometry;
        const [sx, sy] = latLonToScreen(g[0][0], g[0][1]);
        ctx.moveTo(sx, sy);
        for (let i = 1; i < g.length; i++) {
          const [px, py] = latLonToScreen(g[i][0], g[i][1]);
          ctx.lineTo(px, py);
        }
      }
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = width + 4;
      ctx.stroke();
    }

    ctx.beginPath();
    if (dashed) {
      ctx.setLineDash([8, 6]);
    }
    for (const e of edges) {
      const g = e.geometry;
      const [sx, sy] = latLonToScreen(g[0][0], g[0][1]);
      ctx.moveTo(sx, sy);
      for (let i = 1; i < g.length; i++) {
        const [px, py] = latLonToScreen(g[i][0], g[i][1]);
        ctx.lineTo(px, py);
      }
    }
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.stroke();
    ctx.setLineDash([]);

    if (drawArrows) {
      for (const e of edges) {
        const g = e.geometry;
        const midIdx = Math.floor((g.length - 1) / 2);
        const [x1, y1] = latLonToScreen(g[midIdx][0], g[midIdx][1]);
        const [x2, y2] = latLonToScreen(g[midIdx + 1][0], g[midIdx + 1][1]);
        if (Math.hypot(x2 - x1, y2 - y1) >= 14) {
          drawArrowHead(x1, y1, x2, y2, 4.5, "#064e3b");
        }
      }
    }
    ctx.restore();
  }

  function drawPin(lat, lon, letter, fill, halo) {
    const [x, y] = latLonToScreen(lat, lon);
    ctx.save();
    ctx.beginPath();
    ctx.arc(x, y, 13, 0, Math.PI * 2);
    ctx.fillStyle = halo;
    ctx.fill();

    ctx.beginPath();
    ctx.arc(x, y, 9, 0, Math.PI * 2);
    ctx.fillStyle = fill;
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = "#ffffff";
    ctx.stroke();

    ctx.fillStyle = "#ffffff";
    ctx.font = "700 10.5px Inter, Segoe UI, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(letter, x, y + 0.5);
    ctx.restore();
  }

  function drawSnapLink(spec, color, labelPrefix) {
    if (!spec || !spec.snapped || spec.distanceM <= 0.2) return;
    const node = state.nodeMap.get(spec.nodeId);
    if (!node) return;
    const [cx, cy] = latLonToScreen(spec.clickLat, spec.clickLon);
    const [nx, ny] = latLonToScreen(node.lat, node.lon);

    ctx.save();
    ctx.setLineDash([4, 4]);
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(nx, ny);
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.stroke();
    ctx.setLineDash([]);

    // Clicked raw location crosshair circle
    ctx.beginPath();
    ctx.arc(cx, cy, 5, 0, Math.PI * 2);
    ctx.fillStyle = "#ffffff";
    ctx.fill();
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.stroke();

    // Label pill placed away from endpoint pin
    const dx = cx - nx;
    const dy = cy - ny;
    const distPx = Math.hypot(dx, dy) || 1;
    const lx = cx + (dx / distPx) * 18;
    const ly = cy + (dy / distPx) * 18 + (dy >= 0 ? 10 : -10);
    const text = `${labelPrefix}: ${spec.distanceM.toFixed(1)} m`;
    ctx.font = "700 10.5px Inter, Segoe UI, sans-serif";
    const tw = ctx.measureText(text).width + 10;
    ctx.fillStyle = "rgba(255,255,255,0.95)";
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.roundRect(lx - tw / 2, ly - 9, tw, 18, 4);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = color;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(text, lx, ly);
    ctx.restore();
  }

  function draw() {
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = "#eff3f8";
    ctx.fillRect(0, 0, w, h);

    if (!state.data) return;

    const { bounds, greens, buildings, edges, nodes, landmarks, street_labels } = state.data;

    // 1. Background parks/greens and buildings
    if (state.layers.buildings) {
      drawPolygonList(greens, "#d8f0df", "#b2dfc0");
      drawPolygonList(
        buildings,
        "#e2e8f0",
        "#cbd5e1",
        (b) => b.name && b.name.toLowerCase().includes("điện lực")
      );
    }

    // 2. Study area OSM bbox boundary
    const [bx1, by1] = latLonToScreen(bounds.maxlat, bounds.minlon);
    const [bx2, by2] = latLonToScreen(bounds.minlat, bounds.maxlon);
    ctx.save();
    ctx.setLineDash([6, 4]);
    ctx.strokeStyle = "rgba(3, 105, 161, 0.42)";
    ctx.lineWidth = 1.3;
    ctx.strokeRect(bx1, by1, bx2 - bx1, by2 - by1);
    ctx.setLineDash([]);
    ctx.restore();

    // 3. Road edges (casing pass + core pass)
    const zoomFactor = Math.min(2.0, Math.max(0.65, state.view.pxPerMeter / 0.7));
    const roadStyle = (hw) => {
      if (hw === "primary" || hw === "primary_link")
        return { w: 5.5 * zoomFactor, casing: "#c26d09", core: "#fbbf24" };
      if (hw === "secondary" || hw === "secondary_link")
        return { w: 4.5 * zoomFactor, casing: "#ca8a04", core: "#fef08a" };
      if (hw === "tertiary" || hw === "tertiary_link")
        return { w: 3.6 * zoomFactor, casing: "#64748b", core: "#ffffff" };
      if (hw === "residential" || hw === "unclassified" || hw === "living_street")
        return { w: 2.8 * zoomFactor, casing: "#94a3b8", core: "#ffffff" };
      return { w: 2.0 * zoomFactor, casing: "#cbd5e1", core: "#f8fafc" };
    };

    // Deduplicate undirected pairs for cleaner casing/core drawing
    const drawnUndirected = new Set();
    const uniqueSegments = [];
    for (const e of edges) {
      const a = Math.min(e.from_node, e.to_node);
      const b = Math.max(e.from_node, e.to_node);
      const key = `${a}-${b}`;
      if (e.is_oneway === 0 && drawnUndirected.has(key)) continue;
      drawnUndirected.add(key);
      uniqueSegments.push(e);
    }

    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    for (const pass of ["casing", "core"]) {
      for (const e of uniqueSegments) {
        const st = roadStyle(e.highway);
        const g = e.geometry;
        ctx.beginPath();
        const [x0, y0] = latLonToScreen(g[0][0], g[0][1]);
        ctx.moveTo(x0, y0);
        for (let i = 1; i < g.length; i++) {
          const [xi, yi] = latLonToScreen(g[i][0], g[i][1]);
          ctx.lineTo(xi, yi);
        }
        ctx.strokeStyle = pass === "casing" ? st.casing : st.core;
        ctx.lineWidth = pass === "casing" ? st.w + 1.6 : st.w;
        ctx.stroke();
      }
    }

    // 4. Oneway arrows
    if (state.layers.oneway) {
      for (const e of edges) {
        if (e.is_oneway !== 1) continue;
        const g = e.geometry;
        const midIdx = Math.floor((g.length - 1) / 2);
        const [x1, y1] = latLonToScreen(g[midIdx][0], g[midIdx][1]);
        const [x2, y2] = latLonToScreen(g[midIdx + 1][0], g[midIdx + 1][1]);
        if (Math.hypot(x2 - x1, y2 - y1) >= 18) {
          drawArrowHead(x1, y1, x2, y2, 3.6, "rgba(180, 83, 9, 0.78)");
        }
      }
    }

    // 5. Optional intersection nodes layer
    if (state.layers.nodes) {
      ctx.fillStyle = "rgba(71, 85, 105, 0.65)";
      for (const n of nodes) {
        const [nx, ny] = latLonToScreen(n.lat, n.lon);
        ctx.beginPath();
        ctx.arc(nx, ny, 2.2, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // 6. Visited / explored nodes visualization
    const resMap = state.routeResponse?.results || {};
    if (state.visitedInspect !== "none" && resMap[state.visitedInspect]) {
      const visitedList = resMap[state.visitedInspect].visited_order || [];
      const colors = {
        astar: ["rgba(5, 150, 105, 0.28)", "#047857"],
        dijkstra: ["rgba(37, 99, 235, 0.24)", "#1d4ed8"],
        bfs: ["rgba(217, 119, 6, 0.26)", "#b45309"],
      };
      const [fillV, strokeV] = colors[state.visitedInspect] || colors.astar;
      for (let i = 0; i < visitedList.length; i++) {
        const node = state.nodeMap.get(visitedList[i]);
        if (!node) continue;
        const [vx, vy] = latLonToScreen(node.lat, node.lon);
        ctx.beginPath();
        ctx.arc(vx, vy, 4.3, 0, Math.PI * 2);
        ctx.fillStyle = fillV;
        ctx.fill();
        ctx.strokeStyle = strokeV;
        ctx.lineWidth = 0.8;
        ctx.stroke();
      }
    }

    // 7. Computed routes
    if (resMap.bfs?.found && (state.algo === "bfs" || state.algo === "compare")) {
      const opt = resMap.astar || resMap.dijkstra;
      const differs =
        !opt ||
        !opt.found ||
        Math.abs(resMap.bfs.total_length_m - opt.total_length_m) > 0.5 ||
        resMap.bfs.path.join(",") !== opt.path.join(",");
      if (state.algo === "bfs") {
        drawRoutePolyline(resMap.bfs.edges, "#ea580c", 5.2, false, true);
      } else if (differs) {
        drawRoutePolyline(resMap.bfs.edges, "#ea580c", 4.2, true, false);
      }
    }
    if (resMap.dijkstra?.found && state.algo === "dijkstra") {
      drawRoutePolyline(resMap.dijkstra.edges, "#2563eb", 5.2, false, true);
    }
    const optimalRes = resMap.astar?.found ? resMap.astar : resMap.dijkstra?.found ? resMap.dijkstra : null;
    if (optimalRes && (state.algo === "astar" || state.algo === "compare")) {
      drawRoutePolyline(optimalRes.edges, "#059669", 5.4, false, true);
    }

    // 8. Labels (major streets + key landmarks)
    if (state.layers.labels) {
      const placedBoxes = [];
      for (const spec of [state.startSpec, state.goalSpec]) {
        if (!spec) continue;
        const n = state.nodeMap.get(spec.nodeId);
        if (!n) continue;
        const [px, py] = latLonToScreen(n.lat, n.lon);
        placedBoxes.push({ x1: px - 18, y1: py - 18, x2: px + 18, y2: py + 18 });
      }
      const tryPlaceLabel = (text, x, y, font, fill, stroke, bg = null) => {
        ctx.font = font;
        const metrics = ctx.measureText(text);
        const tw = metrics.width + 8;
        const th = 14;
        const box = { x1: x - tw / 2, y1: y - th / 2, x2: x + tw / 2, y2: y + th / 2 };
        if (box.x2 < 0 || box.x1 > w || box.y2 < 0 || box.y1 > h) return;
        for (const b of placedBoxes) {
          if (!(box.x2 < b.x1 || box.x1 > b.x2 || box.y2 < b.y1 || box.y1 > b.y2)) return;
        }
        placedBoxes.push(box);
        ctx.save();
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        if (bg) {
          ctx.fillStyle = bg;
          ctx.beginPath();
          ctx.roundRect(box.x1, box.y1, tw, th, 4);
          ctx.fill();
        } else if (stroke) {
          ctx.lineWidth = 3;
          ctx.strokeStyle = stroke;
          ctx.strokeText(text, x, y);
        }
        ctx.fillStyle = fill;
        ctx.fillText(text, x, y);
        ctx.restore();
      };

      // Highlight top landmarks first
      const keyLandmarkFilter = (lm) =>
        lm.category === "university" ||
        lm.category === "college" ||
        lm.category === "hospital" ||
        lm.category === "marketplace" ||
        lm.category === "park" ||
        lm.category === "townhall" ||
        lm.name.includes("Đo đạc");

      for (const lm of landmarks) {
        if (!keyLandmarkFilter(lm)) continue;
        const [lx, ly] = latLonToScreen(lm.lat, lm.lon);
        const isEPU = lm.name.toLowerCase().includes("điện lực");
        ctx.beginPath();
        ctx.arc(lx, ly, isEPU ? 4.5 : 3.2, 0, Math.PI * 2);
        ctx.fillStyle = isEPU ? "#0284c7" : "#475569";
        ctx.fill();
        tryPlaceLabel(
          lm.name,
          lx,
          ly - 11,
          isEPU ? "700 11px Inter, Segoe UI, sans-serif" : "600 10px Inter, Segoe UI, sans-serif",
          isEPU ? "#0c4a6e" : "#334155",
          null,
          isEPU ? "rgba(224, 242, 254, 0.92)" : "rgba(255, 255, 255, 0.85)"
        );
      }

      for (const sl of street_labels) {
        const [sx, sy] = latLonToScreen(sl.lat, sl.lon);
        tryPlaceLabel(
          sl.name,
          sx,
          sy,
          sl.highway === "primary"
            ? "700 10.5px Inter, Segoe UI, sans-serif"
            : "600 9.5px Inter, Segoe UI, sans-serif",
          "#334155",
          "rgba(255, 255, 255, 0.9)"
        );
      }
    }

    // 9. Hover node highlight
    if (state.hoverNode) {
      const [hx, hy] = latLonToScreen(state.hoverNode.lat, state.hoverNode.lon);
      ctx.beginPath();
      ctx.arc(hx, hy, 5.5, 0, Math.PI * 2);
      ctx.strokeStyle = "#0369a1";
      ctx.lineWidth = 2;
      ctx.stroke();
    }

    // 10. Snap links & Endpoint markers A and B
    if (state.startSpec) {
      drawSnapLink(state.startSpec, "#059669", "Snap A");
      const n = state.nodeMap.get(state.startSpec.nodeId);
      drawPin(n.lat, n.lon, "A", "#059669", "rgba(5, 150, 105, 0.25)");
    }
    if (state.goalSpec) {
      drawSnapLink(state.goalSpec, "#dc2626", "Snap B");
      const n = state.nodeMap.get(state.goalSpec.nodeId);
      drawPin(n.lat, n.lon, "B", "#dc2626", "rgba(220, 38, 38, 0.25)");
    }

    // 11. Cartographic North Arrow & Metric Scale Bar (bottom-right above coords)
    drawCartographicOverlay(w, h, bounds);
  }

  function drawCartographicOverlay(w, h, bounds) {
    const pxPerM = state.view.pxPerMeter;
    const targetPx = 110;
    const niceSteps = [50, 100, 200, 250, 500, 1000];
    let scaleM = niceSteps[0];
    for (const s of niceSteps) {
      if (s * pxPerM <= targetPx * 1.35) scaleM = s;
    }
    const barPx = scaleM * pxPerM;

    const cardW = Math.max(barPx + 84, 210);
    const cardH = 44;
    const cx = w - cardW - 12;
    const cy = h - 46 - cardH;

    ctx.save();
    ctx.fillStyle = "rgba(255, 255, 255, 0.92)";
    ctx.strokeStyle = "#cbd5e1";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.roundRect(cx, cy, cardW, cardH, 8);
    ctx.fill();
    ctx.stroke();

    // North arrow on left side of card
    const nx = cx + 22;
    const ny = cy + 23;
    ctx.beginPath();
    ctx.moveTo(nx, ny - 13);
    ctx.lineTo(nx + 5, ny + 4);
    ctx.lineTo(nx, ny);
    ctx.lineTo(nx - 5, ny + 4);
    ctx.closePath();
    ctx.fillStyle = "#0f172a";
    ctx.fill();
    ctx.fillStyle = "#0f172a";
    ctx.font = "800 9.5px Inter, Segoe UI, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("B", nx, ny + 11);

    // Metric scale bar
    const sx = cx + 44;
    const sy = cy + 24;
    ctx.strokeStyle = "#0f172a";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(sx, sy - 4);
    ctx.lineTo(sx, sy);
    ctx.lineTo(sx + barPx, sy);
    ctx.lineTo(sx + barPx, sy - 4);
    ctx.stroke();

    // Halfway alternating tick
    ctx.fillStyle = "#0f172a";
    ctx.fillRect(sx, sy - 2, barPx * 0.5, 2);

    ctx.font = "700 10px Inter, Segoe UI, sans-serif";
    ctx.textAlign = "left";
    ctx.fillText("0", sx - 2, sy - 9);
    ctx.textAlign = "right";
    ctx.fillText(`${scaleM} m`, sx + barPx + 4, sy - 9);

    ctx.fillStyle = "#475569";
    ctx.font = "600 9px ui-monospace, monospace";
    ctx.textAlign = "left";
    ctx.fillText(
      `WGS-84 [${bounds.minlat.toFixed(3)}..${bounds.maxlat.toFixed(3)}]`,
      sx,
      cy + 36
    );
    ctx.restore();
  }

  function findNearestNodeScreen(px, py, maxPx = 14) {
    if (!state.data) return null;
    let best = null;
    let bestD = maxPx;
    for (const n of state.data.nodes) {
      const [nx, ny] = latLonToScreen(n.lat, n.lon);
      const d = Math.hypot(nx - px, ny - py);
      if (d < bestD) {
        bestD = d;
        best = n;
      }
    }
    return best;
  }

  async function handleMapClick(clientX, clientY) {
    const rect = canvas.getBoundingClientRect();
    const x = clientX - rect.left;
    const y = clientY - rect.top;
    const [lat, lon] = screenToLatLon(x, y);

    const resp = await fetch(`/api/snap?lat=${lat}&lon=${lon}`);
    if (!resp.ok) return;
    const snap = await resp.json();

    const spec = {
      nodeId: snap.node_id,
      clickLat: snap.click_lat,
      clickLon: snap.click_lon,
      snapped: true,
      distanceM: snap.distance_m,
      label: "Vị trí bấm bản đồ",
    };

    el.selectScenario.value = "";
    el.scenarioNote.textContent = "Đang dùng tọa độ bấm trực tiếp trên bản đồ (đã gắn vào nút giao lộ gần nhất).";

    if (state.pickTarget === "start") {
      state.startSpec = spec;
      el.selectStartLandmark.value = "";
      setPickTarget("goal");
    } else {
      state.goalSpec = spec;
      el.selectGoalLandmark.value = "";
      setPickTarget("start");
    }
    updateEndpointUI();
    await runRouting();
  }

  function applyScenario(scenarioId) {
    const sc = state.data.scenarios.find((s) => s.id === scenarioId);
    if (!sc) return;
    state.startSpec = {
      nodeId: sc.start_node,
      snapped: false,
      distanceM: 0,
      label: sc.start_label,
    };
    state.goalSpec = {
      nodeId: sc.goal_node,
      snapped: false,
      distanceM: 0,
      label: sc.goal_label,
    };
    el.selectStartLandmark.value = "";
    el.selectGoalLandmark.value = "";
    el.scenarioNote.textContent = sc.note;
    updateEndpointUI();
    runRouting();
  }

  function bindEvents() {
    window.addEventListener("resize", resizeCanvas);

    document.getElementById("btnZoomIn").addEventListener("click", () => {
      state.view.pxPerMeter *= 1.3;
      draw();
    });
    document.getElementById("btnZoomOut").addEventListener("click", () => {
      state.view.pxPerMeter /= 1.3;
      draw();
    });
    document.getElementById("btnFit").addEventListener("click", () => {
      if (state.data) fitToBounds(state.data.bounds);
    });
    document.getElementById("btnFocusEPU").addEventListener("click", focusEPU);

    el.chkBuildings.addEventListener("change", (e) => {
      state.layers.buildings = e.target.checked;
      draw();
    });
    el.chkOneway.addEventListener("change", (e) => {
      state.layers.oneway = e.target.checked;
      draw();
    });
    el.chkLabels.addEventListener("change", (e) => {
      state.layers.labels = e.target.checked;
      draw();
    });
    el.chkNodes.addEventListener("change", (e) => {
      state.layers.nodes = e.target.checked;
      draw();
    });

    document.getElementById("btnPickStart").addEventListener("click", () => setPickTarget("start"));
    document.getElementById("btnPickGoal").addEventListener("click", () => setPickTarget("goal"));

    document.getElementById("btnSwap").addEventListener("click", () => {
      const tmp = state.startSpec;
      state.startSpec = state.goalSpec;
      state.goalSpec = tmp;
      updateEndpointUI();
      runRouting();
    });

    document.getElementById("btnClear").addEventListener("click", () => {
      state.startSpec = null;
      state.goalSpec = null;
      state.routeResponse = null;
      el.selectStartLandmark.value = "";
      el.selectGoalLandmark.value = "";
      el.selectScenario.value = "";
      el.scenarioNote.textContent = "Chọn một kịch bản mẫu hoặc bấm trực tiếp 2 điểm bất kỳ trên bản đồ.";
      setPickTarget("start");
      updateEndpointUI();
      renderResults();
      draw();
    });

    el.selectStartLandmark.addEventListener("change", (e) => {
      const idx = e.target.value;
      if (idx === "") return;
      const lm = state.data.landmarks[Number(idx)];
      state.startSpec = {
        nodeId: lm.nearest_node,
        clickLat: lm.lat,
        clickLon: lm.lon,
        snapped: true,
        distanceM: lm.snap_distance_m,
        label: lm.name,
      };
      setPickTarget("goal");
      updateEndpointUI();
      runRouting();
    });

    el.selectGoalLandmark.addEventListener("change", (e) => {
      const idx = e.target.value;
      if (idx === "") return;
      const lm = state.data.landmarks[Number(idx)];
      state.goalSpec = {
        nodeId: lm.nearest_node,
        clickLat: lm.lat,
        clickLon: lm.lon,
        snapped: true,
        distanceM: lm.snap_distance_m,
        label: lm.name,
      };
      setPickTarget("start");
      updateEndpointUI();
      runRouting();
    });

    el.selectScenario.addEventListener("change", (e) => {
      if (e.target.value) applyScenario(e.target.value);
    });

    el.algoTabs.querySelectorAll(".algo-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        el.algoTabs.querySelectorAll(".algo-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.algo = btn.dataset.algo;
        if (state.algo !== "compare") {
          state.visitedInspect = state.algo;
        }
        runRouting();
      });
    });

    el.visitedAlgoBtns.querySelectorAll("button").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.visitedInspect = btn.dataset.v;
        renderResults();
        draw();
      });
    });

    // Canvas mouse interactions: pan, zoom-to-cursor, hover & click-to-snap
    canvas.addEventListener("mousedown", (e) => {
      if (e.button !== 0) return;
      state.drag.active = true;
      state.drag.moved = false;
      state.drag.startX = e.clientX;
      state.drag.startY = e.clientY;
      state.drag.startCenterLat = state.view.centerLat;
      state.drag.startCenterLon = state.view.centerLon;
      canvas.style.cursor = "grabbing";
    });

    window.addEventListener("mousemove", (e) => {
      const rect = canvas.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;

      if (state.drag.active) {
        const dx = e.clientX - state.drag.startX;
        const dy = e.clientY - state.drag.startY;
        if (Math.hypot(dx, dy) > 4) {
          state.drag.moved = true;
        }
        if (state.drag.moved) {
          const dLon = dx / state.view.pxPerMeter / state.view.mPerDegLon;
          const dLat = dy / state.view.pxPerMeter / state.view.mPerDegLat;
          state.view.centerLon = state.drag.startCenterLon - dLon;
          state.view.centerLat = state.drag.startCenterLat + dLat;
          draw();
        }
        return;
      }

      if (x >= 0 && y >= 0 && x <= rect.width && y <= rect.height && state.data) {
        const [lat, lon] = screenToLatLon(x, y);
        const near = findNearestNodeScreen(x, y, 11);
        if (near !== state.hoverNode) {
          state.hoverNode = near;
          draw();
        }
        const nodeText = near ? ` · Nút gần con trỏ: #${near.node_id}` : "";
        el.mapCoords.textContent = `Lat: ${lat.toFixed(6)} · Lon: ${lon.toFixed(6)}${nodeText}`;
      }
    });

    window.addEventListener("mouseup", (e) => {
      if (!state.drag.active) return;
      const wasMoved = state.drag.moved;
      state.drag.active = false;
      canvas.style.cursor = "crosshair";
      if (!wasMoved) {
        const rect = canvas.getBoundingClientRect();
        if (
          e.clientX >= rect.left &&
          e.clientX <= rect.right &&
          e.clientY >= rect.top &&
          e.clientY <= rect.bottom
        ) {
          handleMapClick(e.clientX, e.clientY);
        }
      }
    });

    canvas.addEventListener(
      "wheel",
      (e) => {
        e.preventDefault();
        const rect = canvas.getBoundingClientRect();
        const mx = e.clientX - rect.left;
        const my = e.clientY - rect.top;
        const [latBefore, lonBefore] = screenToLatLon(mx, my);
        const factor = e.deltaY < 0 ? 1.18 : 1 / 1.18;
        state.view.pxPerMeter = Math.min(8.0, Math.max(0.15, state.view.pxPerMeter * factor));
        const [latAfter, lonAfter] = screenToLatLon(mx, my);
        state.view.centerLat += latBefore - latAfter;
        state.view.centerLon += lonBefore - lonAfter;
        draw();
      },
      { passive: false }
    );
  }

  async function init() {
    bindEvents();
    resizeCanvas();

    const resp = await fetch("/api/bootstrap");
    const data = await resp.json();
    state.data = data;
    for (const n of data.nodes) {
      state.nodeMap.set(n.node_id, n);
    }

    // Populate topbar stats
    const st = data.stats;
    el.statsBar.innerHTML = `
      <span class="stat-pill"><strong>${st.nodes}</strong> nút giao lộ</span>
      <span class="stat-pill"><strong>${st.directed_edges}</strong> cung có hướng</span>
      <span class="stat-pill"><strong>${st.ways}</strong> tuyến đường</span>
      <span class="stat-pill"><strong>${st.oneway_edges}</strong> cung 1 chiều</span>
      <span class="stat-pill"><strong>${st.bbox_area_km2} km²</strong></span>
    `;

    // Populate landmarks
    data.landmarks.forEach((lm, idx) => {
      const opt1 = new Option(`${lm.name}`, String(idx));
      const opt2 = new Option(`${lm.name}`, String(idx));
      el.selectStartLandmark.add(opt1);
      el.selectGoalLandmark.add(opt2);
    });

    // Populate scenarios
    data.scenarios.forEach((sc) => {
      el.selectScenario.add(new Option(`[${sc.category}] ${sc.title}`, sc.id));
    });

    fitToBounds(data.bounds);

    // Load default illustrative scenario
    el.selectScenario.value = "S7_epu_market";
    applyScenario("S7_epu_market");
  }

  init();
})();
