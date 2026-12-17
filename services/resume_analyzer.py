"""
resume_analyzer.py
------------------
Core PDF extraction, skill matching, and basic NLP analysis engine.
Designed to be transparent, educational, and beginner-friendly:
- Uses PyPDF to extract text from uploaded PDF bytes (without saving files).
- Uses regex token-boundary matching + curated skill aliases for skill extraction.
- Uses smoothed TF-IDF + Cosine Similarity (pure Python) for text similarity.
- Clearly treats results as keyword/NLP matching, NOT an official ATS score.
"""

import io
import math
import re
from collections import Counter
from typing import Any, Dict, List, Set, Tuple

from pypdf import PdfReader

# Common English and job-posting stopwords ignored during NLP keyword extraction
STOPWORDS: Set[str] = {
    "a", "about", "above", "across", "after", "all", "also", "am", "an", "and",
    "any", "are", "as", "at", "be", "because", "been", "being", "below", "between",
    "both", "but", "by", "can", "could", "did", "do", "does", "doing", "done",
    "during", "each", "either", "etc", "few", "for", "from", "further", "get",
    "good", "great", "had", "has", "have", "having", "he", "her", "here", "hers",
    "him", "his", "how", "i", "if", "in", "into", "is", "it", "its", "just",
    "know", "like", "make", "many", "may", "me", "more", "most", "must", "my",
    "near", "need", "new", "no", "nor", "not", "now", "of", "off", "on", "once",
    "one", "only", "or", "other", "our", "out", "over", "own", "per", "role",
    "same", "she", "should", "so", "some", "strong", "such", "than", "that",
    "the", "their", "them", "then", "there", "these", "they", "this", "those",
    "through", "to", "too", "under", "up", "use", "using", "very", "want", "was",
    "we", "well", "were", "what", "when", "where", "which", "while", "who",
    "will", "with", "work", "working", "would", "you", "your",
    # Generic resume / JD filler words
    "ability", "applicant", "apply", "bachelor", "candidate", "candidates",
    "company", "degree", "description", "develop", "developer", "developing",
    "duties", "engineering", "environment", "equivalent", "excellent", "experience",
    "experienced", "familiarity", "field", "following", "ideal", "including",
    "intern", "internship", "job", "knowledge", "looking", "minimum", "plus",
    "position", "preferred", "proficiency", "proficient", "qualifications",
    "qualified", "related", "required", "requirements", "responsibilities",
    "responsible", "resume", "seeking", "skill", "skills", "solutions", "team",
    "teams", "technical", "technology", "understand", "understanding", "year",
    "years",
}

# Categorized skills mapped to search aliases.
# Canonical Name -> List of aliases (lowercased unless noted in CASE_SENSITIVE_SKILLS)
SKILL_CATEGORIES: Dict[str, Dict[str, List[str]]] = {
    "Programming Languages": {
        "Python": ["python", "python3"],
        "Java": ["java"],
        "C": ["C"],
        "C++": ["c++", "cpp"],
        "C#": ["c#", "csharp"],
        "JavaScript": ["javascript", "js", "ecmascript"],
        "TypeScript": ["typescript", "ts"],
        "Go": ["Go", "golang"],
        "Rust": ["rust"],
        "R": ["R", "r programming", "rstudio"],
        "SQL": ["sql", "t-sql", "pl/sql"],
        "PHP": ["php"],
        "Kotlin": ["kotlin"],
        "Swift": ["swift"],
        "Bash / Shell": ["bash", "shell scripting", "shell script"],
    },
    "AI, ML & Data Science": {
        "Machine Learning": ["machine learning", "ml"],
        "Deep Learning": ["deep learning", "dl", "neural networks", "neural network"],
        "Natural Language Processing": ["natural language processing", "nlp", "text mining"],
        "Computer Vision": ["computer vision", "cv", "image processing"],
        "TensorFlow": ["tensorflow", "tf"],
        "PyTorch": ["pytorch"],
        "Keras": ["keras"],
        "Scikit-learn": ["scikit-learn", "scikit learn", "sklearn"],
        "Pandas": ["pandas"],
        "NumPy": ["numpy"],
        "Matplotlib": ["matplotlib"],
        "Seaborn": ["seaborn"],
        "SciPy": ["scipy"],
        "OpenCV": ["opencv"],
        "Hugging Face": ["hugging face", "huggingface", "transformers"],
        "LangChain": ["langchain"],
        "Generative AI": ["generative ai", "gen ai", "genai"],
        "LLMs": ["llm", "llms", "large language models", "large language model"],
        "Prompt Engineering": ["prompt engineering"],
        "Feature Engineering": ["feature engineering"],
        "Statistics": ["statistics", "statistical analysis", "probability"],
        "Data Analysis": ["data analysis", "data analytics", "exploratory data analysis", "eda"],
        "Data Visualization": ["data visualization", "data visualisation"],
        "Power BI": ["power bi", "powerbi"],
        "Tableau": ["tableau"],
        "Jupyter": ["jupyter", "jupyter notebook", "jupyter notebooks"],
    },
    "Web & Backend": {
        "HTML": ["html", "html5"],
        "CSS": ["css", "css3"],
        "React": ["react", "reactjs", "react.js"],
        "Next.js": ["next.js", "nextjs"],
        "Angular": ["angular", "angularjs"],
        "Vue.js": ["vue", "vue.js", "vuejs"],
        "Tailwind CSS": ["tailwind", "tailwind css", "tailwindcss"],
        "Bootstrap": ["bootstrap"],
        "Flask": ["flask"],
        "Django": ["django"],
        "FastAPI": ["fastapi", "fast api"],
        "Node.js": ["node.js", "nodejs", "node js"],
        "Express.js": ["express", "express.js", "expressjs"],
        "REST API": ["rest api", "restful api", "restful apis", "rest apis", "restful"],
        "GraphQL": ["graphql"],
        "WebSockets": ["websockets", "websocket"],
    },
    "Databases & Cloud": {
        "MySQL": ["mysql"],
        "PostgreSQL": ["postgresql", "postgres"],
        "SQLite": ["sqlite", "sqlite3"],
        "MongoDB": ["mongodb", "mongo"],
        "Redis": ["redis"],
        "Firebase": ["firebase"],
        "AWS": ["aws", "amazon web services"],
        "Google Cloud": ["google cloud", "gcp", "google cloud platform"],
        "Azure": ["azure", "microsoft azure"],
        "Docker": ["docker", "containers", "containerization"],
        "Kubernetes": ["kubernetes", "k8s"],
        "Linux": ["linux", "ubuntu"],
        "CI/CD": ["ci/cd", "ci cd", "continuous integration", "continuous deployment"],
        "GitHub Actions": ["github actions"],
    },
    "Tools & Practices": {
        "Git": ["git"],
        "GitHub": ["github"],
        "VS Code": ["vs code", "vscode", "visual studio code"],
        "Agile": ["agile"],
        "Scrum": ["scrum"],
        "Unit Testing": ["unit testing", "unit tests"],
        "Pytest": ["pytest"],
        "Data Structures": ["data structures", "dsa"],
        "Algorithms": ["algorithms", "algorithm"],
        "Object-Oriented Programming": ["object-oriented programming", "object oriented programming", "oop"],
        "System Design": ["system design"],
        "Problem Solving": ["problem solving", "problem-solving"],
        "Communication": ["communication", "communication skills"],
        "Teamwork": ["teamwork", "collaboration", "team player"],
        "Leadership": ["leadership"],
    },
}

# Exact case-sensitive tokens to avoid false positives on everyday English words
# (e.g., "go" in "go to market" or lowercase "c" / "r").
CASE_SENSITIVE_ALIASES: Set[str] = {"C", "R", "Go"}


def extract_text_from_pdf(pdf_bytes: bytes) -> Tuple[str, int]:
    """
    Extract plain text and page count from in-memory PDF bytes using PyPDF.
    Raises ValueError with an understandable message if extraction fails.
    """
    if not pdf_bytes:
        raise ValueError("The uploaded PDF file is empty.")

    # Verify standard PDF magic bytes header
    if not pdf_bytes.lstrip().startswith(b"%PDF-"):
        raise ValueError("The uploaded file does not appear to be a valid PDF document.")

    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except Exception as exc:
        raise ValueError(f"Unable to read this PDF file: {exc}") from exc

    if reader.is_encrypted:
        raise ValueError(
            "This PDF is password-protected or encrypted. Please upload an unlocked PDF."
        )

    page_texts: List[str] = []
    for page in reader.pages:
        try:
            text = page.extract_text() or ""
            if text.strip():
                page_texts.append(text)
        except Exception:
            # Skip unreadable page content gracefully while trying remaining pages
            continue

    combined_text = "\n".join(page_texts).strip()
    if not combined_text or len(combined_text) < 20:
        raise ValueError(
            "Could not extract readable text from this PDF. "
            "It may be a scanned image PDF without embedded text."
        )

    return combined_text, len(reader.pages)


def _build_alias_pattern(alias: str) -> re.Pattern:
    """
    Build a regex pattern with custom token boundaries so symbols like C++, C#,
    Node.js, and CI/CD match cleanly without partial-word false positives.
    """
    escaped = re.escape(alias)
    pattern = rf"(?<![a-zA-Z0-9_+#.]){escaped}(?![a-zA-Z0-9_+#.])"
    flags = 0 if alias in CASE_SENSITIVE_ALIASES else re.IGNORECASE
    return re.compile(pattern, flags)


# Pre-compile all skill regexes once at startup for fast matching
_COMPILED_SKILL_PATTERNS: Dict[str, Dict[str, List[re.Pattern]]] = {
    category: {
        skill: [_build_alias_pattern(alias) for alias in aliases]
        for skill, aliases in skills.items()
    }
    for category, skills in SKILL_CATEGORIES.items()
}


def extract_skills(text: str) -> Tuple[List[str], Dict[str, List[str]]]:
    """
    Detect skills in a given text using compiled boundary-safe patterns.
    Returns:
      - sorted list of all unique matched canonical skill names
      - mapping of category -> sorted list of matched skills in that category
    """
    if not text:
        return [], {}

    # Normalize multiple spaces/newlines while keeping original casing for case-sensitive tokens
    normalized = re.sub(r"\s+", " ", text)
    found_skills: List[str] = []
    by_category: Dict[str, List[str]] = {}

    for category, skills_map in _COMPILED_SKILL_PATTERNS.items():
        cat_matches: List[str] = []
        for skill_name, patterns in skills_map.items():
            if any(pattern.search(normalized) for pattern in patterns):
                found_skills.append(skill_name)
                cat_matches.append(skill_name)
        if cat_matches:
            by_category[category] = sorted(cat_matches)

    return sorted(set(found_skills)), by_category


def tokenize_for_nlp(text: str) -> List[str]:
    """
    Basic NLP tokenizer:
    1. Lowercase text.
    2. Extract alphanumeric / tech tokens (preserving tokens like c++, c#, node.js).
    3. Remove stopwords and single-character noise.
    """
    text_lower = text.lower()
    raw_tokens = re.findall(r"[a-z][a-z0-9+#.\-/]{1,}", text_lower)
    cleaned: List[str] = []

    for token in raw_tokens:
        token = token.strip(".-/")
        if len(token) < 2 or token in STOPWORDS or token.isdigit():
            continue
        cleaned.append(token)

    return cleaned


def _build_ngrams(tokens: List[str]) -> List[str]:
    """Combine unigrams and bigrams so multi-word terms contribute to similarity."""
    bigrams = [f"{tokens[i]} {tokens[i + 1]}" for i in range(len(tokens) - 1)]
    return tokens + bigrams


def compute_tfidf_cosine_similarity(resume_text: str, jd_text: str) -> float:
    """
    Calculate genuine TF-IDF Cosine Similarity (0 to 100%) between resume text
    and job description text using smoothed IDF weights.
    """
    resume_tokens = _build_ngrams(tokenize_for_nlp(resume_text))
    jd_tokens = _build_ngrams(tokenize_for_nlp(jd_text))

    if not resume_tokens or not jd_tokens:
        return 0.0

    docs = [resume_tokens, jd_tokens]
    num_docs = len(docs)
    vocab = set(resume_tokens) | set(jd_tokens)

    # Document frequency for each term across our 2 documents
    df: Dict[str, int] = {
        term: sum(1 for doc in docs if term in doc)
        for term in vocab
    }

    # Build TF-IDF vectors using smoothed IDF: log((1 + N) / (1 + df)) + 1
    vectors: List[Dict[str, float]] = []
    for doc in docs:
        counts = Counter(doc)
        total_terms = len(doc)
        vec: Dict[str, float] = {}
        for term, count in counts.items():
            tf = count / total_terms
            idf = math.log((1 + num_docs) / (1 + df[term])) + 1.0
            vec[term] = tf * idf
        vectors.append(vec)

    vec_a, vec_b = vectors
    dot_product = sum(vec_a.get(term, 0.0) * vec_b.get(term, 0.0) for term in vocab)
    norm_a = math.sqrt(sum(val * val for val in vec_a.values()))
    norm_b = math.sqrt(sum(val * val for val in vec_b.values()))

    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0

    cosine_sim = dot_product / (norm_a * norm_b)
    return round(min(max(cosine_sim * 100.0, 0.0), 100.0), 1)


def extract_top_keywords(text: str, limit: int = 12) -> List[str]:
    """Return the most frequent meaningful NLP keywords from a text."""
    tokens = tokenize_for_nlp(text)
    counts = Counter(tokens)
    return [word for word, _ in counts.most_common(limit)]


def detect_resume_sections(resume_text: str) -> Dict[str, bool]:
    """Check whether key standard resume sections and links are present."""
    lower = resume_text.lower()
    return {
        "Education": bool(re.search(r"\b(education|academic|university|college|b\.?tech|b\.?e|bachelor|master)\b", lower)),
        "Experience": bool(re.search(r"\b(experience|employment|internship|work history|intern)\b", lower)),
        "Projects": bool(re.search(r"\b(projects?|portfolio)\b", lower)),
        "Skills": bool(re.search(r"\b(skills?|technologies|tech stack|competencies)\b", lower)),
        "Certifications": bool(re.search(r"\b(certifications?|certificates?|achievements?|awards?)\b", lower)),
        "Links (GitHub/LinkedIn)": bool(re.search(r"(github\.com|linkedin\.com|mailto:|@)", lower)),
    }


def generate_suggestions(
    resume_text: str,
    word_count: int,
    matched_skills: List[str],
    missing_skills: List[str],
    jd_skills: List[str],
    sections: Dict[str, bool],
) -> List[Dict[str, str]]:
    """
    Produce honest, actionable improvement suggestions based directly on
    observed skill gaps, structure checks, and quantifiable metrics.
    """
    suggestions: List[Dict[str, str]] = []

    if missing_skills:
        top_missing = ", ".join(missing_skills[:5])
        extra_note = (
            f" (and {len(missing_skills) - 5} more)" if len(missing_skills) > 5 else ""
        )
        suggestions.append(
            {
                "title": "Address Missing Job Skills",
                "priority": "High",
                "detail": (
                    f"The job description mentions {top_missing}{extra_note}, which were not "
                    "detected in your resume. Only add skills you genuinely possess or have built projects with."
                ),
            }
        )
    elif jd_skills:
        suggestions.append(
            {
                "title": "Strong Keyword Coverage",
                "priority": "Good",
                "detail": (
                    f"You matched all {len(jd_skills)} recognized skills from this job description. "
                    "Focus next on demonstrating measurable impact in your bullet points."
                ),
            }
        )
    else:
        suggestions.append(
            {
                "title": "Include Role-Specific Keywords",
                "priority": "Info",
                "detail": (
                    "Very few predefined technical skills were detected in the job description. "
                    "Review the extracted top keywords and ensure relevant domain terms appear naturally in your resume."
                ),
            }
        )

    # Check for measurable/quantified achievements (%, numbers, multipliers)
    quantified_hits = re.findall(r"\b\d+(?:\.\d+)?%|\b\d+x\b|\b\d+\+", resume_text.lower())
    if len(quantified_hits) < 2:
        suggestions.append(
            {
                "title": "Quantify Your Impact",
                "priority": "Medium",
                "detail": (
                    "Few numeric metrics (like '20% faster' or '500+ users') were found. "
                    "Adding concrete numbers to project or internship bullets makes achievements more persuasive."
                ),
            }
        )

    # Check missing core sections
    missing_sections = [
        name for name in ("Projects", "Skills", "Education") if not sections.get(name, False)
    ]
    if missing_sections:
        suggestions.append(
            {
                "title": "Add Clear Section Headings",
                "priority": "Medium",
                "detail": (
                    f"Clear headings for {', '.join(missing_sections)} were not detected. "
                    "Standard section titles improve readability for both recruiters and text parsers."
                ),
            }
        )

    if not sections.get("Links (GitHub/LinkedIn)", False):
        suggestions.append(
            {
                "title": "Include Portfolio or Profile Links",
                "priority": "Low",
                "detail": (
                    "No GitHub, LinkedIn, or email reference was detected. Adding clickable links "
                    "helps hiring managers verify your projects quickly."
                ),
            }
        )

    # Length check
    if word_count < 160:
        suggestions.append(
            {
                "title": "Expand Technical Detail",
                "priority": "Medium",
                "detail": (
                    f"Your resume contains about {word_count} words, which is quite brief. "
                    "Consider elaborating on your project architecture, tools used, and outcomes."
                ),
            }
        )
    elif word_count > 1100:
        suggestions.append(
            {
                "title": "Tighten Resume Length",
                "priority": "Low",
                "detail": (
                    f"Your resume has about {word_count} words. For internships or early-career roles, "
                    "concise 1-page bullet points usually communicate stronger focus."
                ),
            }
        )

    if matched_skills and len(matched_skills) >= 3 and missing_skills:
        suggestions.append(
            {
                "title": "Highlight Matched Strengths Near the Top",
                "priority": "Low",
                "detail": (
                    f"Lead your Skills and Summary sections with verified matches such as "
                    f"{', '.join(matched_skills[:4])} so reviewers spot relevance immediately."
                ),
            }
        )

    return suggestions


def build_summary(
    match_percentage: float,
    text_similarity: float,
    matched_skills: List[str],
    missing_skills: List[str],
    jd_skills: List[str],
) -> str:
    """Generate a concise, factual summary from the observed comparison results."""
    if not jd_skills:
        return (
            f"No predefined technical skills were matched in the job description text. "
            f"Based on NLP TF-IDF text similarity, your resume shows a {text_similarity}% vocabulary overlap "
            "with the posting."
        )

    total = len(jd_skills)
    matched_count = len(matched_skills)
    missing_count = len(missing_skills)

    if match_percentage >= 75:
        tier = "Strong keyword alignment"
    elif match_percentage >= 45:
        tier = "Moderate keyword alignment"
    else:
        tier = "Early-stage keyword alignment"

    gap_phrase = (
        f"Key missing skills include {', '.join(missing_skills[:3])}."
        if missing_count > 0
        else "All detected skills from the job description were present in your resume."
    )

    return (
        f"{tier}: your resume matched {matched_count} of {total} detected job skills "
        f"({match_percentage}% skill match) with {text_similarity}% NLP TF-IDF text similarity. "
        f"{gap_phrase}"
    )


def analyze_resume(
    pdf_bytes: bytes,
    filename: str,
    job_description: str,
    job_title: str = "",
) -> Dict[str, Any]:
    """
    Full end-to-end resume analysis pipeline:
    1. Extract resume text from PDF bytes (never persisted on disk).
    2. Extract skills from both the resume and job description.
    3. Compute skill match percentage and NLP TF-IDF cosine similarity.
    4. Build category breakdown, section checks, suggestions, and summary.
    """
    cleaned_jd = (job_description or "").strip()
    if len(cleaned_jd) < 25:
        raise ValueError("Please enter a job description of at least 25 characters.")

    resume_text, page_count = extract_text_from_pdf(pdf_bytes)
    word_count = len(re.findall(r"\b\w+\b", resume_text))

    resume_skills, resume_by_cat = extract_skills(resume_text)
    jd_skills, jd_by_cat = extract_skills(cleaned_jd)

    resume_skill_set = set(resume_skills)
    jd_skill_set = set(jd_skills)

    matched_skills = sorted(resume_skill_set & jd_skill_set)
    missing_skills = sorted(jd_skill_set - resume_skill_set)
    extra_skills = sorted(resume_skill_set - jd_skill_set)

    # Calculate skill match percentage cleanly
    if jd_skills:
        match_percentage = round((len(matched_skills) / len(jd_skills)) * 100.0, 1)
    else:
        # Fallback when JD has no skills from our curated taxonomy:
        # compute keyword overlap on top extracted NLP keywords
        jd_top_kw = extract_top_keywords(cleaned_jd, limit=15)
        resume_tokens_set = set(tokenize_for_nlp(resume_text))
        kw_hits = [kw for kw in jd_top_kw if kw in resume_tokens_set]
        match_percentage = round((len(kw_hits) / len(jd_top_kw)) * 100.0, 1) if jd_top_kw else 0.0

    text_similarity = compute_tfidf_cosine_similarity(resume_text, cleaned_jd)

    # Category-level breakdown for dashboard bar charts
    category_breakdown: Dict[str, Dict[str, Any]] = {}
    for category, req_skills in jd_by_cat.items():
        cat_matched = [s for s in req_skills if s in resume_skill_set]
        cat_missing = [s for s in req_skills if s not in resume_skill_set]
        pct = round((len(cat_matched) / len(req_skills)) * 100.0, 1) if req_skills else 0.0
        category_breakdown[category] = {
            "required": len(req_skills),
            "matched_count": len(cat_matched),
            "matched": cat_matched,
            "missing": cat_missing,
            "percentage": pct,
        }

    sections = detect_resume_sections(resume_text)
    suggestions = generate_suggestions(
        resume_text=resume_text,
        word_count=word_count,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        jd_skills=jd_skills,
        sections=sections,
    )
    summary = build_summary(
        match_percentage=match_percentage,
        text_similarity=text_similarity,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        jd_skills=jd_skills,
    )

    # Infer a clean job title if user left it blank
    resolved_title = (job_title or "").strip()
    if not resolved_title:
        first_line = cleaned_jd.splitlines()[0].strip()
        resolved_title = (first_line[:55] + "...") if len(first_line) > 55 else first_line
        if not resolved_title:
            resolved_title = "Target Role Analysis"

    jd_preview = (cleaned_jd[:140] + "...") if len(cleaned_jd) > 140 else cleaned_jd
    resume_excerpt = (resume_text[:700] + "...") if len(resume_text) > 700 else resume_text

    return {
        "filename": filename,
        "job_title": resolved_title,
        "job_description_preview": jd_preview,
        "page_count": page_count,
        "resume_word_count": word_count,
        "resume_excerpt": resume_excerpt,
        "match_percentage": match_percentage,
        "text_similarity": text_similarity,
        "total_jd_skills": len(jd_skills),
        "total_resume_skills": len(resume_skills),
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "extra_skills": extra_skills,
        "jd_skills": jd_skills,
        "resume_skills_by_category": resume_by_cat,
        "category_breakdown": category_breakdown,
        "jd_top_keywords": extract_top_keywords(cleaned_jd, limit=10),
        "sections_detected": sections,
        "suggestions": suggestions,
        "summary": summary,
        "disclaimer": (
            "This score reflects automated keyword matching and basic TF-IDF text similarity. "
            "It is designed for educational self-review and is not an official commercial ATS score."
        ),
    }
