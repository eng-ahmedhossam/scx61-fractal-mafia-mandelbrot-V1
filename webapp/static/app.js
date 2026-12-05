// Tab 1 logic: start a run, poll /status every 2s, render the table and PNGs.
// Never invents a PASS — it only ever shows what /status reports.
// Tab 2 logic: Color Lab (post-computation only, no timing or PASS/FAIL).

const POLL_MS = 2000;
let pollTimer = null;
let lastTable = [];
let selectedVersion = "block";

const runForm = document.getElementById("run-form");
const runBtn = document.getElementById("run-btn");
const cancelBtn = document.getElementById("cancel-btn");
const logCard = document.getElementById("log-card");
const logBox = document.getElementById("log-box");
const tableCard = document.getElementById("table-card");
const tbody = document.getElementById("results-tbody");
const heroBanner = document.getElementById("hero-banner");
const heroTitle = document.getElementById("hero-title");
const heroBadge = document.getElementById("hero-badge");
const serialImgBox = document.getElementById("serial-img-box");
const parallelImgBox = document.getElementById("parallel-img-box");
const presetSelect = document.getElementById("preset-select");
const officialWarning = document.getElementById("official-warning");
const downloadCsvBtn = document.getElementById("download-csv-btn");

// ---- tabs ----
document.querySelectorAll(".tab-chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    document.querySelectorAll(".tab-chip").forEach((c) => c.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    chip.classList.add("active");
    document.getElementById(chip.dataset.tab).classList.add("active");
  });
});

// ---- preset warning ----
presetSelect.addEventListener("change", () => {
  officialWarning.style.display = presetSelect.value === "official" ? "block" : "none";
});

// ---- version picker for the parallel panel ----
document.querySelectorAll("#version-picker .chip-sm").forEach((chip) => {
  chip.addEventListener("click", () => {
    document.querySelectorAll("#version-picker .chip-sm").forEach((c) => c.classList.remove("active"));
    chip.classList.add("active");
    selectedVersion = chip.dataset.version;
    renderParallelImage();
  });
});

function renderParallelImage() {
  const row = lastTable.find((r) => r.version === selectedVersion);
  if (row && row.png_path) {
    parallelImgBox.innerHTML = `<img src="/static/${row.png_path}?t=${Date.now()}" alt="${selectedVersion}">`;
  }
}

// ---- submit ----
runForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const formData = new FormData(runForm);
  const response = await fetch("/run", { method: "POST", body: formData });
  const data = await response.json();

  if (!response.ok) {
    alert("Could not start run: " + (data.error || "unknown error"));
    return;
  }

  runBtn.disabled = true;
  runBtn.textContent = "Running…";
  cancelBtn.style.display = "block";
  logCard.style.display = "block";
  tableCard.style.display = "none";
  logBox.textContent = "";
  startPolling();
});

cancelBtn.addEventListener("click", async () => {
  await fetch("/cancel", { method: "POST" });
});

function startPolling() {
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = setInterval(pollStatus, POLL_MS);
  pollStatus();
}

async function pollStatus() {
  const response = await fetch("/status");
  const data = await response.json();

  logBox.textContent = data.log_lines.join("\n");
  logBox.scrollTop = logBox.scrollHeight;

  if (data.status === "running") return;

  clearInterval(pollTimer);
  pollTimer = null;
  runBtn.disabled = false;
  runBtn.textContent = "Run serial + parallel";
  cancelBtn.style.display = "none";

  if (data.status === "done") {
    lastTable = data.table;
    showResults(data.table, true, null);
  } else if (data.status === "error") {
    lastTable = data.table || [];
    showResults(lastTable, false, data.error);
  }
}

function showResults(table, allPassed, errorMessage) {
  heroBanner.style.display = "flex";
  if (allPassed) {
    heroTitle.textContent = "Serial vs Parallel, same settings";
    heroBadge.className = "badge pass";
    heroBadge.textContent = "✓ PASS — Parallel output matches serial exactly";
  } else {
    heroTitle.textContent = "Run did not complete";
    heroBadge.className = "badge fail";
    heroBadge.textContent = "✗ " + (errorMessage || "FAIL — see table / log below");
  }

  const serialRow = table.find((r) => r.version === "serial");
  if (serialRow && serialRow.png_path) {
    serialImgBox.innerHTML = `<img src="/static/${serialRow.png_path}?t=${Date.now()}" alt="serial">`;
  }
  renderParallelImage();

  if (table.length === 0) {
    tableCard.style.display = "none";
    return;
  }
  tableCard.style.display = "block";
  tbody.innerHTML = "";

  let bestVersion = null;
  let bestTime = Infinity;
  table.forEach((row) => {
    if (row.version !== "serial" && row.passed && row.total_s < bestTime) {
      bestTime = row.total_s;
      bestVersion = row.version;
    }
  });

  table.forEach((row) => {
    const tr = document.createElement("tr");
    if (!row.passed) tr.classList.add("fail");
    else if (row.version === bestVersion) tr.classList.add("best");

    const matchCell = row.version === "serial"
      ? "—"
      : row.passed
        ? '<span class="pass-pill">PASS</span>'
        : '<span class="fail-pill">FAIL</span>';

    tr.innerHTML = `
      <td>${row.version}${row.version === "dynamic" ? ` (k=${row.batch || "?"})` : ""}</td>
      <td class="num">${row.workers}</td>
      <td class="num">${row.total_s.toFixed(3)}</td>
      <td class="num">${row.speedup ? row.speedup.toFixed(2) + "x" : "—"}</td>
      <td class="num">${row.efficiency ? row.efficiency.toFixed(2) : "—"}</td>
      <td class="num">${row.imbalance.toFixed(2)}</td>
      <td>${matchCell}</td>`;
    tbody.appendChild(tr);
  });
}

downloadCsvBtn.addEventListener("click", () => {
  window.location.href = "/download/csv";
});

// ---- cluster status check on load ----
async function checkCluster() {
  const chip = document.getElementById("cluster-chip");
  try {
    const response = await fetch("/status");
    if (response.ok) {
      chip.className = "status-chip ok";
      chip.innerHTML = '<span class="status-dot"></span>app reachable';
    }
  } catch {
    chip.className = "status-chip err";
    chip.innerHTML = '<span class="status-dot"></span>app unreachable';
  }
}
checkCluster();

// ============================================================
// Tab 2: Color Lab
// ============================================================
const clDropzone = document.getElementById("cl-dropzone");
const clFileInput = document.getElementById("cl-file-input");
const clDropzonePrompt = document.getElementById("cl-dropzone-prompt");
const clUploadPreview = document.getElementById("cl-upload-preview");
const clPaletteSlider = document.getElementById("cl-palette-size");
const clPaletteVal = document.getElementById("cl-palette-size-val");
const clSwatches = document.getElementById("cl-swatches");
const clPaletteControls = document.getElementById("cl-palette-controls");
const clTintControls = document.getElementById("cl-tint-controls");
const clApplyPaletteBtn = document.getElementById("cl-apply-palette-btn");
const clTintBtn = document.getElementById("cl-tint-btn");
const clColormapSelect = document.getElementById("cl-colormap-select");
const clError = document.getElementById("cl-error");
const clBeforeBox = document.getElementById("cl-before-box");
const clAfterBox = document.getElementById("cl-after-box");
const clDownloadBtn = document.getElementById("cl-download-btn");

let clHasUpload = false;
let clPalette = [];
let clMode = "palette";

function clShowError(message) {
  if (!message) {
    clError.style.display = "none";
    clError.textContent = "";
    return;
  }
  clError.textContent = message;
  clError.style.display = "block";
}

function clRenderSwatches(palette) {
  clPalette = palette || [];
  clSwatches.innerHTML = "";
  if (clPalette.length === 0) {
    clSwatches.innerHTML = '<p class="caption">Upload an image to extract its color palette.</p>';
    return;
  }
  clPalette.forEach((hex) => {
    const swatch = document.createElement("div");
    swatch.className = "swatch";
    swatch.style.backgroundColor = hex;
    swatch.title = hex;
    clSwatches.appendChild(swatch);
  });
}

function clUpdateBeforeAfter(beforeUrl, afterUrl, downloadFilename) {
  const bust = Date.now();
  clBeforeBox.innerHTML = `<img src="${beforeUrl}?t=${bust}" alt="Before">`;
  clAfterBox.innerHTML = `<img src="${afterUrl}?t=${bust}" alt="After">`;
  clDownloadBtn.href = afterUrl;
  clDownloadBtn.download = downloadFilename;
  clDownloadBtn.style.display = "inline-flex";
}

async function clUploadFile(file) {
  if (!file) return;
  clShowError(null);

  const formData = new FormData();
  formData.append("image", file);
  formData.append("palette_size", clPaletteSlider.value);

  try {
    const response = await fetch("/colorlab/upload", { method: "POST", body: formData });
    const data = await response.json();
    if (!response.ok) {
      clShowError(data.error || "Failed to upload image.");
      return;
    }

    clHasUpload = true;
    clUploadPreview.src = `${data.upload_url}?t=${Date.now()}`;
    clUploadPreview.style.display = "block";
    clDropzonePrompt.style.display = "none";
    clRenderSwatches(data.palette);
  } catch (err) {
    clShowError("Upload error: " + err.message);
  }
}

// Dropzone click & keyboard
clDropzone.addEventListener("click", () => clFileInput.click());
clDropzone.addEventListener("keydown", (event) => {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    clFileInput.click();
  }
});

clFileInput.addEventListener("change", () => {
  if (clFileInput.files && clFileInput.files[0]) {
    clUploadFile(clFileInput.files[0]);
  }
});

// Dropzone drag-and-drop
clDropzone.addEventListener("dragover", (event) => {
  event.preventDefault();
  clDropzone.classList.add("dragover");
});
clDropzone.addEventListener("dragleave", () => {
  clDropzone.classList.remove("dragover");
});
clDropzone.addEventListener("drop", (event) => {
  event.preventDefault();
  clDropzone.classList.remove("dragover");
  const file = event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files[0];
  if (file) clUploadFile(file);
});

// Palette size slider
clPaletteSlider.addEventListener("input", () => {
  clPaletteVal.textContent = clPaletteSlider.value;
});

clPaletteSlider.addEventListener("change", async () => {
  clPaletteVal.textContent = clPaletteSlider.value;
  if (!clHasUpload) return;

  clShowError(null);
  try {
    const response = await fetch("/colorlab/palette", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ palette_size: Number(clPaletteSlider.value) }),
    });
    const data = await response.json();
    if (!response.ok) {
      clShowError(data.error || "Could not extract palette.");
      return;
    }
    clRenderSwatches(data.palette);
  } catch (err) {
    clShowError("Palette extraction error: " + err.message);
  }
});

// Mode toggle (Palette from image vs Tint filter)
document.querySelectorAll("#cl-mode-toggle .toggle").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#cl-mode-toggle .toggle").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    clMode = btn.dataset.mode;
    clShowError(null);

    if (clMode === "palette") {
      clPaletteControls.style.display = "block";
      clTintControls.style.display = "none";
    } else {
      clPaletteControls.style.display = "none";
      clTintControls.style.display = "block";
    }
  });
});

// Apply extracted palette to Mandelbrot
clApplyPaletteBtn.addEventListener("click", async () => {
  if (clPalette.length === 0) {
    clShowError("Please upload an image first to extract a color palette.");
    return;
  }

  clShowError(null);
  clApplyPaletteBtn.disabled = true;
  clApplyPaletteBtn.textContent = "Applying…";

  try {
    const response = await fetch("/colorlab/apply_palette", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ palette: clPalette }),
    });
    const data = await response.json();
    if (!response.ok) {
      clShowError(data.error || "Could not apply palette to Mandelbrot.");
      return;
    }
    clUpdateBeforeAfter(data.before_url, data.after_url, "mandelbrot_recolored.png");
  } catch (err) {
    clShowError("Recolor error: " + err.message);
  } finally {
    clApplyPaletteBtn.disabled = false;
    clApplyPaletteBtn.textContent = "Apply colours to Mandelbrot";
  }
});

// Tint / colorize uploaded image
clTintBtn.addEventListener("click", async () => {
  if (!clHasUpload) {
    clShowError("Please upload an image first.");
    return;
  }

  clShowError(null);
  clTintBtn.disabled = true;
  clTintBtn.textContent = "Colorizing…";

  try {
    const response = await fetch("/colorlab/tint", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ colormap: clColormapSelect.value }),
    });
    const data = await response.json();
    if (!response.ok) {
      clShowError(data.error || "Could not colorize image.");
      return;
    }
    clUpdateBeforeAfter(data.before_url, data.after_url, `tinted_${clColormapSelect.value}.png`);
  } catch (err) {
    clShowError("Tint error: " + err.message);
  } finally {
    clTintBtn.disabled = false;
    clTintBtn.textContent = "Colorize my image";
  }
});
