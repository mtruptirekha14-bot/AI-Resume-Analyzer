/**
 * script.js
 * ---------
 * Client-side logic for the AI Resume Analyzer SaaS Dashboard.
 * Handles navigation, PDF drag-and-drop validation, live JD skill extraction,
 * resume analysis requests, SVG/progress-bar visualizations, and SQLite history.
 */

const MAX_FILE_BYTES = 5 * 1024 * 1024; // 5 MB limit matching Flask backend
const GAUGE_CIRCUMFERENCE = 2 * Math.PI * 64; // r=64 in SVG viewBox

// Sample Job Descriptions to help users test the analyzer quickly
const SAMPLE_JDS = {
    aiml: {
        title: "AI / Machine Learning Intern",
        text: `We are looking for an AI / Machine Learning Intern to help build NLP and predictive modeling pipelines.
Required Skills:
- Strong programming in Python and SQL
- Hands-on experience with Machine Learning, Scikit-learn, Pandas, and NumPy
- Familiarity with Deep Learning frameworks such as PyTorch or TensorFlow
- Basic knowledge of Natural Language Processing (NLP), Hugging Face, and REST API development with Flask or FastAPI
- Version control with Git and GitHub; familiarity with Docker is a plus
- Good problem solving, data visualization (Matplotlib/Seaborn), and communication skills`,
    },
    backend: {
        title: "Python Backend Developer (Flask)",
        text: `Seeking a Junior Python Backend Developer to design and maintain scalable web APIs.
Requirements:
- Proficiency in Python, Flask or Django, and REST API design
- Experience with relational databases such as PostgreSQL, MySQL, or SQLite
- Familiarity with HTML, CSS, JavaScript, Git, and unit testing with Pytest
- Basic understanding of Docker, Linux, and CI/CD pipelines (GitHub Actions)
- Strong understanding of Data Structures, Algorithms, and Object-Oriented Programming`,
    },
    data: {
        title: "Data Analyst Intern",
        text: `Join our analytics team as a Data Analyst Intern to turn raw datasets into actionable insights.
Key Qualifications:
- Strong skills in SQL, Python, Pandas, NumPy, and Data Analysis
- Experience building dashboards in Power BI or Tableau
- Knowledge of Statistics, Feature Engineering, and Data Visualization (Matplotlib, Seaborn)
- Comfortable working in Jupyter Notebook and collaborating using Git and Agile practices
- Strong communication and teamwork skills`,
    },
};

const SECTION_META = {
    dashboard: {
        title: "Dashboard",
        subtitle: "Overview of your latest resume skill match and gap insights",
    },
    analyzer: {
        title: "Resume Analyzer",
        subtitle: "Upload a PDF resume and compare it against a target job description",
    },
    history: {
        title: "Analysis History",
        subtitle: "Browse and revisit previous resume analyses saved in SQLite",
    },
    about: {
        title: "About",
        subtitle: "How the NLP keyword engine works and important scoring disclaimers",
    },
};

// Application state
let selectedPdfFile = null;
let historyRecords = [];
let toastTimer = null;

// DOM references
const sidebar = document.getElementById("sidebar");
const sidebarOverlay = document.getElementById("sidebarOverlay");
const openSidebarBtn = document.getElementById("openSidebarBtn");
const closeSidebarBtn = document.getElementById("closeSidebarBtn");

const navItems = document.querySelectorAll(".nav-item");
const viewSections = document.querySelectorAll(".view-section");
const pageTitle = document.getElementById("pageTitle");
const pageSubtitle = document.getElementById("pageSubtitle");
const historyCountBadge = document.getElementById("historyCountBadge");

// Analyzer form elements
const analyzerForm = document.getElementById("analyzerForm");
const dropZone = document.getElementById("dropZone");
const resumeInput = document.getElementById("resumeInput");
const selectedFileCard = document.getElementById("selectedFileCard");
const selectedFileName = document.getElementById("selectedFileName");
const selectedFileSize = document.getElementById("selectedFileSize");
const removeFileBtn = document.getElementById("removeFileBtn");
const jobTitleInput = document.getElementById("jobTitleInput");
const jobDescInput = document.getElementById("jobDescInput");
const jdCharCount = document.getElementById("jdCharCount");
const previewJdSkillsBtn = document.getElementById("previewJdSkillsBtn");
const jdPreviewContainer = document.getElementById("jdPreviewContainer");
const jdPreviewCount = document.getElementById("jdPreviewCount");
const analyzerErrorBox = document.getElementById("analyzerErrorBox");
const analyzeSubmitBtn = document.getElementById("analyzeSubmitBtn");
const analyzeBtnText = document.getElementById("analyzeBtnText");
const analyzeSpinner = document.getElementById("analyzeSpinner");
const resumeExcerptBox = document.getElementById("resumeExcerptBox");
const sectionsChecklist = document.getElementById("sectionsChecklist");

// Dashboard elements
const dashboardEmptyState = document.getElementById("dashboardEmptyState");
const dashboardContent = document.getElementById("dashboardContent");

// History elements
const historySearchInput = document.getElementById("historySearchInput");
const clearHistoryBtn = document.getElementById("clearHistoryBtn");
const historyEmptyState = document.getElementById("historyEmptyState");
const historyTableWrap = document.getElementById("historyTableWrap");
const historyTableBody = document.getElementById("historyTableBody");

/* ==========================================================================
   Navigation & UI Helpers
   ========================================================================== */

function switchSection(sectionKey) {
    navItems.forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.section === sectionKey);
    });

    viewSections.forEach((sec) => {
        sec.classList.toggle("active", sec.id === `section-${sectionKey}`);
    });

    const meta = SECTION_META[sectionKey] || SECTION_META.dashboard;
    pageTitle.textContent = meta.title;
    pageSubtitle.textContent = meta.subtitle;

    closeMobileSidebar();
}

function openMobileSidebar() {
    sidebar.classList.add("open");
    sidebarOverlay.classList.add("visible");
}

function closeMobileSidebar() {
    sidebar.classList.remove("open");
    sidebarOverlay.classList.remove("visible");
}

function showToast(message) {
    const toast = document.getElementById("toast");
    toast.textContent = message;
    toast.classList.remove("hidden");

    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
        toast.classList.add("hidden");
    }, 3400);
}

function showAnalyzerError(message) {
    if (!message) {
        analyzerErrorBox.textContent = "";
        analyzerErrorBox.classList.add("hidden");
        return;
    }
    analyzerErrorBox.textContent = message;
    analyzerErrorBox.classList.remove("hidden");
}

function formatBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

/* ==========================================================================
   File Upload Validation & Drag-and-Drop
   ========================================================================== */

function setSelectedFile(file) {
    showAnalyzerError("");
    if (!file) {
        selectedPdfFile = null;
        selectedFileCard.classList.add("hidden");
        resumeInput.value = "";
        return;
    }

    const isPdfName = file.name.toLowerCase().endsWith(".pdf");
    const isPdfMime = !file.type || file.type === "application/pdf";

    if (!isPdfName || !isPdfMime) {
        showAnalyzerError("Invalid file format. Please upload a PDF (.pdf) file.");
        resumeInput.value = "";
        return;
    }

    if (file.size === 0) {
        showAnalyzerError("The selected PDF file appears to be empty.");
        resumeInput.value = "";
        return;
    }

    if (file.size > MAX_FILE_BYTES) {
        showAnalyzerError("File size exceeds the 5 MB maximum limit. Please choose a smaller PDF.");
        resumeInput.value = "";
        return;
    }

    selectedPdfFile = file;
    selectedFileName.textContent = file.name;
    selectedFileSize.textContent = formatBytes(file.size);
    selectedFileCard.classList.remove("hidden");
}

dropZone.addEventListener("click", () => resumeInput.click());
dropZone.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        resumeInput.click();
    }
});

resumeInput.addEventListener("change", (event) => {
    const file = event.target.files[0];
    if (file) setSelectedFile(file);
});

dropZone.addEventListener("dragover", (event) => {
    event.preventDefault();
    dropZone.classList.add("drag-over");
});

dropZone.addEventListener("dragleave", () => {
    dropZone.classList.remove("drag-over");
});

dropZone.addEventListener("drop", (event) => {
    event.preventDefault();
    dropZone.classList.remove("drag-over");
    const file = event.dataTransfer.files[0];
    if (file) setSelectedFile(file);
});

removeFileBtn.addEventListener("click", () => setSelectedFile(null));

/* ==========================================================================
   Job Description Live Skill Extraction
   ========================================================================== */

jobDescInput.addEventListener("input", () => {
    jdCharCount.textContent = `${jobDescInput.value.length} characters`;
});

async function extractAndRenderJdSkills() {
    const jdText = jobDescInput.value.trim();
    showAnalyzerError("");

    if (jdText.length < 10) {
        showAnalyzerError("Please enter at least a few sentences in the job description first.");
        return;
    }

    previewJdSkillsBtn.disabled = true;
    previewJdSkillsBtn.textContent = "Extracting...";

    try {
        const response = await fetch("/api/extract-jd-skills", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ job_description: jdText }),
        });

        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || "Failed to extract job description skills.");
        }

        renderJdPreview(data);
    } catch (err) {
        showAnalyzerError(err.message);
    } finally {
        previewJdSkillsBtn.disabled = false;
        previewJdSkillsBtn.textContent = "Extract JD Skills";
    }
}

function renderJdPreview(data) {
    jdPreviewCount.textContent = String(data.total_skills || 0);
    jdPreviewContainer.innerHTML = "";
    jdPreviewContainer.classList.remove("jd-preview-empty");

    const byCategory = data.by_category || {};
    const categories = Object.keys(byCategory);

    if (categories.length === 0) {
        const msg = document.createElement("p");
        msg.className = "empty-chip-msg";
        msg.textContent =
            "No predefined technical skills were matched. Top NLP keywords detected: " +
            ((data.top_keywords || []).join(", ") || "none");
        jdPreviewContainer.appendChild(msg);
        return;
    }

    categories.forEach((cat) => {
        const group = document.createElement("div");
        group.className = "jd-cat-group";

        const title = document.createElement("div");
        title.className = "jd-cat-title";
        title.textContent = cat;
        group.appendChild(title);

        const chipsWrap = document.createElement("div");
        chipsWrap.className = "skill-chips";
        byCategory[cat].forEach((skill) => {
            const chip = document.createElement("span");
            chip.className = "chip chip-purple";
            chip.textContent = skill;
            chipsWrap.appendChild(chip);
        });

        group.appendChild(chipsWrap);
        jdPreviewContainer.appendChild(group);
    });
}

previewJdSkillsBtn.addEventListener("click", extractAndRenderJdSkills);

// Sample JD Quick-Fill Buttons
document.querySelectorAll(".sample-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
        const key = btn.dataset.sample;
        const sample = SAMPLE_JDS[key];
        if (!sample) return;

        jobTitleInput.value = sample.title;
        jobDescInput.value = sample.text;
        jdCharCount.textContent = `${sample.text.length} characters`;
        extractAndRenderJdSkills();
    });
});

/* ==========================================================================
   Analyze Resume Submission
   ========================================================================== */

analyzerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    showAnalyzerError("");

    if (!selectedPdfFile) {
        showAnalyzerError("Please upload your PDF resume first.");
        return;
    }

    const jdText = jobDescInput.value.trim();
    if (jdText.length < 25) {
        showAnalyzerError("Please enter a job description of at least 25 characters.");
        return;
    }

    const formData = new FormData();
    formData.append("resume", selectedPdfFile);
    formData.append("job_title", jobTitleInput.value.trim());
    formData.append("job_description", jdText);

    analyzeSubmitBtn.disabled = true;
    analyzeBtnText.textContent = "Analyzing Resume...";
    analyzeSpinner.classList.remove("hidden");

    try {
        const response = await fetch("/api/analyze", {
            method: "POST",
            body: formData,
        });

        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || "Unable to analyze resume.");
        }

        // Update JD preview & Resume excerpt panel
        renderJdPreview({
            total_skills: data.total_jd_skills,
            by_category: buildJdCategoryPreviewFromResult(data.category_breakdown),
            top_keywords: data.jd_top_keywords,
        });
        renderResumeExcerpt(data);

        // Render full Dashboard and refresh SQLite history
        renderDashboard(data);
        await loadHistory(false);

        showToast("Analysis complete and saved to history!");
        switchSection("dashboard");
    } catch (err) {
        showAnalyzerError(err.message);
    } finally {
        analyzeSubmitBtn.disabled = false;
        analyzeBtnText.textContent = "Analyze Resume Match";
        analyzeSpinner.classList.add("hidden");
    }
});

function buildJdCategoryPreviewFromResult(categoryBreakdown) {
    const out = {};
    if (!categoryBreakdown) return out;
    Object.entries(categoryBreakdown).forEach(([cat, info]) => {
        const allSkills = [...(info.matched || []), ...(info.missing || [])];
        if (allSkills.length > 0) out[cat] = allSkills;
    });
    return out;
}

function renderResumeExcerpt(data) {
    if (data.resume_excerpt) {
        resumeExcerptBox.textContent = data.resume_excerpt;
    }

    const sections = data.sections_detected || {};
    const keys = Object.keys(sections);
    if (keys.length === 0) {
        sectionsChecklist.classList.add("hidden");
        return;
    }

    sectionsChecklist.innerHTML = "";
    sectionsChecklist.classList.remove("hidden");

    keys.forEach((sectionName) => {
        const present = sections[sectionName];
        const flag = document.createElement("span");
        flag.className = `section-flag ${present ? "ok" : "miss"}`;
        flag.textContent = `${present ? "✓" : "!"} ${sectionName}`;
        sectionsChecklist.appendChild(flag);
    });
}

/* ==========================================================================
   Dashboard Rendering
   ========================================================================== */

function getMatchTier(pct) {
    if (pct >= 75) return { label: "Strong Match", cls: "status-green" };
    if (pct >= 45) return { label: "Moderate", cls: "status-purple" };
    return { label: "Needs Gaps Closed", cls: "status-amber" };
}

function renderSkillChips(container, skills, chipClass, emptyText) {
    container.innerHTML = "";
    if (!skills || skills.length === 0) {
        const p = document.createElement("p");
        p.className = "empty-chip-msg";
        p.textContent = emptyText;
        container.appendChild(p);
        return;
    }

    skills.forEach((skill) => {
        const span = document.createElement("span");
        span.className = `chip ${chipClass}`;
        span.textContent = skill;
        container.appendChild(span);
    });
}

function renderDashboard(data) {
    dashboardEmptyState.classList.add("hidden");
    dashboardContent.classList.remove("hidden");

    const matchPct = Number(data.match_percentage || 0);
    const simPct = Number(data.text_similarity || 0);
    const matched = data.matched_skills || [];
    const missing = data.missing_skills || [];
    const extra = data.extra_skills || [];
    const totalReq = matched.length + missing.length;

    // Meta banner
    document.getElementById("dashFilename").textContent = data.filename || "resume.pdf";
    document.getElementById("dashJobTitle").textContent = data.job_title || "Target Role";
    document.getElementById("dashWordCount").textContent = `${data.resume_word_count || 0} words`;
    document.getElementById("dashTimestamp").textContent = data.created_at || "Just now";

    // KPI Cards
    const tier = getMatchTier(matchPct);
    const tierBadge = document.getElementById("kpiMatchTier");
    tierBadge.textContent = tier.label;
    tierBadge.className = `status-badge ${tier.cls}`;

    document.getElementById("kpiMatchValue").textContent = `${matchPct}%`;
    document.getElementById("kpiSimilarityValue").textContent = `${simPct}%`;
    document.getElementById("kpiMatchedCount").textContent = `${matched.length} / ${totalReq}`;
    document.getElementById("kpiMissingCount").textContent = String(missing.length);

    // Radial Gauge animation
    const gaugeCircle = document.getElementById("gaugeProgressCircle");
    const offset = GAUGE_CIRCUMFERENCE * (1 - Math.min(Math.max(matchPct, 0), 100) / 100);
    gaugeCircle.style.strokeDashoffset = String(offset);
    document.getElementById("gaugePercentText").textContent = `${matchPct}%`;

    // Section completeness % computed directly from detected resume sections
    let sectionPct = 0;
    if (data.sections_detected) {
        const vals = Object.values(data.sections_detected);
        const found = vals.filter(Boolean).length;
        sectionPct = vals.length ? Math.round((found / vals.length) * 100) : 0;
    }

    document.getElementById("barSkillPct").textContent = `${matchPct}%`;
    document.getElementById("barSkillFill").style.width = `${matchPct}%`;

    document.getElementById("barSimilarityPct").textContent = `${simPct}%`;
    document.getElementById("barSimilarityFill").style.width = `${simPct}%`;

    document.getElementById("barSectionPct").textContent = `${sectionPct}%`;
    document.getElementById("barSectionFill").style.width = `${sectionPct}%`;

    // Category Breakdown Chart
    const catContainer = document.getElementById("categoryChartContainer");
    catContainer.innerHTML = "";
    const breakdown = data.category_breakdown || {};
    const catEntries = Object.entries(breakdown);

    if (catEntries.length === 0) {
        const msg = document.createElement("p");
        msg.className = "empty-chip-msg";
        msg.textContent = "No categorized technical skills were detected in this job description.";
        catContainer.appendChild(msg);
    } else {
        catEntries.forEach(([catName, stats]) => {
            const row = document.createElement("div");
            row.className = "cat-row";

            const top = document.createElement("div");
            top.className = "cat-row-top";

            const nameSpan = document.createElement("span");
            nameSpan.className = "cat-name";
            nameSpan.textContent = catName;

            const countSpan = document.createElement("span");
            countSpan.className = "cat-count";
            countSpan.textContent = `${stats.matched_count} / ${stats.required} (${stats.percentage}%)`;

            top.appendChild(nameSpan);
            top.appendChild(countSpan);

            const track = document.createElement("div");
            track.className = "progress-track";

            const fill = document.createElement("div");
            fill.className = "progress-fill";
            fill.style.width = `${stats.percentage}%`;

            track.appendChild(fill);
            row.appendChild(top);
            row.appendChild(track);
            catContainer.appendChild(row);
        });
    }

    // Summary & Disclaimer
    document.getElementById("dashSummaryText").textContent = data.summary || "";
    document.getElementById("dashDisclaimerText").textContent =
        data.disclaimer ||
        "This score reflects automated keyword matching and basic TF-IDF text similarity, not an official ATS score.";

    // Skill Chips
    document.getElementById("matchedBadgeCount").textContent = String(matched.length);
    document.getElementById("missingBadgeCount").textContent = String(missing.length);
    document.getElementById("extraBadgeCount").textContent = String(extra.length);

    renderSkillChips(
        document.getElementById("matchedSkillsList"),
        matched,
        "chip-match",
        "No matching skills found from the job description."
    );
    renderSkillChips(
        document.getElementById("missingSkillsList"),
        missing,
        "chip-missing",
        "Great! No missing skills detected from the job description."
    );
    renderSkillChips(
        document.getElementById("extraSkillsList"),
        extra,
        "chip-purple",
        "No additional skills detected outside the job description."
    );

    // Suggestions
    const sugContainer = document.getElementById("suggestionsList");
    sugContainer.innerHTML = "";
    const suggestions = data.suggestions || [];

    suggestions.forEach((item) => {
        const box = document.createElement("div");
        box.className = "suggestion-item";

        const top = document.createElement("div");
        top.className = "suggestion-top";

        const title = document.createElement("strong");
        title.textContent = item.title;

        const badge = document.createElement("span");
        const pLower = (item.priority || "Info").toLowerCase();
        const badgeCls =
            pLower === "high"
                ? "status-amber"
                : pLower === "good"
                ? "status-green"
                : "status-purple";
        badge.className = `status-badge ${badgeCls}`;
        badge.textContent = item.priority || "Tip";

        top.appendChild(title);
        top.appendChild(badge);

        const desc = document.createElement("p");
        desc.textContent = item.detail;

        box.appendChild(top);
        box.appendChild(desc);
        sugContainer.appendChild(box);
    });
}

/* ==========================================================================
   SQLite History Management
   ========================================================================== */

async function loadHistory(loadLatestIntoDashboard = false) {
    try {
        const response = await fetch("/api/history");
        if (!response.ok) return;

        const data = await response.json();
        historyRecords = data.history || [];

        const stats = data.stats || {};
        document.getElementById("histTotalCount").textContent = String(stats.total_analyses || 0);
        document.getElementById("histAvgMatch").textContent = `${stats.average_match || 0}%`;
        document.getElementById("histBestMatch").textContent = `${stats.best_match || 0}%`;
        historyCountBadge.textContent = String(stats.total_analyses || 0);

        renderHistoryTable();

        if (loadLatestIntoDashboard && historyRecords.length > 0) {
            renderDashboard(historyRecords[0]);
        }
    } catch (err) {
        console.error("Failed to load history:", err);
    }
}

function renderHistoryTable() {
    const query = historySearchInput.value.trim().toLowerCase();
    const filtered = historyRecords.filter(
        (rec) =>
            rec.filename.toLowerCase().includes(query) ||
            rec.job_title.toLowerCase().includes(query)
    );

    if (filtered.length === 0) {
        historyEmptyState.classList.remove("hidden");
        historyTableWrap.classList.add("hidden");
        historyEmptyState.textContent =
            historyRecords.length === 0
                ? "No saved analyses yet. Run your first resume analysis to see your SQLite history here."
                : "No matching history records found for your search.";
        return;
    }

    historyEmptyState.classList.add("hidden");
    historyTableWrap.classList.remove("hidden");
    historyTableBody.innerHTML = "";

    filtered.forEach((rec) => {
        const tr = document.createElement("tr");

        const tdDate = document.createElement("td");
        tdDate.textContent = rec.created_at;

        const tdFile = document.createElement("td");
        const fileStrong = document.createElement("strong");
        fileStrong.textContent = rec.filename;
        tdFile.appendChild(fileStrong);

        const tdRole = document.createElement("td");
        tdRole.textContent = rec.job_title;

        const tdMatch = document.createElement("td");
        const progWrap = document.createElement("div");
        progWrap.className = "mini-progress-wrap";
        const miniProg = document.createElement("div");
        miniProg.className = "mini-progress";
        const miniFill = document.createElement("span");
        miniFill.style.width = `${rec.match_percentage}%`;
        miniProg.appendChild(miniFill);
        const pctText = document.createElement("strong");
        pctText.textContent = `${rec.match_percentage}%`;
        progWrap.appendChild(miniProg);
        progWrap.appendChild(pctText);
        tdMatch.appendChild(progWrap);

        const tdSim = document.createElement("td");
        tdSim.textContent = `${rec.text_similarity}%`;

        const tdSkills = document.createElement("td");
        const matchedCount = (rec.matched_skills || []).length;
        const missingCount = (rec.missing_skills || []).length;
        tdSkills.textContent = `${matchedCount} matched / ${missingCount} missing`;

        const tdActions = document.createElement("td");
        tdActions.className = "text-right";
        const actWrap = document.createElement("div");
        actWrap.className = "table-actions";

        const viewBtn = document.createElement("button");
        viewBtn.type = "button";
        viewBtn.className = "btn btn-secondary btn-sm";
        viewBtn.textContent = "View";
        viewBtn.addEventListener("click", () => viewHistoryItem(rec.id));

        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.className = "btn-text-danger";
        delBtn.textContent = "Delete";
        delBtn.addEventListener("click", () => deleteHistoryItem(rec.id));

        actWrap.appendChild(viewBtn);
        actWrap.appendChild(delBtn);
        tdActions.appendChild(actWrap);

        tr.appendChild(tdDate);
        tr.appendChild(tdFile);
        tr.appendChild(tdRole);
        tr.appendChild(tdMatch);
        tr.appendChild(tdSim);
        tr.appendChild(tdSkills);
        tr.appendChild(tdActions);

        historyTableBody.appendChild(tr);
    });
}

async function viewHistoryItem(id) {
    try {
        const response = await fetch(`/api/history/${id}`);
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Record not found.");

        renderDashboard(data);
        switchSection("dashboard");
        showToast("Loaded historical analysis into Dashboard.");
    } catch (err) {
        showToast(err.message);
    }
}

async function deleteHistoryItem(id) {
    try {
        const response = await fetch(`/api/history/${id}`, { method: "DELETE" });
        if (!response.ok) throw new Error("Failed to delete record.");

        await loadHistory(false);
        showToast("Analysis record deleted.");
    } catch (err) {
        showToast(err.message);
    }
}

clearHistoryBtn.addEventListener("click", async () => {
    if (historyRecords.length === 0) return;
    if (!confirm("Delete all saved analysis history from SQLite?")) return;

    try {
        const response = await fetch("/api/history", { method: "DELETE" });
        if (!response.ok) throw new Error("Failed to clear history.");

        await loadHistory(false);
        dashboardContent.classList.add("hidden");
        dashboardEmptyState.classList.remove("hidden");
        showToast("All analysis history cleared.");
    } catch (err) {
        showToast(err.message);
    }
});

historySearchInput.addEventListener("input", renderHistoryTable);

/* ==========================================================================
   Event Wiring & Initial Load
   ========================================================================== */

navItems.forEach((btn) => {
    btn.addEventListener("click", () => switchSection(btn.dataset.section));
});

document.getElementById("quickAnalyzeNavBtn").addEventListener("click", () => {
    switchSection("analyzer");
});

document.getElementById("emptyStartBtn").addEventListener("click", () => {
    switchSection("analyzer");
});

openSidebarBtn.addEventListener("click", openMobileSidebar);
closeSidebarBtn.addEventListener("click", closeMobileSidebar);
sidebarOverlay.addEventListener("click", closeMobileSidebar);

// Load SQLite history on page load and display latest run if available
document.addEventListener("DOMContentLoaded", () => {
    loadHistory(true);
});
