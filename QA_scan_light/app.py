from __future__ import annotations

import io
import re
import sqlite3
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


DB_PATH = Path("qa_scan_light.db")
DEFAULT_SCAN_VERSION = "QA Scan Light v2"
BRAND_NAME = "spriteCloud"
PRODUCT_NAME = "QA Health Check"
BRAND_PRIMARY = "#0f4c81"
BRAND_SECONDARY = "#1768ac"
BRAND_ACCENT = "#ff7a45"
BRAND_DARK = "#0b2740"
BRAND_SOFT = "#eaf3fb"
MIN_NOTE_LENGTH = 20
COMMENT_THEME_STOPWORDS = {
    "about", "after", "again", "against", "almost", "along", "already", "also", "although", "always",
    "among", "because", "before", "being", "between", "could", "current", "describe", "during", "every",
    "explain", "fits", "from", "have", "having", "into", "just", "more", "most", "much", "only", "other",
    "over", "same", "should", "since", "some", "still", "such", "than", "that", "their", "there", "these",
    "they", "this", "those", "through", "under", "until", "very", "what", "when", "where", "which", "while",
    "with", "would", "your", "team", "process", "quality", "testing", "test", "score", "note", "current",
    "situation", "example", "why", "fits", "used", "using", "well", "good", "need", "needs", "many", "often",
    "high", "low", "medium", "basic", "strong", "work", "works", "working", "therefore", "within", "across",
    "into", "around", "theyre", "dont", "cant", "isnt", "arent", "were", "been", "does", "doesnt", "were",
}


CATEGORY_QUESTIONS = {
    "Way of Working": [
        "How is knowledge shared within the team?",
        "Who feels responsible for product quality?",
        "How is your team composed in terms of roles and capacity?",
        "At what point in the process is testing first considered?",
        "Which activities do you carry out to safeguard quality?",
        "Until which phase in the process does quality remain a focus area?",
        "How do you introduce new tools within the team?",
        "Are there initiatives outside the team to share knowledge or align on standards?",
        "Does the team feel involved in what happens in production?",
        "Can you describe the development process, including the different phases?",
    ],
    "Test Strategy": [
        "Do you work according to a central test strategy within the organisation?",
        "How is it decided whether a new tool may be used within the team?",
        "Is the test approach aligned with stakeholders?",
        "Are tests based on risks?",
        "Is there a documented test strategy available?",
        "Who is responsible for following the test strategy?",
        "Are there clear release requirements or conditions?",
        "Is the test strategy reviewed and updated regularly?",
        "Is the test approach the same for every application or adjusted by context?",
        "Is the test approach determined using a risk analysis?",
        "Are production incidents used to improve testing?",
        "Are test agreements part of the Definition of Done?",
        "Is the release process clearly documented within the team?",
        "Are Three Amigos sessions held?",
        "Are measurable KPIs used to monitor quality?",
        "Who performs the operational activities?",
    ],
    "Incidents, Monitoring and Alerting": [
        "Does the team receive automatic notifications when something goes wrong in production?",
        "How is the impact of an incident determined?",
        "Are incidents recorded and tracked?",
        "Which monitoring is set up in your environment?",
        "How does the process work when an incident occurs?",
        "Which tools do you use for monitoring?",
        "Are incidents analysed for root cause?",
        "Is there a system in place for incident management?",
        "Are incidents classified by type or severity?",
        "How often do incidents occur on average within your team?",
        "Who is responsible for operational activities?",
        "What information is recorded for an incident?",
        "Is monitoring data actively reviewed and used?",
        "How are incidents reported within and outside the team?",
        "Are there guidelines or requirements around incident management?",
        "Is it possible to contact the reporter of an incident?",
        "Is the available incident information sufficient to act effectively?",
        "Does the same type of incident recur?",
        "When and how are incident notifications received?",
        "Are there communities or guilds for sharing knowledge around quality and incidents?",
    ],
    "User Stories": [
        "How do you determine when a user story is completed?",
        "Who is involved in writing user stories?",
        "Are user stories reviewed before they are picked up?",
        "How are test cases created from user stories?",
        "How are test cases translated into automated tests?",
        "Is there a Definition of Done and a Definition of Ready?",
        "Are user stories always releasable?",
        "Who are the stakeholders of your product?",
        "How do you determine how much work fits into a sprint?",
        "Are user stories validated against the DoD?",
        "How often is a sprint completed successfully?",
        "Is there an evaluation when a sprint goal is not met?",
        "How do you ensure test cases are written at the right level?",
        "How is a user story structured?",
    ],
    "Test Automation": [
        "Which types of tests do you use within the development process and what is their purpose?",
        "How do you decide which test type should be used?",
        "How are your tests distributed across the different test levels?",
        "Which tests are automated and which tools do you use?",
        "When are automated tests executed?",
        "How long do your automated test runs take on average?",
        "How stable are your automated tests?",
        "Are manual tests still being performed and why?",
        "Do you use exploratory testing?",
        "Do you use mocks, stubs or other forms of fakes?",
        "Is static code analysis performed?",
    ],
    "CI/CD": [
        "How and when are tests executed within your process?",
        "What does your release approach look like?",
        "Are there manual steps in your delivery process?",
        "Is quality enforced within the pipeline?",
        "Can one person independently release something to production?",
        "Are cloud principles or high availability used?",
        "How is version control organised within your team?",
        "Who manages the pipelines?",
        "How often do you deploy to non-production environments?",
        "How often do you deploy to production?",
    ],
    "Test Reporting": [
        "How are test results recorded and stored?",
        "How long do test reports remain available?",
        "Are trends in test results reviewed?",
        "Are test results linked to user stories?",
        "Are test reports evaluated?",
        "Are reports aligned with stakeholders?",
        "Are production incidents compared with test results?",
        "Do reports need to comply with specific guidelines?",
        "When a test fails, is it immediately clear what went wrong?",
        "Does the team feel supported by the organisation to deliver quality?",
    ],
    "Infrastructure & Tools": [
        "Are there agreements or standards for tooling?",
        "How is test data managed within the team?",
        "How flexible and scalable is the test infrastructure?",
        "Are automated tests integrated into the pipeline?",
        "How are end-to-end tests organised across teams?",
        "Are you satisfied with the performance of the test environments?",
        "Is there sufficient visibility into what happens in the test environments?",
    ],
    "AI & Quality": [
        "Is AI used within the team to support development or testing?",
        "How is AI used within the test process?",
        "Is AI used to generate or improve test cases or test scripts?",
        "Is AI used when analysing test results or incidents?",
        "Is there knowledge and awareness within the team about how AI can be used effectively?",
        "Are there agreements or guidelines for the use of AI within the team?",
        "Is AI used to automate repetitive tasks?",
        "Is AI used to support code quality?",
        "Is AI used to improve risk assessment or test prioritisation?",
        "Is the use of AI within the team evaluated and improved?",
    ],
}


QUESTION_BANK: list[dict[str, Any]] = []
QUESTION_LOOKUP: dict[int, dict[str, Any]] = {}

for question_id, (category, question) in enumerate(
    (
        (category_name, question_text)
        for category_name, question_list in CATEGORY_QUESTIONS.items()
        for question_text in question_list
    ),
    start=1,
):
    item = {"id": question_id, "category": category, "text": question}
    QUESTION_BANK.append(item)
    QUESTION_LOOKUP[question_id] = item

CATEGORY_ORDER = list(CATEGORY_QUESTIONS.keys())
TOTAL_QUESTIONS = len(QUESTION_BANK)

CATEGORY_ALIASES = {
    "Way of Working": "Way of Working",
    "Test Strategie": "Test Strategy",
    "Incidenten, Monitoring en Alerting": "Incidents, Monitoring and Alerting",
    "User Stories": "User Stories",
    "Test Automation": "Test Automation",
    "CI/CD": "CI/CD",
    "Test Rapportage": "Test Reporting",
    "Infrastructuur & Tools": "Infrastructure & Tools",
    "AI & Quality": "AI & Quality",
    "Test Strategy": "Test Strategy",
    "Incidents, Monitoring and Alerting": "Incidents, Monitoring and Alerting",
    "Test Reporting": "Test Reporting",
    "Infrastructure & Tools": "Infrastructure & Tools",
}


CATEGORY_ACTION_RULES = {
    "Way of Working": [
        {"title": "Make knowledge sharing structural", "question_ids": [1, 7, 8], "action": "Schedule recurring knowledge-sharing sessions, centralise working agreements, and make replaceability an explicit team goal."},
        {"title": "Bring quality earlier into the process", "question_ids": [4, 5, 6], "action": "Move quality activities into refinement and design, and keep them active through production and monitoring."},
        {"title": "Make ownership visible", "question_ids": [2, 3, 9, 10], "action": "Make quality and production behaviour a team responsibility with clear roles and recurring feedback loops."},
    ],
    "Test Strategy": [
        {"title": "Use risk analysis as the baseline", "question_ids": [14, 20, 21], "action": "Run a lightweight risk analysis and use it to drive test depth, regression scope, and release decisions."},
        {"title": "Document the strategy in a compact way", "question_ids": [15, 18, 19], "action": "Describe the test approach per application, review it regularly, and adapt it based on context and lessons learned."},
        {"title": "Anchor quality in release criteria", "question_ids": [13, 16, 17, 22, 23, 24, 25, 26], "action": "Make stakeholder alignment, DoD, release criteria, and quality metrics part of the standard operating model."},
    ],
    "Incidents, Monitoring and Alerting": [
        {"title": "Improve early signal detection", "question_ids": [27, 30, 32, 39, 45], "action": "Set up monitoring and automated alerts for the most critical production flows so deviations are visible quickly."},
        {"title": "Standardise incident management", "question_ids": [28, 29, 31, 34, 35, 37, 40, 41, 43], "action": "Use a defined incident process for registration, classification, ownership, and reporting."},
        {"title": "Learn systematically from incidents", "question_ids": [33, 36, 38, 42, 44, 46], "action": "Use root cause analysis, monitoring data, and recurring patterns as structured input for improvements."},
    ],
    "User Stories": [
        {"title": "Make DoR and DoD leading", "question_ids": [47, 52, 56], "action": "Use the Definition of Ready and Definition of Done actively when starting, building, and completing stories."},
        {"title": "Strengthen cross-role refinement", "question_ids": [48, 49, 50, 59], "action": "Involve business, development, and test early around stories, acceptance criteria, and tests."},
        {"title": "Work towards releasable stories", "question_ids": [51, 53, 54, 55, 57, 58, 60], "action": "Keep stories small, testable, and releasable, and use sprint learnings to plan more realistically."},
    ],
    "Test Automation": [
        {"title": "Map your test pyramid", "question_ids": [61, 62, 63], "action": "Make the distribution across unit, integration, and end-to-end tests visible and determine where automation adds the most value."},
        {"title": "Start with regression tests in the pipeline", "question_ids": [64, 65], "action": "Automate stable high-value regression scenarios first and run them by default in build and deployment pipelines."},
        {"title": "Fix unstable checks first", "question_ids": [66, 67, 68, 69, 70, 71], "action": "Reduce dependence on manual or flaky checks through better test data, mocks, and root cause analysis."},
    ],
    "CI/CD": [
        {"title": "Add quality gates", "question_ids": [72, 75], "action": "Run tests, coverage, and other quality checks automatically in every build or deployment."},
        {"title": "Reduce manual release work", "question_ids": [73, 74, 79, 80, 81], "action": "Automate release and deployment steps and ship more frequently in smaller, easier-to-control batches."},
        {"title": "Make the team own delivery", "question_ids": [76, 77, 78], "action": "Place release approach, four-eyes control, cloud choices, and version control explicitly within team ownership."},
    ],
    "Test Reporting": [
        {"title": "Make results historically visible", "question_ids": [82, 83, 84], "action": "Store test results automatically and make trends visible across multiple runs, releases, and sprints."},
        {"title": "Connect reporting to decisions", "question_ids": [85, 86, 87, 88], "action": "Connect reports to user stories, stakeholders, and incidents so they are actively used."},
        {"title": "Make reports directly actionable", "question_ids": [89, 90, 91], "action": "Ensure failures are easy to interpret, guidelines are clear, and teams feel supported to take quality seriously."},
    ],
    "Infrastructure & Tools": [
        {"title": "Standardise tooling and test data", "question_ids": [92, 93, 95], "action": "Document tooling and test data agreements and ensure the team can steer the most important test capabilities directly."},
        {"title": "Make testing pipeline-first", "question_ids": [94, 96], "action": "Integrate automated tests fully into the pipeline and align end-to-end coverage better across team boundaries."},
        {"title": "Improve environment quality", "question_ids": [94, 97, 98], "action": "Make test environments scalable, fast, and observable so diagnosis and feedback become much faster."},
    ],
    "AI & Quality": [
        {"title": "Start with concrete AI use cases", "question_ids": [99, 100, 101], "action": "Use AI first on tangible capabilities such as test generation, test script improvement, and test result analysis."},
        {"title": "Use AI for daily quality gains", "question_ids": [102, 105, 106], "action": "Apply AI to repetitive work, code quality, and faster analysis so the team experiences direct value."},
        {"title": "Make AI a conscious team practice", "question_ids": [103, 104, 107, 108], "action": "Set agreements for safe AI usage, share knowledge across the team, and evaluate where AI adds real value."},
    ],
}


APP_STYLE = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=Space+Grotesk:wght@500;700&display=swap');
    :root {
        --brand-primary: #0f4c81;
        --brand-secondary: #1768ac;
        --brand-accent: #ff7a45;
        --brand-dark: #0b2740;
        --brand-soft: #eaf3fb;
        --brand-border: rgba(15, 76, 129, 0.12);
        --brand-shadow: 0 16px 38px rgba(8, 29, 46, 0.08);
    }
    .stApp {
        background:
            radial-gradient(circle at top right, rgba(23, 104, 172, 0.18), transparent 28%),
            radial-gradient(circle at bottom left, rgba(255, 122, 69, 0.12), transparent 22%),
            linear-gradient(180deg, #f8fbfe 0%, #eef4f9 100%);
        font-family: 'Manrope', sans-serif;
        color: var(--brand-dark);
    }
    h1, h2, h3, h4 {
        font-family: 'Space Grotesk', 'Manrope', sans-serif;
        letter-spacing: -0.02em;
        color: var(--brand-dark);
    }
    p, label, span, div {
        color: var(--brand-dark);
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, rgba(11, 39, 64, 0.98), rgba(15, 76, 129, 0.96));
        color: white;
        border-right: 1px solid rgba(255, 255, 255, 0.08);
    }
    [data-testid="stSidebar"] * {
        color: rgba(255, 255, 255, 0.94) !important;
    }
    [data-testid="stSidebar"] .stRadio label,
    [data-testid="stSidebar"] .stMarkdown p,
    [data-testid="stSidebar"] .stCaption,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] span,
    [data-testid="stSidebar"] div {
        color: rgba(255, 255, 255, 0.92) !important;
    }
    [data-testid="stSidebar"] .stRadio label p,
    [data-testid="stSidebar"] [role="radiogroup"] label p,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stSidebar"] [data-baseweb="radio"] label,
    [data-testid="stSidebar"] [data-baseweb="radio"] label span,
    [data-testid="stSidebar"] [data-baseweb="radio"] div {
        color: rgba(255, 255, 255, 0.94) !important;
    }
    [data-testid="stSidebar"] .stRadio,
    [data-testid="stSidebar"] .stRadio *,
    [data-testid="stSidebar"] [role="radiogroup"],
    [data-testid="stSidebar"] [role="radiogroup"] *,
    [data-testid="stSidebar"] [data-baseweb="radio"],
    [data-testid="stSidebar"] [data-baseweb="radio"] * {
        color: rgba(255, 255, 255, 0.94) !important;
    }
    [data-testid="stSidebar"] .stRadio [aria-checked="true"] p {
        color: #ffffff !important;
        font-weight: 700;
    }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] *,
    [data-testid="stSidebar"] .stRadio label,
    [data-testid="stSidebar"] .stRadio label *,
    [data-testid="stSidebar"] .stRadio p,
    [data-testid="stSidebar"] .stRadio span {
        color: rgba(255, 255, 255, 0.95) !important;
    }
    [data-testid="stSidebar"] .stRadio label:hover p,
    [data-testid="stSidebar"] .stRadio label:hover span,
    [data-testid="stSidebar"] [role="radiogroup"] label:hover p,
    [data-testid="stSidebar"] [role="radiogroup"] label:hover span {
        color: #ffffff !important;
    }
    .sidebar-brand {
        background:
            radial-gradient(circle at top right, rgba(255, 255, 255, 0.08), transparent 28%),
            linear-gradient(180deg, rgba(255, 255, 255, 0.08), rgba(255, 255, 255, 0.04));
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: 24px;
        padding: 1.05rem;
        margin-bottom: 1rem;
        backdrop-filter: blur(12px);
        box-shadow: 0 18px 36px rgba(0, 0, 0, 0.16);
    }
    .sidebar-brand-row {
        display: flex;
        align-items: center;
        gap: 0.85rem;
        margin-bottom: 0;
    }
    .sidebar-brand-title {
        font-family: 'Space Grotesk', sans-serif;
        font-size: 1.2rem;
        font-weight: 700;
        color: #ffffff !important;
    }
    .sidebar-brand-title span {
        color: var(--brand-accent) !important;
    }
    [data-testid="stSidebar"] .sidebar-brand-title,
    [data-testid="stSidebar"] .sidebar-brand-title * {
        color: #ffffff !important;
    }
    [data-testid="stSidebar"] .sidebar-brand-title span {
        color: var(--brand-accent) !important;
    }
    .brand-badge {
        width: 46px;
        height: 46px;
        border-radius: 16px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-family: 'Space Grotesk', sans-serif;
        font-weight: 800;
        letter-spacing: -0.05em;
        font-size: 1.15rem;
        color: white !important;
        background:
            radial-gradient(circle at 30% 28%, rgba(255,255,255,0.32), transparent 24%),
            linear-gradient(135deg, #ff8d62 0%, #ff7a45 34%, #1768ac 100%);
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.25),
            0 18px 28px rgba(15, 76, 129, 0.22);
    }
    .brand-badge-sm {
        width: 40px;
        height: 40px;
        border-radius: 14px;
        font-size: 1rem;
    }
    .brand-badge-lg {
        width: 52px;
        height: 52px;
        border-radius: 18px;
        font-size: 1.2rem;
    }
    .brand-hero {
        position: relative;
        overflow: hidden;
        border-radius: 32px;
        padding: 1.8rem 1.9rem;
        margin-bottom: 1.4rem;
        background:
            radial-gradient(circle at top right, rgba(255,255,255,0.12), transparent 22%),
            radial-gradient(circle at 16% 14%, rgba(255, 122, 69, 0.16), transparent 14%),
            linear-gradient(135deg, rgba(9, 27, 45, 0.99), rgba(15, 76, 129, 0.98) 55%, rgba(23, 104, 172, 0.94) 100%);
        box-shadow: 0 28px 54px rgba(9, 31, 50, 0.17);
        color: white;
    }
    .brand-hero::after {
        content: "";
        position: absolute;
        inset: auto -40px -48px auto;
        width: 180px;
        height: 180px;
        border-radius: 999px;
        background: rgba(255, 122, 69, 0.12);
        filter: blur(2px);
    }
    .brand-topline {
        display: inline-flex;
        align-items: center;
        gap: 0.55rem;
        margin-bottom: 1rem;
        color: rgba(255,255,255,0.8);
        font-size: 0.85rem;
        text-transform: uppercase;
        letter-spacing: 0.12em;
    }
    .brand-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: var(--brand-accent);
        box-shadow: 0 0 0 6px rgba(255, 122, 69, 0.14);
    }
    .brand-hero-grid {
        display: grid;
        grid-template-columns: 1.7fr 1fr;
        gap: 1rem;
        align-items: stretch;
    }
    .brand-logo-line {
        display: flex;
        align-items: center;
        gap: 0.9rem;
        margin-bottom: 0.85rem;
    }
    .brand-wordmark {
        font-family: 'Space Grotesk', sans-serif;
        font-size: 1.35rem;
        font-weight: 700;
        color: #ffffff !important;
    }
    .brand-wordmark span {
        color: var(--brand-accent) !important;
    }
    .brand-hero h1 {
        color: #ffffff !important;
        font-size: 2.35rem;
        line-height: 1.05;
        margin: 0 0 0.7rem 0;
        max-width: 11ch;
        text-shadow: 0 10px 24px rgba(0, 0, 0, 0.14);
    }
    .brand-hero h1,
    .brand-hero h1 * {
        color: #ffffff !important;
    }
    .brand-hero h1 .accent {
        color: var(--brand-accent) !important;
    }
    .brand-hero p {
        margin: 0;
        color: rgba(255,255,255,0.92) !important;
        max-width: 60ch;
        line-height: 1.6;
        font-size: 1.02rem;
    }
    .brand-hero .brand-topline,
    .brand-hero .brand-topline *,
    .brand-hero .brand-wordmark,
    .brand-hero .brand-wordmark *,
    .brand-hero p,
    .brand-hero p * {
        color: rgba(255,255,255,0.92) !important;
    }
    .brand-hero .brand-wordmark span,
    .brand-hero h1 .accent {
        color: var(--brand-accent) !important;
    }
    .brand-chip-row {
        display: inline-flex;
        flex-wrap: wrap;
        gap: 0.65rem;
        margin-top: 1.05rem;
    }
    .brand-chip {
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        border-radius: 999px;
        padding: 0.7rem 0.95rem;
        font-size: 0.89rem;
        font-weight: 700;
        background: rgba(255,255,255,0.08);
        color: white !important;
        border: 1px solid rgba(255,255,255,0.14);
    }
    .brand-mini-stats {
        display: grid;
        grid-template-columns: 1fr;
        gap: 0.8rem;
    }
    .brand-stat-card {
        border-radius: 22px;
        padding: 1rem 1rem 0.95rem;
        background:
            linear-gradient(180deg, rgba(255, 255, 255, 0.12), rgba(255, 255, 255, 0.08));
        border: 1px solid rgba(255, 255, 255, 0.14);
        backdrop-filter: blur(12px);
    }
    .brand-stat-number {
        font-family: 'Space Grotesk', sans-serif;
        font-size: 1.7rem;
        font-weight: 700;
        color: white;
        margin: 0;
    }
    .brand-stat-label {
        margin: 0.2rem 0 0 0;
        font-size: 0.92rem;
        color: rgba(255,255,255,0.78);
    }
    .hero-card, .insight-card, .category-card {
        background: rgba(255, 255, 255, 0.94);
        border: 1px solid var(--brand-border);
        border-radius: 24px;
        padding: 1.05rem 1.15rem;
        box-shadow: var(--brand-shadow);
    }
    .hero-card {
        background:
            linear-gradient(135deg, rgba(11, 39, 64, 0.98), rgba(15, 76, 129, 0.95) 65%, rgba(23, 104, 172, 0.92));
        color: white;
        margin-bottom: 1rem;
        border: none;
    }
    .hero-card h2, .hero-card p {
        color: white !important;
    }
    .insight-card, .category-card {
        position: relative;
        overflow: hidden;
    }
    .insight-card::before, .category-card::before {
        content: "";
        position: absolute;
        inset: 0 auto 0 0;
        width: 5px;
        background: linear-gradient(180deg, var(--brand-accent), var(--brand-secondary));
    }
    .scan-intro {
        background:
            radial-gradient(circle at top right, rgba(255, 122, 69, 0.12), transparent 24%),
            linear-gradient(180deg, rgba(255,255,255,0.95), rgba(255,255,255,0.9));
        border: 1px solid var(--brand-border);
        border-radius: 28px;
        padding: 1.2rem 1.2rem 1.05rem;
        margin-bottom: 1rem;
        box-shadow: var(--brand-shadow);
    }
    .scan-intro h3 {
        margin: 0 0 0.35rem 0;
        font-size: 1.35rem;
    }
    .scan-intro p {
        margin: 0;
        color: #567087;
    }
    .scan-intro-grid {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 0.85rem;
        margin-top: 1rem;
    }
    .scan-intro-stat {
        border-radius: 20px;
        padding: 0.95rem 1rem;
        background: linear-gradient(180deg, #f5f9fd, #edf4fb);
        border: 1px solid rgba(15, 76, 129, 0.08);
    }
    .scan-intro-stat strong {
        display: block;
        color: var(--brand-dark);
        font-size: 1.2rem;
        font-family: 'Space Grotesk', sans-serif;
    }
    .scan-intro-stat span {
        color: #60788d;
        font-size: 0.92rem;
    }
    .sticky-progress {
        position: sticky;
        top: 1rem;
        z-index: 30;
        margin: 0.35rem 0 1rem 0;
        padding: 1rem 1rem 0.8rem;
        border-radius: 24px;
        background: rgba(255, 255, 255, 0.92);
        border: 1px solid rgba(15, 76, 129, 0.12);
        box-shadow: 0 16px 34px rgba(10, 29, 47, 0.1);
        backdrop-filter: blur(12px);
    }
    .sticky-progress h4,
    .sticky-progress p,
    .sticky-progress div,
    .sticky-progress span {
        color: var(--brand-dark) !important;
    }
    .question-shell {
        margin: 0.6rem 0 1rem 0;
        padding: 1.05rem 1.05rem 0.4rem;
        border-radius: 24px;
        background:
            linear-gradient(180deg, rgba(255,255,255,0.98), rgba(247,250,253,0.96));
        border: 1px solid rgba(15, 76, 129, 0.1);
        box-shadow: 0 12px 24px rgba(9, 31, 50, 0.05);
    }
    .question-meta {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        margin-bottom: 0.55rem;
    }
    .question-number {
        min-width: 36px;
        height: 36px;
        border-radius: 12px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        background: linear-gradient(135deg, rgba(255, 122, 69, 0.14), rgba(23, 104, 172, 0.12));
        color: var(--brand-primary) !important;
        font-weight: 800;
        font-family: 'Space Grotesk', sans-serif;
    }
    .question-category {
        display: inline-flex;
        align-items: center;
        border-radius: 999px;
        padding: 0.28rem 0.65rem;
        background: #eef5fb;
        color: var(--brand-secondary) !important;
        font-size: 0.78rem;
        font-weight: 800;
        letter-spacing: 0.04em;
        text-transform: uppercase;
    }
    .question-title {
        font-size: 1.06rem;
        font-weight: 800;
        line-height: 1.45;
        color: var(--brand-dark) !important;
        margin: 0 0 0.8rem 0;
    }
    .score-guide {
        border-radius: 18px;
        padding: 0.8rem 0.9rem;
        background: linear-gradient(180deg, #0f4c81, #1768ac);
        color: white !important;
        margin-bottom: 0.7rem;
    }
    .score-guide strong, .score-guide span, .score-guide div, .score-guide p {
        color: white !important;
    }
    .score-guide strong {
        display: block;
        font-size: 0.9rem;
        margin-bottom: 0.3rem;
        letter-spacing: 0.04em;
        text-transform: uppercase;
    }
    .score-guide p {
        margin: 0.18rem 0;
        font-size: 0.88rem;
        opacity: 0.94;
    }
    .section-label {
        color: var(--brand-secondary);
        font-size: 0.82rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin-bottom: 0.35rem;
        font-weight: 800;
    }
    .metric-big {
        font-size: 2rem;
        font-weight: 700;
        color: var(--brand-dark);
        margin: 0;
    }
    .metric-sub {
        color: #5d7286;
        margin-top: 0.25rem;
    }
    .pill {
        display: inline-block;
        padding: 0.2rem 0.55rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
        margin-top: 0.45rem;
    }
    .pill-low { color: #8a1c12; background: #fde8e5; }
    .pill-mid { color: #805b00; background: #fff3d6; }
    .pill-high { color: #155b2c; background: #e2f4e7; }
    .stButton button, .stDownloadButton button, .stFormSubmitButton button {
        border-radius: 999px !important;
        border: none !important;
        background: linear-gradient(135deg, var(--brand-accent), #ff9067) !important;
        color: white !important;
        font-weight: 800 !important;
        box-shadow: 0 14px 26px rgba(255, 122, 69, 0.2);
        padding: 0.65rem 1.15rem !important;
    }
    [data-testid="stSidebar"] .stButton button {
        width: 100%;
        justify-content: flex-start;
        background: rgba(255, 255, 255, 0.08) !important;
        color: rgba(255, 255, 255, 0.96) !important;
        border: 1px solid rgba(255, 255, 255, 0.12) !important;
        box-shadow: none !important;
    }
    [data-testid="stSidebar"] .stButton button[kind="primary"] {
        background: linear-gradient(135deg, var(--brand-accent), #ff9067) !important;
        color: #ffffff !important;
        border: none !important;
        box-shadow: 0 14px 24px rgba(255, 122, 69, 0.18) !important;
    }
    .stTextInput input, .stDateInput input, .stSelectbox div[data-baseweb="select"] > div,
    .stTextArea textarea {
        border-radius: 16px !important;
        border-color: rgba(15, 76, 129, 0.14) !important;
        color: var(--brand-dark) !important;
        background: rgba(255, 255, 255, 0.96) !important;
    }
    .stTextInput label, .stDateInput label, .stRadio label, .stMarkdown, .stCaption {
        color: var(--brand-dark) !important;
    }
    .stRadio [role="radiogroup"] label p,
    .stTextInput label p,
    .stCaption p {
        color: var(--brand-dark) !important;
    }
    .stExpander {
        border: 1px solid rgba(15, 76, 129, 0.1) !important;
        border-radius: 24px !important;
        background: rgba(255, 255, 255, 0.9) !important;
        box-shadow: 0 12px 26px rgba(10, 29, 47, 0.05);
    }
    .stExpander details summary,
    .stExpander details summary p,
    .stExpander details summary span,
    .stExpander details summary svg,
    [data-testid="stExpander"] details summary,
    [data-testid="stExpander"] details summary p,
    [data-testid="stExpander"] details summary span,
    [data-testid="stExpander"] details summary svg {
        color: #173f67 !important;
        fill: #173f67 !important;
        stroke: #173f67 !important;
    }
    .stExpander details summary:hover,
    .stExpander details summary:hover p,
    .stExpander details summary:hover span,
    [data-testid="stExpander"] details summary:hover,
    [data-testid="stExpander"] details summary:hover p,
    [data-testid="stExpander"] details summary:hover span {
        color: #ffffff !important;
    }
    .stAlert {
        border-radius: 18px !important;
        border: 1px solid rgba(255, 122, 69, 0.14) !important;
    }
    [data-testid="metric-container"] {
        background: rgba(255, 255, 255, 0.9);
        border: 1px solid var(--brand-border);
        border-radius: 20px;
        padding: 1rem 1rem 0.9rem;
        box-shadow: var(--brand-shadow);
    }
    @media (max-width: 900px) {
        .brand-hero-grid {
            grid-template-columns: 1fr;
        }
        .brand-hero h1 {
            font-size: 1.9rem;
        }
        .scan-intro-grid {
            grid-template-columns: 1fr;
        }
    }
</style>
"""


def pill_class(label: str) -> str:
    if label == "Low maturity":
        return "pill pill-low"
    if label == "Medium maturity":
        return "pill pill-mid"
    return "pill pill-high"


def brand_badge_html(size: str = "lg") -> str:
    size_class = "brand-badge-lg" if size == "lg" else "brand-badge-sm"
    return f'<div class="brand-badge {size_class}">sc</div>'


def render_brand_header() -> None:
    st.markdown(
        f"""
        <div class="brand-hero">
            <div class="brand-topline">
                <span class="brand-dot"></span>
                QA Health Check
            </div>
            <div class="brand-hero-grid">
                <div>
                    <div class="brand-logo-line">
                        {brand_badge_html("lg")}
                        <div class="brand-wordmark">QA <span>Health Check</span></div>
                    </div>
                    <h1>Test your software, not your <span class="accent">reputation.</span></h1>
                    <p>
                        QA Scan Light for maturity assessments, team sessions,
                        mini reports, and sharp improvement advice that feels
                        immediately executive-ready.
                    </p>
                    <div class="brand-chip-row">
                        <span class="brand-chip">Maturity insights</span>
                        <span class="brand-chip">Executive-ready reporting</span>
                        <span class="brand-chip">Team alignment visibility</span>
                    </div>
                </div>
                <div class="brand-mini-stats">
                    <div class="brand-stat-card">
                        <p class="brand-stat-number">{TOTAL_QUESTIONS}</p>
                        <p class="brand-stat-label">questions across 9 QA categories</p>
                    </div>
                    <div class="brand-stat-card">
                        <p class="brand-stat-number">PDF</p>
                        <p class="brand-stat-label">reports downloadable immediately after analysis</p>
                    </div>
                    <div class="brand-stat-card">
                        <p class="brand-stat-number">Multi-team</p>
                        <p class="brand-stat-label">multiple submissions within one scan session</p>
                    </div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scan_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_name TEXT NOT NULL,
                team_name TEXT NOT NULL,
                session_name TEXT NOT NULL,
                session_date TEXT NOT NULL,
                scan_version TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                team_name TEXT NOT NULL,
                participant_name TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS answers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                submission_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                question TEXT NOT NULL,
                score INTEGER NOT NULL,
                note TEXT,
                FOREIGN KEY(submission_id) REFERENCES submissions(id)
            )
            """
        )
        ensure_column(conn, "submissions", "session_id INTEGER REFERENCES scan_sessions(id)")
        ensure_column(conn, "answers", "question_id INTEGER")
        migrate_legacy_submissions(conn)
        backfill_question_ids(conn)
        conn.commit()


def ensure_column(conn: sqlite3.Connection, table_name: str, column_def: str) -> None:
    column_name = column_def.split()[0]
    existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table_name})")}
    if column_name not in existing:
        conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_def}")


def migrate_legacy_submissions(conn: sqlite3.Connection) -> None:
    legacy_rows = conn.execute(
        """
        SELECT id, team_name, created_at
        FROM submissions
        WHERE session_id IS NULL
        ORDER BY id
        """
    ).fetchall()
    for submission_id, team_name, created_at in legacy_rows:
        session_date = created_at[:10] if created_at else date.today().isoformat()
        cur = conn.execute(
            """
            INSERT INTO scan_sessions (
                client_name, team_name, session_name, session_date, scan_version, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("Unknown client", team_name, f"Legacy import #{submission_id}", session_date, "QA Scan Light legacy", created_at),
        )
        conn.execute("UPDATE submissions SET session_id = ? WHERE id = ?", (cur.lastrowid, submission_id))


def backfill_question_ids(conn: sqlite3.Connection) -> None:
    submission_ids = [row[0] for row in conn.execute("SELECT id FROM submissions ORDER BY id").fetchall()]
    for submission_id in submission_ids:
        answer_ids = conn.execute(
            "SELECT id FROM answers WHERE submission_id = ? ORDER BY id",
            (submission_id,),
        ).fetchall()
        for idx, (answer_id,) in enumerate(answer_ids, start=1):
            if idx > TOTAL_QUESTIONS:
                break
            conn.execute("UPDATE answers SET question_id = ? WHERE id = ?", (idx, answer_id))


def create_or_get_session(
    client_name: str,
    team_name: str,
    session_name: str,
    session_date: date,
    scan_version: str,
) -> int:
    with sqlite3.connect(DB_PATH) as conn:
        existing = conn.execute(
            """
            SELECT id
            FROM scan_sessions
            WHERE client_name = ? AND team_name = ? AND session_name = ? AND session_date = ? AND scan_version = ?
            """,
            (client_name, team_name, session_name, session_date.isoformat(), scan_version),
        ).fetchone()
        if existing:
            return int(existing[0])

        cur = conn.execute(
            """
            INSERT INTO scan_sessions (
                client_name, team_name, session_name, session_date, scan_version, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (client_name, team_name, session_name, session_date.isoformat(), scan_version, datetime.now().isoformat(timespec="seconds")),
        )
        conn.commit()
        return int(cur.lastrowid)


def save_submission(session_id: int, participant_name: str, answers: list[dict[str, Any]]) -> int:
    with sqlite3.connect(DB_PATH) as conn:
        session = conn.execute("SELECT team_name FROM scan_sessions WHERE id = ?", (session_id,)).fetchone()
        if not session:
            raise ValueError("Invalid session selected.")

        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO submissions (team_name, participant_name, created_at, session_id)
            VALUES (?, ?, ?, ?)
            """,
            (session[0], participant_name, datetime.now().isoformat(timespec="seconds"), session_id),
        )
        submission_id = int(cur.lastrowid)
        cur.executemany(
            """
            INSERT INTO answers (submission_id, category, question, score, note, question_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (submission_id, answer["category"], answer["question"], answer["score"], answer.get("note", ""), answer["question_id"])
                for answer in answers
            ],
        )
        conn.commit()
    return submission_id


def load_sessions() -> pd.DataFrame:
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(
            """
            SELECT
                ss.id,
                ss.client_name,
                ss.team_name,
                ss.session_name,
                ss.session_date,
                ss.scan_version,
                ss.created_at,
                COUNT(DISTINCT s.id) AS submission_count,
                COUNT(DISTINCT s.participant_name) AS participant_count
            FROM scan_sessions ss
            LEFT JOIN submissions s ON s.session_id = ss.id
            GROUP BY ss.id
            ORDER BY ss.session_date DESC, ss.created_at DESC
            """,
            conn,
        )


def load_answers() -> pd.DataFrame:
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(
            """
            SELECT
                s.id AS submission_id,
                s.team_name,
                s.participant_name,
                s.created_at,
                s.session_id,
                ss.client_name,
                ss.team_name AS session_team_name,
                ss.session_name,
                ss.session_date,
                ss.scan_version,
                a.id AS answer_id,
                a.question_id,
                a.category,
                a.question,
                a.score,
                a.note
            FROM submissions s
            JOIN scan_sessions ss ON ss.id = s.session_id
            JOIN answers a ON a.submission_id = s.id
            ORDER BY ss.session_date DESC, s.created_at DESC, a.id ASC
            """,
            conn,
        )


def maturity_label(score: float) -> str:
    if score < 2.5:
        return "Low maturity"
    if score < 3.8:
        return "Medium maturity"
    return "High maturity"


def alignment_label(std: float | None, participant_count: int) -> str:
    if participant_count <= 1 or pd.isna(std):
        return "No team comparison"
    if std < 0.40:
        return "Strongly aligned"
    if std < 0.90:
        return "Some differences"
    return "Large differences"


def session_label(row: pd.Series) -> str:
    return (
        f"{row['session_date']} | {row['client_name']} / {row['team_name']} | "
        f"{row['session_name']} | {int(row['participant_count'])} participants"
    )


def selected_session_metadata(sessions_df: pd.DataFrame, selected_id: int) -> dict[str, Any]:
    row = sessions_df[sessions_df["id"] == selected_id].iloc[0]
    return {
        "client_name": row["client_name"],
        "team_name": row["team_name"],
        "session_name": row["session_name"],
        "session_date": row["session_date"],
        "scan_version": row["scan_version"],
        "participant_count": int(row["participant_count"]),
    }


def format_question(question_id_value: Any, stored_question: str) -> str:
    if pd.notna(question_id_value):
        lookup = QUESTION_LOOKUP.get(int(question_id_value))
        if lookup:
            return str(lookup["text"])
    return stored_question


def normalize_category(value: Any) -> Any:
    if pd.isna(value):
        return value
    return CATEGORY_ALIASES.get(str(value), value)


def normalize_note(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


def tokenize_comment(text: str) -> list[str]:
    tokens = re.findall(r"[A-Za-z][A-Za-z\-']{2,}", text.lower())
    return [token for token in tokens if token not in COMMENT_THEME_STOPWORDS]


def evidence_quality_label(coverage: float, average_length: float) -> str:
    if coverage >= 0.95 and average_length >= 55:
        return "Strong"
    if coverage >= 0.8 and average_length >= 35:
        return "Medium"
    return "Light"


def build_comment_insights(frame: pd.DataFrame) -> dict[str, dict[str, Any]]:
    insights: dict[str, dict[str, Any]] = {}
    for category in CATEGORY_ORDER:
        category_frame = frame[frame["category"] == category].copy()
        notes = [normalize_note(note) for note in category_frame["note"].tolist()]
        valid_notes = [note for note in notes if len(note) >= MIN_NOTE_LENGTH]
        token_counter = Counter()
        blocker_counter = Counter()

        for note in valid_notes:
            token_counter.update(tokenize_comment(note))

        for note in category_frame[category_frame["score"] <= 2]["note"].tolist():
            cleaned = normalize_note(note)
            if len(cleaned) >= MIN_NOTE_LENGTH:
                blocker_counter.update(tokenize_comment(cleaned))

        top_themes = [item[0] for item in token_counter.most_common(4)]
        blocker_terms = [item[0] for item in blocker_counter.most_common(3)]
        sample_notes = sorted(valid_notes, key=len, reverse=True)[:2]
        coverage = (len(valid_notes) / len(notes)) if notes else 0.0
        average_length = (
            sum(len(note) for note in valid_notes) / len(valid_notes) if valid_notes else 0.0
        )
        most_mentioned_need = blocker_terms[0] if blocker_terms else (top_themes[0] if top_themes else "No clear theme yet")

        insights[category] = {
            "themes": top_themes,
            "blockers": blocker_terms,
            "samples": sample_notes,
            "coverage": round(coverage * 100, 0),
            "average_length": round(average_length, 0),
            "evidence_quality": evidence_quality_label(coverage, average_length),
            "most_mentioned_need": most_mentioned_need,
        }
    return insights


def build_category_actions(category: str, question_scores: pd.DataFrame) -> list[dict[str, Any]]:
    rules = CATEGORY_ACTION_RULES.get(category, [])
    category_question_scores = question_scores[question_scores["category"] == category]
    actions = []
    for rule in rules:
        matching = category_question_scores[category_question_scores["question_id"].isin(rule["question_ids"])]
        if matching.empty:
            priority_score = 2.0
            signal = "No specific question signal available."
        else:
            priority_score = float(matching["score"].mean())
            weakest_row = matching.sort_values("score").iloc[0]
            signal = f"Signal: '{weakest_row['question']}' scores {weakest_row['score']:.2f} on average."
        actions.append(
            {
                "title": rule["title"],
                "action": rule["action"],
                "priority_score": round(priority_score, 2),
                "signal": signal,
            }
        )
    return sorted(actions, key=lambda item: item["priority_score"])


def build_team_differences(category_spread: pd.DataFrame, participant_count: int) -> list[str]:
    if participant_count <= 1:
        return []

    significant = (
        category_spread.dropna(subset=["std"])
        .sort_values(["std", "mean"], ascending=[False, True])
        .head(3)
    )
    messages = []
    for _, row in significant.iterrows():
        if float(row["std"]) < 0.60:
            continue
        messages.append(
            f"There is {row['alignment'].lower()} within the team on {row['category']} "
            f"(spread {row['std']:.2f}, range {row['min']:.2f}-{row['max']:.2f})."
        )
    return messages


def build_summary_text(meta: dict[str, Any], team_differences: list[str], top_actions: list[dict[str, Any]]) -> list[str]:
    lines = [
        f"The average QA maturity is {meta['overall_score']:.2f} / 5 ({meta['maturity_label']}).",
        f"The most room for growth currently sits in {', '.join(meta['weakest_categories'])}. The strongest areas are {', '.join(meta['strongest_categories'])}.",
    ]
    if top_actions:
        lines.append("The fastest gains are likely in: " + "; ".join(action["title"] for action in top_actions) + ".")
    lines.extend(team_differences)
    return lines


def validate_answers(answers: list[dict[str, Any]]) -> list[str]:
    issues = []
    for answer in answers:
        note = normalize_note(answer.get("note", ""))
        if len(note) < MIN_NOTE_LENGTH:
            issues.append(
                f"Question {answer['question_id']} needs a note of at least {MIN_NOTE_LENGTH} characters."
            )
    return issues


def scan_progress(answers: list[dict[str, Any]]) -> tuple[int, int, int]:
    completed = 0
    for answer in answers:
        if len(normalize_note(answer.get("note", ""))) >= MIN_NOTE_LENGTH:
            completed += 1
    total = len(answers)
    percentage = int(round((completed / total) * 100)) if total else 0
    return completed, total, percentage


def build_report_payload(data: pd.DataFrame, report_title: str) -> dict[str, Any]:
    frame = data.copy()
    frame["category"] = frame["category"].apply(normalize_category)
    frame["note"] = frame["note"].apply(normalize_note)
    frame["question_label"] = frame.apply(
        lambda row: format_question(row["question_id"], row["question"]),
        axis=1,
    )
    category_scores = frame.groupby("category")["score"].mean().reindex(CATEGORY_ORDER).fillna(0).round(2)
    overall_score = float(category_scores.mean())
    participant_count = int(frame["submission_id"].nunique())
    category_by_submission = frame.groupby(["submission_id", "participant_name", "category"])["score"].mean().reset_index()
    category_spread = (
        category_by_submission.groupby("category")["score"]
        .agg(["mean", "min", "max", "std", "count"])
        .reindex(CATEGORY_ORDER)
        .round(2)
        .reset_index()
        .rename(columns={"count": "participants"})
    )
    category_spread["alignment"] = category_spread["std"].apply(lambda value: alignment_label(value, participant_count))

    question_scores = (
        frame.groupby(["question_id", "category", "question_label"])["score"]
        .mean()
        .reset_index()
        .rename(columns={"question_label": "question"})
        .sort_values(["score", "question_id"])
    )

    per_category_actions = {}
    all_actions = []
    for category in CATEGORY_ORDER:
        actions = build_category_actions(category, question_scores)
        per_category_actions[category] = actions
        for action in actions:
            all_actions.append({**action, "category": category})

    weakest_categories = category_scores.sort_values().head(3)
    strongest_categories = category_scores.sort_values(ascending=False).head(3)
    top_actions = sorted(
        all_actions,
        key=lambda item: (item["priority_score"], category_scores.get(item["category"], 5.0)),
    )[:3]
    team_differences = build_team_differences(category_spread, participant_count)
    comment_insights = build_comment_insights(frame)

    meta = {
        "report_title": report_title,
        "participant_count": participant_count,
        "overall_score": overall_score,
        "maturity_label": maturity_label(overall_score),
        "weakest_categories": list(weakest_categories.index),
        "strongest_categories": list(strongest_categories.index),
    }

    return {
        "meta": meta,
        "category_scores": category_scores,
        "category_spread": category_spread,
        "question_scores": question_scores,
        "per_category_actions": per_category_actions,
        "top_actions": top_actions,
        "team_differences": team_differences,
        "comment_insights": comment_insights,
        "summary": build_summary_text(meta, team_differences, top_actions),
    }


def make_radar(category_scores: pd.Series, title: str) -> go.Figure:
    categories = list(category_scores.index)
    values = list(category_scores.values)
    categories_closed = categories + [categories[0]]
    values_closed = values + [values[0]]
    fig = go.Figure(
        data=[
            go.Scatterpolar(
                r=values_closed,
                theta=categories_closed,
                fill="toself",
                line=dict(color=BRAND_SECONDARY, width=3),
                fillcolor="rgba(23, 104, 172, 0.24)",
                marker=dict(size=7, color=BRAND_PRIMARY),
            )
        ]
    )
    fig.update_layout(
        title=title,
        paper_bgcolor="rgba(0,0,0,0)",
        polar=dict(
            bgcolor="rgba(255,255,255,0)",
            radialaxis=dict(visible=True, range=[0, 5], tickvals=[1, 2, 3, 4, 5]),
        ),
        showlegend=False,
        height=560,
        margin=dict(l=30, r=30, t=70, b=20),
    )
    return fig


def sanitize_filename(value: str) -> str:
    cleaned = "".join(char.lower() if char.isalnum() else "-" for char in value.strip())
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned.strip("-") or "qa-scan-light-report"


def make_pdf_table(
    rows: list[list[str]],
    col_widths: list[float],
    header_background: Any,
    has_header: bool = True,
) -> Table:
    styles = getSampleStyleSheet()
    body_style = styles["BodyText"]
    prepared_rows = []
    for row_index, row in enumerate(rows):
        prepared_rows.append(
            [
                Paragraph(
                    f"<b>{str(cell)}</b>" if has_header and row_index == 0 else str(cell).replace("\n", "<br/>"),
                    body_style,
                )
                for cell in row
            ]
        )
    table = Table(prepared_rows, colWidths=col_widths, repeatRows=1 if has_header else 0)
    style_commands = [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c7d5e2")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]
    if has_header:
        style_commands.extend(
            [
                ("BACKGROUND", (0, 0), (-1, 0), header_background),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ]
        )
    table.setStyle(TableStyle(style_commands))
    return table


def generate_pdf_bytes(report: dict[str, Any], session_meta: dict[str, Any]) -> bytes | None:
    if not REPORTLAB_AVAILABLE:
        return None

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="BodyCompact", parent=styles["BodyText"], leading=14, spaceAfter=6))

    story: list[Any] = [Paragraph(report["meta"]["report_title"], styles["Title"]), Spacer(1, 8)]
    story.append(
        make_pdf_table(
            [
                ["Client", session_meta.get("client_name", "-")],
                ["Team", session_meta.get("team_name", "-")],
                ["Session", session_meta.get("session_name", "-")],
                ["Scan date", session_meta.get("session_date", "-")],
                ["Version", session_meta.get("scan_version", "-")],
                ["Participants", str(report["meta"]["participant_count"])],
                ["Average score", f"{report['meta']['overall_score']:.2f} / 5"],
                ["Maturity", report["meta"]["maturity_label"]],
            ],
            [40 * mm, 120 * mm],
            colors.HexColor("#0f4c81"),
            has_header=False,
        )
    )
    story.extend([Spacer(1, 10), Paragraph("Management summary", styles["Heading2"])])
    for line in report["summary"]:
        story.append(Paragraph(line, styles["BodyCompact"]))

    top_action_rows = [["Category", "Approach", "Signal"]]
    for action in report["top_actions"]:
        top_action_rows.append([action["category"], action["action"], action["signal"]])
    story.extend([Spacer(1, 8), Paragraph("Top 3 improvement priorities", styles["Heading2"]), make_pdf_table(top_action_rows, [34 * mm, 78 * mm, 58 * mm], colors.HexColor("#0f4c81"))])

    score_rows = [["Category", "Score", "Label", "Alignment"]]
    spread_lookup = report["category_spread"].set_index("category")
    for category, score in report["category_scores"].items():
        alignment = spread_lookup.loc[category, "alignment"] if category in spread_lookup.index else "-"
        score_rows.append([category, f"{score:.2f}", maturity_label(float(score)), alignment])
    story.extend([Spacer(1, 8), Paragraph("Scores by category", styles["Heading2"]), make_pdf_table(score_rows, [58 * mm, 18 * mm, 42 * mm, 42 * mm], colors.HexColor("#0f4c81"))])

    comment_rows = [["Category", "Key themes", "Most mentioned need", "Evidence"]]
    for category in report["meta"]["weakest_categories"]:
        insight = report["comment_insights"].get(category, {})
        themes = ", ".join(insight.get("themes", [])[:3]) or "No clear theme yet"
        evidence = (
            f"{insight.get('evidence_quality', 'Light')} | "
            f"{int(insight.get('coverage', 0))}% note coverage"
        )
        comment_rows.append([category, themes, str(insight.get("most_mentioned_need", "-")), evidence])
    story.extend([Spacer(1, 8), Paragraph("Comment insights by category", styles["Heading2"]), make_pdf_table(comment_rows, [46 * mm, 54 * mm, 48 * mm, 32 * mm], colors.HexColor("#0f4c81"))])

    doc.build(story)
    return buffer.getvalue()


def render_summary(report: dict[str, Any], session_meta: dict[str, Any]) -> None:
    st.markdown(
        f"""
        <div class="hero-card">
            <div class="section-label">Mini report</div>
            <div class="brand-logo-line" style="margin-bottom:0.65rem;">
                {brand_badge_html("sm")}
                <div class="brand-wordmark">QA <span>Health Check</span></div>
            </div>
            <h2>{report['meta']['report_title']}</h2>
            <p>{session_meta.get('client_name', '-')} | {session_meta.get('team_name', '-')} | {session_meta.get('session_name', '-')}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    strongest = report["meta"]["strongest_categories"][0]
    metric_columns = st.columns(4)
    metric_columns[0].metric("Average score", f"{report['meta']['overall_score']:.2f} / 5", report["meta"]["maturity_label"])
    metric_columns[1].metric("Participants", report["meta"]["participant_count"])
    metric_columns[2].metric("Strongest category", strongest)
    metric_columns[3].metric("Team differences", len(report["team_differences"]))

    st.markdown("### Summary")
    for line in report["summary"]:
        st.write(line)

    if report["team_differences"]:
        st.markdown("### Team differences")
        for message in report["team_differences"]:
            st.warning(message)


def render_top_actions(report: dict[str, Any]) -> None:
    st.markdown("### Top 3 improvement priorities")
    columns = st.columns(3)
    for idx, action in enumerate(report["top_actions"]):
        label = maturity_label(float(action["priority_score"]))
        columns[idx].markdown(
            f"""
            <div class="insight-card">
                <div class="section-label">{action['category']}</div>
                <h4>{action['title']}</h4>
                <p>{action['action']}</p>
                <p><strong>Priority score:</strong> {action['priority_score']:.2f}</p>
                <p>{action['signal']}</p>
                <span class="{pill_class(label)}">{label}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_category_cards(report: dict[str, Any]) -> None:
    st.markdown("### Category scorecards")
    spread_lookup = report["category_spread"].set_index("category")
    columns = st.columns(3)
    for idx, (category, score) in enumerate(report["category_scores"].items()):
        label = maturity_label(float(score))
        spread_row = spread_lookup.loc[category]
        spread_line = (
            "No team spread available"
            if report["meta"]["participant_count"] <= 1
            else f"{spread_row['alignment']} | range {spread_row['min']:.2f}-{spread_row['max']:.2f}"
        )
        columns[idx % 3].markdown(
            f"""
            <div class="category-card">
                <div class="section-label">{category}</div>
                <p class="metric-big">{score:.2f}</p>
                <p class="metric-sub">{spread_line}</p>
                <span class="{pill_class(label)}">{label}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_detailed_actions(report: dict[str, Any]) -> None:
    st.markdown("### Recommendations by category")
    for category in report["meta"]["weakest_categories"]:
        score = report["category_scores"][category]
        with st.expander(f"{category} | score {score:.2f}", expanded=True):
            for action in report["per_category_actions"][category]:
                st.markdown(f"**{action['title']}**")
                st.write(action["action"])
                st.caption(action["signal"])


def render_report_table(report: dict[str, Any]) -> None:
    st.markdown("### Overview")
    table = report["category_spread"].copy()
    table["score"] = report["category_scores"].values
    table["maturity"] = table["score"].apply(maturity_label)
    table = table[
        ["category", "score", "maturity", "alignment", "min", "max", "std", "participants"]
    ].rename(
        columns={
            "category": "Category",
            "score": "Score",
            "maturity": "Maturity",
            "alignment": "Alignment",
            "min": "Min",
            "max": "Max",
            "std": "Std",
            "participants": "Participants",
        }
    )
    st.dataframe(table, use_container_width=True, hide_index=True)


def render_comment_insights(report: dict[str, Any]) -> None:
    st.markdown("### Comment insights by category")
    for category in report["meta"]["weakest_categories"]:
        insight = report["comment_insights"].get(category, {})
        themes = insight.get("themes", [])
        blockers = insight.get("blockers", [])
        samples = insight.get("samples", [])

        with st.expander(f"{category} | evidence quality: {insight.get('evidence_quality', 'Light')}", expanded=False):
            st.write(
                f"Most common signals from participants: "
                f"{', '.join(themes[:3]) if themes else 'No clear recurring themes yet.'}"
            )
            st.write(
                f"Most mentioned improvement need: "
                f"{insight.get('most_mentioned_need', 'No clear need identified yet.')}"
            )
            if blockers:
                st.write(f"Common blockers: {', '.join(blockers)}")
            st.write(
                f"Comment coverage: {int(insight.get('coverage', 0))}% of answers in this category "
                f"include a substantive note."
            )
            if samples:
                st.markdown("**Representative notes**")
                for sample in samples:
                    st.caption(sample)


def render_report_dashboard(report: dict[str, Any], session_meta: dict[str, Any]) -> None:
    render_summary(report, session_meta)
    left, right = st.columns([1.15, 1])
    with left:
        st.plotly_chart(make_radar(report["category_scores"], report["meta"]["report_title"]), use_container_width=True)
    with right:
        render_top_actions(report)
    render_category_cards(report)
    render_detailed_actions(report)
    render_comment_insights(report)
    render_report_table(report)

    if REPORTLAB_AVAILABLE:
        pdf_bytes = generate_pdf_bytes(report, session_meta)
        if pdf_bytes:
            filename = sanitize_filename(
                f"{session_meta.get('client_name', '')}-{session_meta.get('team_name', '')}-{session_meta.get('session_name', '')}"
            )
            st.download_button(
                "Download mini report as PDF",
                data=pdf_bytes,
                file_name=f"{filename}.pdf",
                mime="application/pdf",
            )
    else:
        st.info("PDF export becomes available once `reportlab` is installed via `pip install -r requirements.txt`.")


def render_scan_intro() -> None:
    st.markdown(
        f"""
        <div class="scan-intro">
            <h3>Make your QA maturity look boardroom-ready.</h3>
            <p>
                Complete the scan, combine multiple perspectives into one session,
                and finish with a compelling report, clear priorities, and a strong visual.
            </p>
            <div class="scan-intro-grid">
                <div class="scan-intro-stat">
                    <strong>{TOTAL_QUESTIONS}</strong>
                    <span>questions covering ways of working, strategy, automation, reporting, and AI</span>
                </div>
                <div class="scan-intro-stat">
                    <strong>1 session</strong>
                    <span>multiple participants, one shared mini report</span>
                </div>
                <div class="scan-intro-stat">
                    <strong>Immediate action</strong>
                    <span>spider chart, top 3 priorities, and PDF export in the same flow</span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_scan_progress(answers: list[dict[str, Any]]) -> None:
    completed, total, percentage = scan_progress(answers)
    st.markdown('<div class="sticky-progress">', unsafe_allow_html=True)
    st.markdown("### Completion progress")
    st.progress(percentage / 100, text=f"{percentage}% complete")
    progress_cols = st.columns(3)
    progress_cols[0].metric("Completed questions", completed, f"of {total}")
    progress_cols[1].metric("Required note length", f"{MIN_NOTE_LENGTH}+ chars")
    progress_cols[2].metric("Progress", f"{percentage}%")
    st.caption("Progress is based on questions that include a substantive required note.")
    st.markdown("</div>", unsafe_allow_html=True)


def render_sidebar_navigation(options: list[str]) -> str:
    current_page = st.session_state.get("page", options[0])
    st.markdown("**Navigation**")
    for option in options:
        if st.button(
            option,
            key=f"nav_{option}",
            type="primary" if current_page == option else "secondary",
            use_container_width=True,
        ):
            st.session_state["page"] = option
            current_page = option
    return current_page


def render_question_input(question: dict[str, Any]) -> None:
    st.markdown(
        f"""
        <div class="question-shell">
            <div class="question-meta">
                <span class="question-number">{question['id']}</span>
                <span class="question-category">{question['category']}</span>
            </div>
            <div class="question-title">{question['text']}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    score_col, guide_col = st.columns([1.35, 1])
    with score_col:
        st.radio(
            "Maturity score",
            [1, 2, 3, 4, 5],
            index=2,
            horizontal=True,
            key=f"score_{question['id']}",
        )
    with guide_col:
        st.markdown(
            """
            <div class="score-guide">
                <strong>Scoring guide</strong>
                <p>1 = very limited, ad hoc, or unclear</p>
                <p>2 = basic and mostly reactive</p>
                <p>3 = workable foundation, but inconsistent</p>
                <p>4 = strong and broadly applied</p>
                <p>5 = leading practice, embedded and continuously improved</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    st.text_area(
        "Notes",
        key=f"note_{question['id']}",
        placeholder="Describe the current situation, provide an example, and explain why this score fits.",
        height=110,
    )


def collect_answers() -> list[dict[str, Any]]:
    answers = []
    for question in QUESTION_BANK:
        answers.append(
            {
                "question_id": question["id"],
                "category": question["category"],
                "question": question["text"],
                "score": st.session_state.get(f"score_{question['id']}", 3),
                "note": st.session_state.get(f"note_{question['id']}", ""),
            }
        )
    return answers


st.set_page_config(page_title="QA Scan Light", page_icon="QA", layout="wide")
st.markdown(APP_STYLE, unsafe_allow_html=True)
init_db()
render_brand_header()

with st.sidebar:
    st.markdown(
        f"""
        <div class="sidebar-brand">
            <div class="sidebar-brand-row">
                {brand_badge_html("sm")}
                <div class="sidebar-brand-title">QA <span>Health Check</span></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    page = render_sidebar_navigation(["Fill in scan", "Sessions & reporting", "Data export"])
    st.markdown("---")
    st.write("Scoring")
    st.write("1 = low maturity")
    st.write("2 = basic maturity")
    st.write("3 = medium maturity")
    st.write("4 = high maturity")
    st.write("5 = leading maturity")
    st.write(f"Total questions: {TOTAL_QUESTIONS}")


if page == "Fill in scan":
    sessions_df = load_sessions()
    st.header("Fill in scan")
    render_scan_intro()

    session_mode = st.radio("Scan session", ["Create new session", "Use existing session"], horizontal=True)
    selected_session_id: int | None = None
    new_session_payload: dict[str, Any] | None = None

    if session_mode == "Create new session":
        session_col_1, session_col_2 = st.columns(2)
        client_name = session_col_1.text_input("Client name", placeholder="E.g. Municipality X")
        team_name = session_col_2.text_input("Team name", placeholder="E.g. Team Portals")
        session_name = session_col_1.text_input("Session name", placeholder="E.g. Q2 maturity scan")
        session_date = session_col_2.date_input("Scan date", value=date.today())
        scan_version = st.text_input("Scan version", value=DEFAULT_SCAN_VERSION)
        derived_session_name = session_name.strip() or f"{team_name.strip() or 'Team'} scan {session_date.isoformat()}"
        new_session_payload = {
            "client_name": client_name.strip(),
            "team_name": team_name.strip(),
            "session_name": derived_session_name,
            "session_date": session_date,
            "scan_version": scan_version.strip() or DEFAULT_SCAN_VERSION,
        }
    else:
        if sessions_df.empty:
            st.info("No sessions are available yet. Create a new session first.")
        else:
            sessions_df = sessions_df.copy()
            sessions_df["label"] = sessions_df.apply(session_label, axis=1)
            options = sessions_df["id"].tolist()
            default_session_id = st.session_state.get("selected_session_id")
            default_index = options.index(default_session_id) if default_session_id in options else 0
            selected_session_id = st.selectbox(
                "Choose a session",
                options=options,
                index=default_index,
                format_func=lambda session_id: sessions_df.loc[sessions_df["id"] == session_id, "label"].iloc[0],
            )
            session_meta = selected_session_metadata(sessions_df, int(selected_session_id))
            st.info(
                f"Session: {session_meta['client_name']} | {session_meta['team_name']} | "
                f"{session_meta['session_name']} | {session_meta['participant_count']} participants"
            )

    participant_name = st.text_input("Participant name", placeholder="E.g. Leander")

    current_answers = collect_answers()
    render_scan_progress(current_answers)

    for category in CATEGORY_ORDER:
        category_questions = [question for question in QUESTION_BANK if question["category"] == category]
        with st.expander(f"{category} ({len(category_questions)} questions)", expanded=(category == CATEGORY_ORDER[0])):
            for question in category_questions:
                render_question_input(question)

    submitted = st.button("Submit scan")

    if submitted:
        answers = collect_answers()
        answer_issues = validate_answers(answers)
        if session_mode == "Create new session":
            if not new_session_payload or not new_session_payload["client_name"] or not new_session_payload["team_name"]:
                st.error("Enter at least a client name and team name to create a new scan session.")
            elif not participant_name.strip():
                st.error("Enter a participant name.")
            elif answer_issues:
                st.error("Every question needs a substantive note before submission.")
                for issue in answer_issues[:8]:
                    st.caption(issue)
            else:
                selected_session_id = create_or_get_session(**new_session_payload)
        elif selected_session_id is None:
            st.error("Select an existing session.")
        elif answer_issues:
            st.error("Every question needs a substantive note before submission.")
            for issue in answer_issues[:8]:
                st.caption(issue)

        if selected_session_id is not None and participant_name.strip() and not answer_issues:
            submission_id = save_submission(int(selected_session_id), participant_name.strip(), answers)
            st.session_state["selected_session_id"] = int(selected_session_id)
            st.success(f"Scan saved under session {selected_session_id}. Submission ID: {submission_id}")

            all_answers = load_answers()
            session_answers = all_answers[all_answers["session_id"] == int(selected_session_id)]
            report = build_report_payload(session_answers, "Session report after submission")
            session_meta = selected_session_metadata(load_sessions(), int(selected_session_id))
            render_report_dashboard(report, session_meta)

elif page == "Sessions & reporting":
    st.header("Sessions & reporting")
    sessions_df = load_sessions()
    answers_df = load_answers()

    if sessions_df.empty or answers_df.empty:
        st.info("No completed scans are available yet.")
    else:
        sessions_df = sessions_df.copy()
        sessions_df["label"] = sessions_df.apply(session_label, axis=1)
        st.markdown("### Available scan sessions")
        st.dataframe(
            sessions_df[["client_name", "team_name", "session_name", "session_date", "scan_version", "participant_count"]].rename(
                columns={
                    "client_name": "Client",
                    "team_name": "Team",
                    "session_name": "Session",
                    "session_date": "Date",
                    "scan_version": "Version",
                    "participant_count": "Participants",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

        options = sessions_df["id"].tolist()
        default_session_id = st.session_state.get("selected_session_id")
        default_index = options.index(default_session_id) if default_session_id in options else 0
        selected_session_id = st.selectbox(
            "Select session for reporting",
            options=options,
            index=default_index,
            format_func=lambda session_id: sessions_df.loc[sessions_df["id"] == session_id, "label"].iloc[0],
        )

        report_mode = st.radio("Report type", ["Session overview", "Individual submission"], horizontal=True)
        session_meta = selected_session_metadata(sessions_df, int(selected_session_id))
        session_answers = answers_df[answers_df["session_id"] == int(selected_session_id)]

        if report_mode == "Session overview":
            report = build_report_payload(session_answers, f"Team report: {session_meta['team_name']}")
            render_report_dashboard(report, session_meta)
        else:
            submissions = session_answers[["submission_id", "participant_name", "created_at"]].drop_duplicates().sort_values("created_at", ascending=False)
            submissions["label"] = submissions["participant_name"] + " | " + submissions["created_at"]
            selected_label = st.selectbox("Choose participant", submissions["label"].tolist())
            selected_submission_id = int(submissions.loc[submissions["label"] == selected_label, "submission_id"].iloc[0])
            submission_answers = session_answers[session_answers["submission_id"] == selected_submission_id]
            participant = submission_answers["participant_name"].iloc[0]
            report = build_report_payload(submission_answers, f"Individual report: {participant}")
            render_report_dashboard(report, {**session_meta, "session_name": f"{session_meta['session_name']} | {participant}"})

else:
    st.header("Data export")
    sessions_df = load_sessions()
    answers_df = load_answers()
    if sessions_df.empty or answers_df.empty:
        st.info("No scans have been completed yet.")
    else:
        st.markdown("### Sessions")
        st.dataframe(sessions_df, use_container_width=True, hide_index=True)
        st.download_button("Download sessions CSV", sessions_df.to_csv(index=False).encode("utf-8"), "qa_scan_light_sessions.csv", "text/csv")
        st.markdown("### Answers")
        st.dataframe(answers_df, use_container_width=True, hide_index=True)
        st.download_button("Download answers CSV", answers_df.to_csv(index=False).encode("utf-8"), "qa_scan_light_answers.csv", "text/csv")
