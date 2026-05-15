/**
 * Wildlife Species Detector — Frontend Logic
 *
 * Handles: tabs, drag-and-drop upload, API calls, result rendering,
 * detection history, species gallery, offline species database search,
 * export (JSON/CSV), batch upload, confidence filtering, lightbox,
 * species comparison, and keyboard accessibility.
 */

(function () {
    "use strict";

    // ── DOM References ──────────────────────────────────────────────────
    const uploadSection = document.getElementById("upload-section");
    const dropZone = document.getElementById("drop-zone");
    const fileInput = document.getElementById("file-input");
    const fileInputBatch = document.getElementById("file-input-batch");
    const browseBtn = document.getElementById("browse-btn");
    const batchBtn = document.getElementById("batch-btn");
    const resetBtn = document.getElementById("reset-btn");
    const previewContainer = document.getElementById("preview-container");
    const previewImage = document.getElementById("preview-image");

    const loadingSection = document.getElementById("loading-section");
    const loadingImagePreview = document.getElementById("loading-image-preview");
    const loadingPreviewImg = document.getElementById("loading-preview-img");
    const errorSection = document.getElementById("error-section");
    const errorMessage = document.getElementById("error-message");
    const retryBtn = document.getElementById("retry-btn");

    const resultsSection = document.getElementById("results-section");
    const resultsImagePreview = document.getElementById("results-image-preview");
    const resultsPreviewImg = document.getElementById("results-preview-img");
    const resultsSummary = document.getElementById("results-summary");
    const resultsCount = document.getElementById("results-count");
    const resultsTime = document.getElementById("results-time");
    const detectionsGrid = document.getElementById("detections-grid");
    const newAnalysisBtn = document.getElementById("new-analysis-btn");

    // Export buttons (#5)
    const exportJsonBtn = document.getElementById("export-json-btn");
    const exportCsvBtn = document.getElementById("export-csv-btn");

    // Confidence filter (#13)
    const confidenceSlider = document.getElementById("confidence-slider");
    const confidenceValue = document.getElementById("confidence-value");

    // Lightbox (#12)
    const lightbox = document.getElementById("lightbox");
    const lightboxImg = document.getElementById("lightbox-img");
    const lightboxClose = document.getElementById("lightbox-close");

    // Comparison (#17)
    const compareModal = document.getElementById("compare-modal");
    const compareGrid = document.getElementById("compare-grid");
    const compareClose = document.getElementById("compare-close");

    // Loading steps
    const stepUpload = document.getElementById("step-upload");
    const stepAnalyze = document.getElementById("step-analyze");
    const stepClassify = document.getElementById("step-classify");

    // Tabs
    const tabsNav = document.getElementById("tabs-nav");
    const tabBtns = tabsNav.querySelectorAll(".tab-btn");

    // History
    const historyList = document.getElementById("history-list");
    const clearHistoryBtn = document.getElementById("clear-history-btn");

    // Gallery
    const galleryGrid = document.getElementById("gallery-grid");
    const clearGalleryBtn = document.getElementById("clear-gallery-btn");

    // Species DB
    const speciesSearch = document.getElementById("species-search");
    const speciesGroupChips = document.getElementById("species-group-chips");
    const speciesDbGrid = document.getElementById("species-db-grid");

    // Templates (#7)
    const detectionCardTemplate = document.getElementById("detection-card-template");
    const skeletonTemplate = document.getElementById("skeleton-template");

    // ── State ───────────────────────────────────────────────────────────
    let currentFile = null;
    let previewUrl = null;
    let activeDbGroup = null;
    let lastDetections = [];       // Store for confidence filtering
    let compareList = [];          // Store for comparison (#17)

    // ── Taxonomic Colors ────────────────────────────────────────────────
    const TAXONOMIC_BADGE_CLASS = {
        Mammal: "badge-mammal",
        Reptile: "badge-reptile",
        Insect: "badge-insect",
        Bird: "badge-bird",
        Amphibian: "badge-amphibian",
        Arachnid: "badge-arachnid",
        Human: "badge-human",
        Unknown: "badge-unknown",
    };

    // ══════════════════════════════════════════════════════════════════════
    // TABS (#10 — keyboard accessible)
    // ══════════════════════════════════════════════════════════════════════
    tabBtns.forEach(function (btn) {
        btn.addEventListener("click", function () {
            switchTab(btn.dataset.tab);
        });
        // Keyboard navigation: arrow keys to switch tabs (#10)
        btn.addEventListener("keydown", function (e) {
            const tabs = Array.from(tabBtns);
            const idx = tabs.indexOf(btn);
            let target = null;
            if (e.key === "ArrowRight" || e.key === "ArrowDown") {
                target = tabs[(idx + 1) % tabs.length];
            } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
                target = tabs[(idx - 1 + tabs.length) % tabs.length];
            }
            if (target) {
                e.preventDefault();
                target.focus();
                switchTab(target.dataset.tab);
            }
        });
    });

    function switchTab(tab) {
        tabBtns.forEach(function (b) {
            b.classList.remove("active");
            b.setAttribute("aria-selected", "false");
            b.setAttribute("tabindex", "-1");
        });
        const activeBtn = document.querySelector('[data-tab="' + tab + '"]');
        activeBtn.classList.add("active");
        activeBtn.setAttribute("aria-selected", "true");
        activeBtn.setAttribute("tabindex", "0");
        document.querySelectorAll(".tab-panel").forEach(function (p) { p.classList.remove("active"); });
        document.getElementById("tab-" + tab).classList.add("active");
        if (tab === "history") loadHistory();
        if (tab === "gallery") loadGallery();
        if (tab === "database") loadSpeciesDb();
    }

    // ══════════════════════════════════════════════════════════════════════
    // DETECT TAB
    // ══════════════════════════════════════════════════════════════════════

    function showSection(section) { section.style.display = ""; }
    function hideSection(section) { section.style.display = "none"; }

    function showUpload() {
        showSection(uploadSection);
        hideSection(loadingSection);
        hideSection(errorSection);
        hideSection(resultsSection);
    }

    function showLoading() {
        hideSection(uploadSection);
        showSection(loadingSection);
        hideSection(errorSection);
        hideSection(resultsSection);
        resetLoadingSteps();
        // Show uploaded image during loading
        if (previewUrl) {
            loadingPreviewImg.src = previewUrl;
            showSection(loadingImagePreview);
        } else {
            hideSection(loadingImagePreview);
        }
    }

    function showError(message) {
        hideSection(uploadSection);
        hideSection(loadingSection);
        showSection(errorSection);
        hideSection(resultsSection);
        errorMessage.textContent = message || "We couldn't process this image. Please try another one.";
    }

    function showResults(data) {
        hideSection(uploadSection);
        hideSection(loadingSection);
        hideSection(errorSection);
        showSection(resultsSection);
        lastDetections = data.detections || [];
        // Show uploaded image in results
        if (previewUrl) {
            resultsPreviewImg.src = previewUrl;
            showSection(resultsImagePreview);
        } else {
            hideSection(resultsImagePreview);
        }
        renderResults(data);
    }

    function resetLoadingSteps() {
        [stepUpload, stepAnalyze, stepClassify].forEach(function (s) { s.classList.remove("active", "done"); });
        stepUpload.classList.add("active");
    }

    function advanceLoadingStep(idx) {
        const steps = [stepUpload, stepAnalyze, stepClassify];
        steps.forEach(function (s, i) {
            s.classList.remove("active", "done");
            if (i < idx) s.classList.add("done");
            else if (i === idx) s.classList.add("active");
        });
    }

    function handleFileChange(file) {
        if (!file) return;
        if (file.size > 20 * 1024 * 1024) { alert("File too large. Maximum size is 20MB."); return; }
        currentFile = file;
        if (previewUrl) URL.revokeObjectURL(previewUrl);
        previewUrl = URL.createObjectURL(file);
        previewImage.src = previewUrl;
        hideSection(dropZone);
        showSection(previewContainer);
        resetBtn.style.display = "";
        submitImage(file);
    }

    async function submitImage(file) {
        showLoading();
        const formData = new FormData();
        formData.append("image", file);
        advanceLoadingStep(0);
        try {
            setTimeout(function () { advanceLoadingStep(1); }, 800);
            const response = await fetch("/api/species/detect", { method: "POST", body: formData });
            advanceLoadingStep(2);
            if (!response.ok) {
                let errorMsg = "Failed to analyze image";
                try { 
                    const errData = await response.json(); 
                    // Handle different error response formats
                    if (typeof errData === 'string') {
                        errorMsg = errData;
                    } else if (errData.detail) {
                        errorMsg = typeof errData.detail === 'string' ? errData.detail : errData.detail.message || JSON.stringify(errData.detail);
                    } else if (errData.error) {
                        errorMsg = typeof errData.error === 'string' ? errData.error : errData.error.message || JSON.stringify(errData.error);
                    } else if (errData.message) {
                        errorMsg = errData.message;
                    }
                } catch (_) {
                    // If JSON parsing fails, use status text
                    errorMsg = response.statusText || errorMsg;
                }
                showError(errorMsg);
                return;
            }
            const data = await response.json();
            await new Promise(function (r) { setTimeout(r, 400); });
            showResults(data);
        } catch (err) {
            console.error("Species detection failed:", err);
            showError(err.message || "Network error. Please check your connection and try again.");
        }
    }

    // ── Batch Upload — Parallel (#3) ─────────────────────────────────────
    async function handleBatchUpload(files) {
        if (!files || files.length === 0) return;
        showLoading();
        const allDetections = [];
        let totalTime = 0;

        // Filter valid files first
        const validFiles = Array.from(files).filter(function (f) {
            return f.size <= 20 * 1024 * 1024;
        });

        advanceLoadingStep(1);

        // Process in parallel batches of 3 for speed
        const BATCH_SIZE = 3;
        for (let i = 0; i < validFiles.length; i += BATCH_SIZE) {
            const batch = validFiles.slice(i, i + BATCH_SIZE);
            const promises = batch.map(function (file) {
                const formData = new FormData();
                formData.append("image", file);
                return fetch("/api/species/detect", { method: "POST", body: formData })
                    .then(function (r) { return r.ok ? r.json() : null; })
                    .catch(function () { return null; });
            });

            const results = await Promise.all(promises);
            results.forEach(function (data) {
                if (data) {
                    allDetections.push.apply(allDetections, data.detections || []);
                    totalTime += data.processingTime || 0;
                }
            });
        }

        advanceLoadingStep(2);
        await new Promise(function (r) { setTimeout(r, 300); });

        if (allDetections.length === 0) {
            showError("No species could be detected in the uploaded images.");
            return;
        }

        showResults({
            detections: allDetections,
            totalDetected: allDetections.length,
            imageAnalysisSummary: "Batch analysis of " + validFiles.length + " image(s) — " + allDetections.length + " species detected",
            processingTime: totalTime,
        });
    }

    function renderResults(data) {
        resultsSummary.textContent = data.imageAnalysisSummary || "";
        resultsCount.textContent = data.totalDetected || 0;
        resultsTime.textContent = (data.processingTime / 1000).toFixed(2) + "s";
        confidenceSlider.value = 0;
        confidenceValue.textContent = "0%";
        compareList = [];
        renderFilteredDetections(data.detections || [], 0);
    }

    // ── Confidence Filter (#13) ─────────────────────────────────────────
    function renderFilteredDetections(detections, minConfidence) {
        detectionsGrid.innerHTML = "";
        const threshold = minConfidence / 100;
        const filtered = detections.filter(function (d) { return (d.confidence || 0) >= threshold; });

        if (filtered.length === 0) {
            detectionsGrid.innerHTML = '<div class="empty-state"><p>No detections match the current confidence threshold.</p></div>';
            return;
        }

        filtered.forEach(function (det, i) {
            detectionsGrid.appendChild(createDetectionCard(det, i));
        });
    }

    confidenceSlider.addEventListener("input", function () {
        const val = parseInt(confidenceSlider.value, 10);
        confidenceValue.textContent = val + "%";
        renderFilteredDetections(lastDetections, val);
    });

    // ── Detection Card (using <template> #7) ────────────────────────────
    function createDetectionCard(det, index) {
        const badgeClass = TAXONOMIC_BADGE_CLASS[det.taxonomicGroup] || TAXONOMIC_BADGE_CLASS.Unknown;

        // Use template if available, fall back to manual creation
        let card;
        if (detectionCardTemplate) {
            const clone = detectionCardTemplate.content.cloneNode(true);
            card = clone.querySelector(".detection-card");

            card.style.animationDelay = (index * 120) + "ms";
            card.querySelector(".detection-common-name").textContent = det.commonName || "Unknown";

            const badge = card.querySelector(".badge");
            badge.textContent = det.taxonomicGroup || "Unknown";
            badge.classList.add(badgeClass);

            card.querySelector(".detection-scientific-name").textContent = det.scientificName || "";

            // Confidence
            const confEl = card.querySelector(".confidence-value");
            if (confEl) confEl.textContent = Math.round((det.confidence || 0) * 100) + "%";

            const progressFill = card.querySelector(".progress-fill");
            if (progressFill) {
                progressFill.style.width = Math.round((det.confidence || 0) * 100) + "%";
                if (det.taxonomicGroup === "Human") progressFill.classList.add("human");
            }

            // Description
            const descEl = card.querySelector(".detection-description");
            if (det.description) {
                descEl.textContent = det.description;
            } else {
                descEl.style.display = "none";
            }

            // Details (habitat, conservation, native region)
            const detailsEl = card.querySelector(".detection-details");
            let detailsHTML = "";
            if (det.nativeRegion) detailsHTML += '<div><span class="detail-label">Native Region</span><span class="detail-value">' + escapeHtml(det.nativeRegion) + '</span></div>';
            if (det.habitat) detailsHTML += '<div><span class="detail-label">Habitat</span><span class="detail-value">' + escapeHtml(det.habitat) + '</span></div>';
            if (det.conservationStatus) detailsHTML += '<div><span class="detail-label">Conservation Status</span><span class="detail-value">' + escapeHtml(det.conservationStatus) + '</span></div>';
            if (detailsHTML) {
                detailsEl.innerHTML = detailsHTML;
            } else {
                detailsEl.style.display = "none";
            }

            // Compare button (#17)
            const compareBtn = card.querySelector(".compare-add-btn");
            compareBtn.addEventListener("click", function () {
                addToCompare(det);
                compareBtn.textContent = "✓ Added";
                compareBtn.disabled = true;
            });
        } else {
            // Fallback if template not found
            card = document.createElement("div");
            card.className = "detection-card";
            card.style.animationDelay = (index * 120) + "ms";
            card.innerHTML = '<div class="detection-layout"><div class="detection-info"><h3>' + escapeHtml(det.commonName) + '</h3></div></div>';
        }

        return card;
    }

    function handleReset() {
        currentFile = null;
        if (previewUrl) { URL.revokeObjectURL(previewUrl); previewUrl = null; }
        previewImage.src = "";
        resultsPreviewImg.src = "";
        loadingPreviewImg.src = "";
        fileInput.value = "";
        hideSection(previewContainer);
        hideSection(resultsImagePreview);
        hideSection(loadingImagePreview);
        showSection(dropZone);
        resetBtn.style.display = "none";
        detectionsGrid.innerHTML = "";
        lastDetections = [];
        compareList = [];
        showUpload();
    }

    // ── Drag & Drop ─────────────────────────────────────────────────────
    dropZone.addEventListener("dragover", function (e) { e.preventDefault(); dropZone.classList.add("dragging"); });
    dropZone.addEventListener("dragleave", function (e) { e.preventDefault(); dropZone.classList.remove("dragging"); });
    dropZone.addEventListener("drop", function (e) {
        e.preventDefault(); dropZone.classList.remove("dragging");
        if (e.dataTransfer.files && e.dataTransfer.files.length > 0) handleFileChange(e.dataTransfer.files[0]);
    });
    dropZone.addEventListener("click", function () { fileInput.click(); });
    // Keyboard support for drop zone (#10)
    dropZone.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); }
    });
    fileInput.addEventListener("change", function () { if (fileInput.files && fileInput.files.length > 0) handleFileChange(fileInput.files[0]); });
    fileInputBatch.addEventListener("change", function () { if (fileInputBatch.files && fileInputBatch.files.length > 0) handleBatchUpload(fileInputBatch.files); });
    previewContainer.addEventListener("click", function () { fileInput.click(); });
    browseBtn.addEventListener("click", function () { fileInput.click(); });
    batchBtn.addEventListener("click", function () { fileInputBatch.click(); });
    resetBtn.addEventListener("click", handleReset);
    retryBtn.addEventListener("click", handleReset);
    newAnalysisBtn.addEventListener("click", handleReset);

    // ── Export (#5) ─────────────────────────────────────────────────────
    exportJsonBtn.addEventListener("click", function () { triggerExport("json"); });
    exportCsvBtn.addEventListener("click", function () { triggerExport("csv"); });

    async function triggerExport(format) {
        try {
            const res = await fetch("/api/species/export?format=" + format, { method: "POST" });
            if (!res.ok) { alert("No results to export. Run a detection first."); return; }
            const blob = await res.blob();
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = "species_detection." + format;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
        } catch (err) {
            console.error("Export failed:", err);
            alert("Export failed. Please try again.");
        }
    }

    // ── Lightbox (#12) ──────────────────────────────────────────────────
    previewImage.addEventListener("dblclick", function () {
        if (previewUrl) { openLightbox(previewUrl); }
    });

    // Click on results preview image to open lightbox
    resultsPreviewImg.addEventListener("click", function () {
        if (previewUrl) { openLightbox(previewUrl); }
    });

    function openLightbox(src) {
        lightboxImg.src = src;
        lightbox.style.display = "flex";
        document.body.style.overflow = "hidden";
        lightboxClose.focus();
    }

    function closeLightbox() {
        lightbox.style.display = "none";
        document.body.style.overflow = "";
    }

    lightboxClose.addEventListener("click", closeLightbox);
    lightbox.addEventListener("click", function (e) { if (e.target === lightbox) closeLightbox(); });
    document.addEventListener("keydown", function (e) {
        if (e.key === "Escape") {
            if (lightbox.style.display !== "none") closeLightbox();
            if (compareModal.style.display !== "none") closeCompare();
        }
    });

    // ── Species Comparison — Enhanced (#9) ────────────────────────────────
    function addToCompare(det) {
        if (compareList.length >= 2) {
            compareList.shift(); // Keep max 2
        }
        compareList.push(det);
        if (compareList.length === 2) {
            showCompare();
        }
    }

    function _compareField(label, val1, val2, formatter) {
        const v1 = formatter ? formatter(val1) : escapeHtml(val1 || "—");
        const v2 = formatter ? formatter(val2) : escapeHtml(val2 || "—");
        const isDiff = (val1 || "") !== (val2 || "");
        const diffClass = isDiff ? ' compare-diff' : ' compare-same';
        return {
            left: '<div class="compare-stat' + diffClass + '"><span class="detail-label">' + label + '</span><span class="detail-value">' + v1 + '</span></div>',
            right: '<div class="compare-stat' + diffClass + '"><span class="detail-label">' + label + '</span><span class="detail-value">' + v2 + '</span></div>',
        };
    }

    function showCompare() {
        compareGrid.innerHTML = "";
        const a = compareList[0];
        const b = compareList[1];

        // Build field-by-field comparison rows
        const fields = [
            _compareField("Taxonomic Group", a.taxonomicGroup, b.taxonomicGroup),
            _compareField("Confidence", a.confidence, b.confidence, function (v) {
                const pct = Math.round((v || 0) * 100);
                const color = pct >= 80 ? "#34d399" : pct >= 50 ? "#fbbf24" : "#f87171";
                return '<span style="color:' + color + ';font-weight:700">' + pct + '%</span>';
            }),
            _compareField("Native Region", a.nativeRegion, b.nativeRegion),
            _compareField("Conservation", a.conservationStatus, b.conservationStatus),
            _compareField("Habitat", a.habitat, b.habitat),
        ];

        // Count differences
        let diffCount = 0;
        if ((a.taxonomicGroup || "") !== (b.taxonomicGroup || "")) diffCount++;
        if ((a.nativeRegion || "") !== (b.nativeRegion || "")) diffCount++;
        if ((a.conservationStatus || "") !== (b.conservationStatus || "")) diffCount++;
        if ((a.habitat || "") !== (b.habitat || "")) diffCount++;

        // Build columns
        [a, b].forEach(function (det, idx) {
            const badgeClass = TAXONOMIC_BADGE_CLASS[det.taxonomicGroup] || TAXONOMIC_BADGE_CLASS.Unknown;
            const col = document.createElement("div");
            col.className = "compare-col";

            let html = '<div class="compare-name-row"><h4>' + escapeHtml(det.commonName) + '</h4><span class="badge ' + badgeClass + '">' + escapeHtml(det.taxonomicGroup) + '</span></div>';
            html += '<p class="detection-scientific-name">' + escapeHtml(det.scientificName) + '</p>';

            fields.forEach(function (f) {
                html += idx === 0 ? f.left : f.right;
            });

            if (det.description) {
                html += '<p class="gallery-desc" style="margin-top:0.75rem">' + escapeHtml(det.description) + '</p>';
            }

            col.innerHTML = html;
            compareGrid.appendChild(col);
        });

        // Add diff summary bar
        const summary = document.createElement("div");
        summary.className = "compare-summary";
        summary.innerHTML = '<span class="compare-diff-count">' + diffCount + ' difference' + (diffCount !== 1 ? 's' : '') + ' found</span>';
        compareGrid.parentNode.insertBefore(summary, compareGrid.nextSibling);

        compareModal.style.display = "flex";
        document.body.style.overflow = "hidden";
    }

    function closeCompare() {
        compareModal.style.display = "none";
        document.body.style.overflow = "";
    }

    compareClose.addEventListener("click", closeCompare);
    compareModal.addEventListener("click", function (e) { if (e.target === compareModal) closeCompare(); });

    // ══════════════════════════════════════════════════════════════════════
    // HISTORY TAB
    // ══════════════════════════════════════════════════════════════════════
    async function loadHistory() {
        showSkeleton(historyList, 3);
        try {
            const res = await fetch("/api/history");
            const data = await res.json();
            renderHistory(data.history || []);
        } catch (e) {
            console.error("Failed to load history:", e);
            historyList.innerHTML = '<div class="empty-state"><p>Failed to load history.</p></div>';
        }
    }

    function renderHistory(records) {
        if (records.length === 0) {
            historyList.innerHTML = '<div class="empty-state"><svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1" aria-hidden="true"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg><p>No detections yet. Upload an image to get started.</p></div>';
            return;
        }
        historyList.innerHTML = "";
        records.forEach(function (record) {
            const detections = record.detections || [];
            const names = detections.map(function (d) { return d.commonName; }).join(", ") || "Unknown";
            const time = new Date(record.timestamp).toLocaleString();

            const badges = detections.slice(0, 3).map(function (d) {
                const cls = TAXONOMIC_BADGE_CLASS[d.taxonomicGroup] || TAXONOMIC_BADGE_CLASS.Unknown;
                return '<span class="badge ' + cls + '">' + escapeHtml(d.taxonomicGroup) + '</span>';
            }).join("");

            const item = document.createElement("div");
            item.className = "history-item";
            item.setAttribute("role", "listitem");
            item.innerHTML =
                '<img class="history-thumb" src="/api/uploads/' + escapeHtml(record.image_filename) + '" alt="Detection image" loading="lazy">' +
                '<div class="history-info"><div class="history-title">' + escapeHtml(names) + '</div>' +
                '<div class="history-meta"><span>' + record.total_detected + ' species</span><span>' + time + '</span></div>' +
                '<div class="history-badges">' + badges + '</div></div>' +
                '<button class="history-delete" data-id="' + record.id + '" title="Delete" aria-label="Delete detection"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/></svg></button>';
            historyList.appendChild(item);
        });

        // Delete buttons
        historyList.querySelectorAll(".history-delete").forEach(function (btn) {
            btn.addEventListener("click", async function (e) {
                e.stopPropagation();
                const id = btn.dataset.id;
                if (!confirm("Delete this detection?")) return;
                try {
                    await fetch("/api/history/" + id, { method: "DELETE" });
                    loadHistory();
                } catch (err) { console.error("Delete failed:", err); }
            });
        });
    }

    clearHistoryBtn.addEventListener("click", async function () {
        if (!confirm("Clear all detection history?")) return;
        try {
            await fetch("/api/history", { method: "DELETE" });
            loadHistory();
        } catch (err) { console.error("Clear failed:", err); }
    });

    clearGalleryBtn.addEventListener("click", async function () {
        if (!confirm("Clear all species from gallery? This will also clear detection history.")) return;
        try {
            await fetch("/api/history", { method: "DELETE" });
            loadGallery();
        } catch (err) { console.error("Clear gallery failed:", err); }
    });

    // ══════════════════════════════════════════════════════════════════════
    // GALLERY TAB
    // ══════════════════════════════════════════════════════════════════════
    async function loadGallery() {
        showSkeleton(galleryGrid, 4);
        try {
            const res = await fetch("/api/gallery");
            const data = await res.json();
            renderGallery(data.gallery || []);
        } catch (e) {
            console.error("Failed to load gallery:", e);
            galleryGrid.innerHTML = '<div class="empty-state"><p>Failed to load gallery.</p></div>';
        }
    }

    function renderGallery(items) {
        if (items.length === 0) {
            galleryGrid.innerHTML = '<div class="empty-state"><svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1" aria-hidden="true"><rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/></svg><p>No species detected yet. Gallery will populate after your first analysis.</p></div>';
            return;
        }
        galleryGrid.innerHTML = "";
        items.forEach(function (item) {
            const badgeClass = TAXONOMIC_BADGE_CLASS[item.taxonomicGroup] || TAXONOMIC_BADGE_CLASS.Unknown;
            const card = document.createElement("div");
            card.className = "gallery-card";
            const imgSrc = "/api/uploads/" + escapeHtml(item.image_filename);
            card.innerHTML =
                '<img class="gallery-image" src="' + imgSrc + '" alt="' + escapeHtml(item.commonName) + '" loading="lazy">' +
                '<div class="gallery-info"><div style="display:flex;align-items:center;gap:0.5rem;margin-bottom:0.25rem"><span class="gallery-name">' + escapeHtml(item.commonName) + '</span><span class="badge ' + badgeClass + '">' + escapeHtml(item.taxonomicGroup) + '</span></div>' +
                '<p class="gallery-scientific">' + escapeHtml(item.scientificName) + '</p>' +
                (item.description ? '<p class="gallery-desc">' + escapeHtml(item.description) + '</p>' : '') + '</div>';

            // Lightbox on image click (#12)
            card.querySelector(".gallery-image").addEventListener("click", function () {
                openLightbox(imgSrc);
            });

            galleryGrid.appendChild(card);
        });
    }

    // ══════════════════════════════════════════════════════════════════════
    // SPECIES DATABASE TAB (with pagination)
    // ══════════════════════════════════════════════════════════════════════
    let dbCurrentPage = 1;
    let dbTotalPages = 1;
    let dbCurrentQuery = null;
    let dbCurrentGroup = null;

    async function loadSpeciesDb(query, group, page) {
        page = page || 1;
        dbCurrentPage = page;
        dbCurrentQuery = query || null;
        dbCurrentGroup = group || null;

        showSkeleton(speciesDbGrid, 3);

        try {
            // Load group counts for chips (only first time)
            if (speciesGroupChips.innerHTML === "") {
                const gRes = await fetch("/api/species/database/groups");
                const gData = await gRes.json();
                renderGroupChips(gData.groups || {});
            }

            let url = "/api/species/database?page=" + page + "&limit=50";
            if (query) url = "/api/species/database/search?q=" + encodeURIComponent(query) + "&page=" + page + "&limit=50";
            else if (group) url = "/api/species/database/group/" + encodeURIComponent(group) + "?page=" + page + "&limit=50";

            const res = await fetch(url);
            const data = await res.json();
            const species = data.species || data.results || [];
            dbTotalPages = data.totalPages || 1;
            const total = data.total || species.length;

            renderSpeciesDb(species, total);
            renderPagination();
        } catch (e) {
            console.error("Failed to load species DB:", e);
            speciesDbGrid.innerHTML = '<div class="empty-state"><p>Failed to load species database.</p></div>';
        }
    }

    function renderGroupChips(groups) {
        const allBtn = document.createElement("button");
        allBtn.className = "group-chip active";
        allBtn.textContent = "All";
        allBtn.addEventListener("click", function () {
            activeDbGroup = null;
            speciesSearch.value = "";
            updateChipActive(null);
            loadSpeciesDb(null, null, 1);
        });
        speciesGroupChips.appendChild(allBtn);

        Object.keys(groups).sort().forEach(function (group) {
            const chip = document.createElement("button");
            chip.className = "group-chip";
            chip.innerHTML = escapeHtml(group) + ' <span class="chip-count">' + groups[group] + '</span>';
            chip.addEventListener("click", function () {
                activeDbGroup = group;
                speciesSearch.value = "";
                updateChipActive(group);
                loadSpeciesDb(null, group, 1);
            });
            speciesGroupChips.appendChild(chip);
        });
    }

    function updateChipActive(group) {
        speciesGroupChips.querySelectorAll(".group-chip").forEach(function (c, i) {
            c.classList.remove("active");
            if (group === null && i === 0) c.classList.add("active");
            else if (c.textContent.startsWith(group)) c.classList.add("active");
        });
    }

    function renderSpeciesDb(species, total) {
        if (species.length === 0) {
            speciesDbGrid.innerHTML = '<div class="empty-state"><p>No species found matching your search.</p></div>';
            return;
        }
        speciesDbGrid.innerHTML = "";

        // Total count header
        const countInfo = document.createElement("div");
        countInfo.className = "db-count-info";
        countInfo.innerHTML = '<span>Showing ' + species.length + ' of <strong>' + total + '</strong> species</span>';
        speciesDbGrid.appendChild(countInfo);

        species.forEach(function (sp, i) {
            const card = createDetectionCard({
                commonName: sp.commonName,
                scientificName: sp.scientificName,
                taxonomicGroup: sp.taxonomicGroup,
                description: sp.description,
                nativeRegion: sp.nativeRegion,
                habitat: sp.habitat,
                conservationStatus: sp.conservationStatus
            }, i);
            card.style.opacity = "1";
            card.style.transform = "none";
            card.style.animation = "none";
            speciesDbGrid.appendChild(card);
        });
    }

    function renderPagination() {
        const old = document.getElementById("db-pagination");
        if (old) old.remove();

        if (dbTotalPages <= 1) return;

        const nav = document.createElement("div");
        nav.id = "db-pagination";
        nav.className = "pagination";

        const prevBtn = document.createElement("button");
        prevBtn.className = "btn btn-outline btn-sm";
        prevBtn.textContent = "← Previous";
        prevBtn.disabled = dbCurrentPage <= 1;
        prevBtn.addEventListener("click", function () {
            if (dbCurrentPage > 1) loadSpeciesDb(dbCurrentQuery, dbCurrentGroup, dbCurrentPage - 1);
        });

        const info = document.createElement("span");
        info.className = "pagination-info";
        info.textContent = "Page " + dbCurrentPage + " of " + dbTotalPages;

        const nextBtn = document.createElement("button");
        nextBtn.className = "btn btn-outline btn-sm";
        nextBtn.textContent = "Next →";
        nextBtn.disabled = dbCurrentPage >= dbTotalPages;
        nextBtn.addEventListener("click", function () {
            if (dbCurrentPage < dbTotalPages) loadSpeciesDb(dbCurrentQuery, dbCurrentGroup, dbCurrentPage + 1);
        });

        nav.appendChild(prevBtn);
        nav.appendChild(info);
        nav.appendChild(nextBtn);
        speciesDbGrid.appendChild(nav);
    }

    // Species search with debounce
    let searchTimeout = null;
    speciesSearch.addEventListener("input", function () {
        clearTimeout(searchTimeout);
        const q = speciesSearch.value.trim();
        searchTimeout = setTimeout(function () {
            activeDbGroup = null;
            updateChipActive(null);
            if (q.length > 0) loadSpeciesDb(q, null, 1);
            else loadSpeciesDb(null, null, 1);
        }, 300);
    });

    // ── Skeleton Loader (#11) ───────────────────────────────────────────
    function showSkeleton(container, count) {
        container.innerHTML = "";
        for (let i = 0; i < count; i++) {
            if (skeletonTemplate) {
                const clone = skeletonTemplate.content.cloneNode(true);
                container.appendChild(clone);
            }
        }
    }

    // ── Utility ─────────────────────────────────────────────────────────
    function escapeHtml(text) {
        if (!text) return "";
        const div = document.createElement("div");
        div.textContent = text;
        return div.innerHTML;
    }

})();
