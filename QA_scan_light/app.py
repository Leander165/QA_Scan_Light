from __future__ import annotations

import io
import hashlib
import html
import hmac
import re
import secrets
import sqlite3
import string
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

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
MIN_NOTE_LENGTH = 10
DEFAULT_USERS = [("admin", "admin", "admin")] + [(f"user{i}", f"user{i}", "participant") for i in range(1, 4)]
OLD_DEMO_USERNAMES = [f"user{i}" for i in range(4, 11)]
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
        "How mature is knowledge sharing within the team?",
        "How clearly is responsibility for product quality owned within the team?",
        "How well is the team composition aligned with the required roles and capacity?",
        "How early is testing considered in the development process?",
        "How well are quality safeguarding activities applied in day-to-day work?",
        "How consistently does quality remain a focus throughout the process?",
        "How mature is the way new tools are introduced within the team?",
        "How actively does the team share knowledge or align standards beyond the team?",
        "How involved does the team feel in production outcomes and feedback?",
        "How clearly is the development process understood and followed across phases?",
    ],
    "Test Strategy": [
        "How mature is the use of a central test strategy within the organisation?",
        "How clear is the decision process for approving new tools within the team?",
        "How well is the test approach aligned with stakeholders?",
        "How consistently are tests based on risks?",
        "How useful and accessible is the documented test strategy?",
        "How clearly is ownership of the test strategy defined and followed?",
        "How clear and measurable are the release requirements or conditions?",
        "How regularly is the test strategy reviewed and improved?",
        "How well is the test approach adjusted to application context and risk?",
        "How consistently is risk analysis used to determine the test approach?",
        "How effectively are production incidents used to improve testing?",
        "How well are test agreements embedded in the Definition of Done?",
        "How clearly is the release process documented and understood within the team?",
        "How consistently are Three Amigos sessions used where they add value?",
        "How mature is the use of measurable KPIs to monitor quality?",
        "How clearly are operational activities owned and carried out?",
    ],
    "Incidents, Monitoring and Alerting": [
        "How mature are automatic production incident notifications within the team?",
        "How effectively is the impact of an incident determined?",
        "How consistently are incidents recorded and tracked?",
        "How complete and useful is the monitoring setup in the environment?",
        "How clear and effective is the process when an incident occurs?",
        "How well do the monitoring tools support the team's needs?",
        "How consistently are incidents analysed for root cause?",
        "How mature is the incident management system and way of working?",
        "How consistently are incidents classified by type or severity?",
        "How well does the team understand and manage incident frequency?",
        "How clearly are operational responsibilities defined and owned?",
        "How complete and actionable is the information recorded for incidents?",
        "How actively is monitoring data reviewed and used for improvement?",
        "How clear and effective is incident reporting within and outside the team?",
        "How clear and useful are the guidelines or requirements for incident management?",
        "How easy is it to contact the reporter of an incident when needed?",
        "How sufficient is the available incident information to act effectively?",
        "How well does the team prevent recurring incidents of the same type?",
        "How timely and useful are incident notifications when they are received?",
        "How active is knowledge sharing around quality and incidents across communities or guilds?",
    ],
    "User Stories": [
        "How clearly does the team determine when a user story is complete?",
        "How well are the right people involved in writing user stories?",
        "How consistently are user stories reviewed before they are picked up?",
        "How effectively are test cases derived from user stories?",
        "How effectively are test cases translated into automated tests?",
        "How mature and useful are the Definition of Done and Definition of Ready?",
        "How consistently are user stories prepared to be releasable?",
        "How clearly are product stakeholders identified and involved?",
        "How mature is sprint planning in deciding how much work fits into a sprint?",
        "How consistently are user stories validated against the Definition of Done?",
        "How reliably does the team complete sprint goals successfully?",
        "How effectively does the team evaluate and learn when a sprint goal is not met?",
        "How well are test cases written at the right level of detail?",
        "How clear and consistent is the structure of user stories?",
    ],
    "Test Automation": [
        "How well are test types and their purpose defined within the development process?",
        "How clearly does the team decide which test type should be used?",
        "How well are tests distributed across the different test levels?",
        "How mature is test automation coverage and tooling within the team?",
        "How effectively are automated tests executed at the right moments?",
        "How acceptable and efficient is the duration of automated test runs?",
        "How stable and trustworthy are the automated tests?",
        "How deliberate and valuable is the remaining manual testing approach?",
        "How effectively is exploratory testing used within the team?",
        "How effectively are mocks, stubs or other test doubles used?",
        "How mature is the use of static code analysis?",
    ],
    "CI/CD": [
        "How mature is the timing and execution of tests within the delivery process?",
        "How mature and reliable is the release approach?",
        "How well are manual steps in the delivery process controlled or automated?",
        "How effectively is quality enforced within the pipeline?",
        "How well controlled is the ability to release independently to production?",
        "How mature is the use of cloud principles or high availability?",
        "How well is version control organised within the team?",
        "How clearly is pipeline ownership defined and managed?",
        "How mature is the deployment frequency to non-production environments?",
        "How mature is the deployment frequency to production?",
    ],
    "Test Reporting": [
        "How consistently are test results recorded and stored?",
        "How well are test reports retained and made available when needed?",
        "How actively are trends in test results reviewed?",
        "How consistently are test results linked to user stories?",
        "How effectively are test reports evaluated and used?",
        "How well are reports aligned with stakeholder needs?",
        "How effectively are production incidents compared with test results?",
        "How well do reports comply with relevant guidelines or expectations?",
        "How clear is failure information when a test fails?",
        "How well does the organisation support the team in delivering quality?",
    ],
    "Infrastructure & Tools": [
        "How clear and useful are agreements or standards for tooling?",
        "How mature is test data management within the team?",
        "How flexible and scalable is the test infrastructure?",
        "How well are automated tests integrated into the pipeline?",
        "How well are end-to-end tests organised across teams?",
        "How well do test environments perform for the team's needs?",
        "How much visibility does the team have into what happens in test environments?",
    ],
    "AI & Quality": [
        "How mature is the use of AI to support development or testing within the team?",
        "How effectively is AI used within the test process?",
        "How effectively is AI used to generate or improve test cases or test scripts?",
        "How effectively is AI used when analysing test results or incidents?",
        "How strong is the team's knowledge and awareness of effective AI use?",
        "How clear and useful are agreements or guidelines for AI use within the team?",
        "How effectively is AI used to automate repetitive tasks?",
        "How effectively is AI used to support code quality?",
        "How effectively is AI used to improve risk assessment or test prioritisation?",
        "How regularly is AI use within the team evaluated and improved?",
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
        --table-blue: linear-gradient(135deg, #0f4c81, #1768ac);
        --table-blue-dark: #0e436f;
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
        align-items: flex-start;
        flex-direction: column;
        gap: 0.35rem;
        margin-bottom: 0;
    }
    .sidebar-brand-title {
        font-family: 'Space Grotesk', sans-serif;
        font-size: 0.78rem;
        font-weight: 800;
        color: rgba(255, 255, 255, 0.78) !important;
        letter-spacing: 0.12em;
        text-transform: uppercase;
    }
    .sidebar-brand-title span {
        color: rgba(255, 255, 255, 0.78) !important;
    }
    [data-testid="stSidebar"] .sidebar-brand-title,
    [data-testid="stSidebar"] .sidebar-brand-title * {
        color: #ffffff !important;
    }
    [data-testid="stSidebar"] .sidebar-brand-title span {
        color: var(--brand-accent) !important;
    }
    .spritecloud-logo {
        display: inline-flex;
        align-items: baseline;
        font-family: 'Manrope', 'Arial Black', sans-serif;
        font-weight: 900;
        letter-spacing: -0.105em;
        line-height: 0.9;
        white-space: nowrap;
    }
    .spritecloud-logo-sm {
        font-size: 1.55rem;
    }
    .spritecloud-logo-lg {
        font-size: 2.2rem;
    }
    .spritecloud-logo .sprite-part,
    .spritecloud-logo .cloud-part {
        color: #ffffff !important;
        text-shadow: 0 10px 24px rgba(0, 0, 0, 0.12);
    }
    .spritecloud-logo-colored .sprite-part {
        color: #008dcc !important;
    }
    .spritecloud-logo-colored .cloud-part {
        color: #b9bec4 !important;
    }
    .spritecloud-brand {
        display: inline-flex;
        align-items: center;
        gap: 0.8rem;
    }
    .spritecloud-brand-sm {
        gap: 0.55rem;
    }
    .spritecloud-mark {
        position: relative;
        display: inline-flex;
        align-items: center;
        width: 64px;
        height: 42px;
        font-family: 'Manrope', 'Arial Black', sans-serif;
        font-weight: 900;
        letter-spacing: -0.16em;
        line-height: 0.82;
    }
    .spritecloud-mark-sm {
        width: 46px;
        height: 30px;
    }
    .spritecloud-mark .mark-s,
    .spritecloud-mark .mark-c {
        position: absolute;
        display: block;
        font-size: 3.5rem;
        transform: scaleX(1.08);
    }
    .spritecloud-mark-sm .mark-s,
    .spritecloud-mark-sm .mark-c {
        font-size: 2.5rem;
    }
    .spritecloud-mark .mark-s {
        left: 0;
        color: #008dcc !important;
        z-index: 1;
    }
    .spritecloud-mark .mark-c {
        left: 28px;
        color: #b9bec4 !important;
        z-index: 2;
    }
    .spritecloud-mark-sm .mark-c {
        left: 20px;
    }
    .brand-product-name {
        font-family: 'Space Grotesk', 'Manrope', sans-serif;
        font-size: 0.82rem;
        font-weight: 800;
        color: rgba(255, 255, 255, 0.78) !important;
        letter-spacing: 0.12em;
        text-transform: uppercase;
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
        align-items: flex-start;
        flex-direction: column;
        gap: 0.35rem;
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
    .score-guide-sticky {
        position: fixed;
        top: 18rem;
        right: 2.2rem;
        width: min(22rem, 23vw);
        z-index: 90;
        margin-top: 0;
        opacity: 0;
        visibility: hidden;
        pointer-events: none;
        transform: translateY(8px);
        transition: opacity 160ms ease, transform 160ms ease, visibility 160ms ease;
        box-shadow: 0 16px 34px rgba(10, 29, 47, 0.12);
    }
    body.score-guide-live .score-guide-sticky {
        opacity: 1;
        visibility: visible;
        pointer-events: auto;
        transform: translateY(0);
    }
    @media (max-width: 1200px) {
        .score-guide-sticky {
            position: static;
            width: auto;
            margin-top: 0.4rem;
            opacity: 1;
            visibility: visible;
            pointer-events: auto;
            transform: none;
        }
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
    .stNumberInput input,
    .stMultiSelect div[data-baseweb="select"] > div,
    div[data-baseweb="select"] > div,
    div[data-baseweb="input"] input {
        border-radius: 16px !important;
        border-color: rgba(15, 76, 129, 0.14) !important;
        color: var(--brand-dark) !important;
        background: rgba(255, 255, 255, 0.96) !important;
    }
    .stTextInput input::placeholder,
    .stTextArea textarea::placeholder,
    div[data-baseweb="select"] input::placeholder,
    div[data-baseweb="input"] input::placeholder {
        color: #6d8296 !important;
        opacity: 1 !important;
    }
    .stTextInput div[data-baseweb="input"] {
        background: rgba(255, 255, 255, 0.96) !important;
        border-radius: 16px !important;
        overflow: hidden !important;
    }
    .stTextInput div[data-baseweb="input"] > div {
        background: rgba(255, 255, 255, 0.96) !important;
    }
    .stTextInput div[data-baseweb="input"] > div:last-child {
        background: #eaf3fb !important;
        border-left: 1px solid rgba(15, 76, 129, 0.14) !important;
        border-radius: 0 14px 14px 0 !important;
    }
    div[data-baseweb="select"] *,
    div[data-baseweb="input"] *,
    div[data-baseweb="popover"] *,
    ul[role="listbox"] *,
    li[role="option"] * {
        color: var(--brand-dark) !important;
    }
    div[data-baseweb="popover"],
    div[data-baseweb="popover"] > div,
    ul[role="listbox"],
    div[role="listbox"] {
        background: #ffffff !important;
        color: var(--brand-dark) !important;
        border: 1px solid rgba(15, 76, 129, 0.16) !important;
        box-shadow: 0 18px 42px rgba(8, 29, 46, 0.16) !important;
    }
    li[role="option"],
    div[role="option"],
    ul[role="listbox"] li {
        background: #ffffff !important;
        color: var(--brand-dark) !important;
    }
    div[data-baseweb="popover"] div[role="listbox"],
    div[data-baseweb="popover"] ul[role="listbox"],
    div[data-baseweb="popover"] [role="listbox"],
    div[data-baseweb="popover"] [role="option"],
    div[data-baseweb="popover"] [role="option"] *,
    div[data-baseweb="popover"] li,
    div[data-baseweb="popover"] li *,
    div[data-baseweb="popover"] div {
        background: #ffffff !important;
        color: var(--brand-dark) !important;
    }
    div[data-baseweb="popover"] [role="option"]:hover,
    div[data-baseweb="popover"] li:hover {
        background: #eaf3fb !important;
        color: var(--brand-dark) !important;
    }
    div[data-baseweb="popover"] [aria-disabled="true"],
    div[data-baseweb="popover"] [aria-disabled="true"] *,
    div[data-baseweb="popover"] div:has(> div):not([role="menu"]) {
        color: #52677a !important;
    }
    li[role="option"]:hover,
    div[role="option"]:hover,
    ul[role="listbox"] li:hover,
    li[aria-selected="true"],
    div[aria-selected="true"] {
        background: #eaf3fb !important;
        color: var(--brand-dark) !important;
    }
    div[data-baseweb="tag"] {
        background: #eaf3fb !important;
        border: 1px solid rgba(15, 76, 129, 0.14) !important;
    }
    div[data-baseweb="tag"] *,
    div[data-baseweb="tag"] svg {
        color: var(--brand-dark) !important;
        fill: var(--brand-dark) !important;
        stroke: var(--brand-dark) !important;
    }
    .stTextInput button[aria-label*="password"],
    .stTextInput button[title*="password"],
    .stTextInput button[kind="icon"],
    div[data-baseweb="input"] button {
        background: #eaf3fb !important;
        border: none !important;
        color: var(--brand-primary) !important;
        border-radius: 0 14px 14px 0 !important;
        box-shadow: none !important;
        height: 100% !important;
        min-height: 2.5rem !important;
        margin: 0 !important;
    }
    .stTextInput button[aria-label*="password"]:hover,
    .stTextInput button[title*="password"]:hover,
    .stTextInput button[kind="icon"]:hover,
    div[data-baseweb="input"] button:hover {
        background: #d7eafa !important;
    }
    .stTextInput button[aria-label*="password"] svg,
    .stTextInput button[title*="password"] svg,
    .stTextInput button[kind="icon"] svg,
    div[data-baseweb="input"] button svg {
        color: var(--brand-primary) !important;
        fill: var(--brand-primary) !important;
        stroke: var(--brand-primary) !important;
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
    .stExpander details summary div,
    .stExpander details summary svg,
    [data-testid="stExpander"] details summary,
    [data-testid="stExpander"] details summary p,
    [data-testid="stExpander"] details summary span,
    [data-testid="stExpander"] details summary div,
    [data-testid="stExpander"] details summary svg {
        color: #ffffff !important;
        fill: #ffffff !important;
        stroke: #ffffff !important;
    }
    .stExpander details summary,
    [data-testid="stExpander"] details summary {
        background: linear-gradient(90deg, #0b2740, #0f4c81) !important;
        border-radius: 18px !important;
        transition: background 140ms ease, color 140ms ease, box-shadow 140ms ease !important;
    }
    .stExpander details summary:hover,
    [data-testid="stExpander"] details summary:hover {
        background: linear-gradient(90deg, #123f63, #1768ac) !important;
        box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.18) !important;
    }
    .stExpander details summary:hover,
    .stExpander details summary:hover p,
    .stExpander details summary:hover span,
    .stExpander details summary:hover div,
    [data-testid="stExpander"] details summary:hover,
    [data-testid="stExpander"] details summary:hover p,
    [data-testid="stExpander"] details summary:hover span,
    [data-testid="stExpander"] details summary:hover div {
        color: #ffffff !important;
    }
    .stExpander details summary:hover svg,
    [data-testid="stExpander"] details summary:hover svg {
        fill: #ffffff !important;
        stroke: #ffffff !important;
    }
    [data-baseweb="tooltip"],
    [data-baseweb="tooltip"] *,
    div[role="tooltip"],
    div[role="tooltip"] * {
        background: var(--brand-dark) !important;
        color: #ffffff !important;
        fill: #ffffff !important;
    }
    .js-plotly-plot .plotly .modebar {
        background: rgba(255, 255, 255, 0.96) !important;
        border: 1px solid rgba(15, 76, 129, 0.12) !important;
        border-radius: 12px !important;
    }
    .js-plotly-plot .plotly .modebar-btn svg path {
        fill: var(--brand-primary) !important;
    }
    .js-plotly-plot .plotly .modebar-btn[data-title]:hover::after {
        background: var(--brand-dark) !important;
        color: #ffffff !important;
        border-radius: 8px !important;
    }
    .js-plotly-plot .plotly .hoverlayer .hovertext text {
        fill: #ffffff !important;
    }
    [data-testid="stDataFrame"] [data-testid="stElementToolbar"],
    [data-testid="stDataFrame"] [data-testid="stToolbar"] {
        background: linear-gradient(135deg, #0f4c81, #1768ac) !important;
        border-radius: 9px !important;
        box-shadow: 0 8px 18px rgba(8, 29, 46, 0.2) !important;
    }
    [data-testid="stDataFrame"] {
        border-radius: 14px !important;
        overflow: hidden !important;
        border: 1px solid rgba(15, 76, 129, 0.18) !important;
        box-shadow: 0 12px 26px rgba(10, 29, 47, 0.08) !important;
    }
    [data-testid="stDataFrame"] [data-testid="stElementToolbar"] button,
    [data-testid="stDataFrame"] [data-testid="stToolbar"] button {
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
    }
    [data-testid="stDataFrame"] [data-testid="stElementToolbar"] button:hover,
    [data-testid="stDataFrame"] [data-testid="stToolbar"] button:hover {
        background: rgba(255, 255, 255, 0.12) !important;
    }
    [data-testid="stDataFrame"] [data-testid="stElementToolbar"] svg,
    [data-testid="stDataFrame"] [data-testid="stElementToolbar"] svg *,
    [data-testid="stDataFrame"] [data-testid="stToolbar"] svg,
    [data-testid="stDataFrame"] [data-testid="stToolbar"] svg * {
        color: #ffffff !important;
        stroke: #ffffff !important;
    }
    [data-testid="stDataFrame"] [data-testid="stElementToolbar"] svg rect,
    [data-testid="stDataFrame"] [data-testid="stToolbar"] svg rect {
        fill: transparent !important;
    }
    div[data-baseweb="popover"] [role="menu"],
    div[data-baseweb="popover"] ul[role="menu"],
    div[data-baseweb="popover"] [data-testid*="menu"],
    div[data-baseweb="popover"] [data-testid*="Menu"] {
        background: linear-gradient(180deg, #0b2740, #0f4c81) !important;
        color: #ffffff !important;
        border: 1px solid rgba(255, 255, 255, 0.14) !important;
        border-radius: 14px !important;
        box-shadow: 0 18px 42px rgba(8, 29, 46, 0.22) !important;
        overflow: hidden !important;
    }
    div[data-baseweb="popover"] [role="menu"] *,
    div[data-baseweb="popover"] ul[role="menu"] *,
    div[data-baseweb="popover"] [role="menuitem"],
    div[data-baseweb="popover"] [role="menuitem"] *,
    div[data-baseweb="popover"] button,
    div[data-baseweb="popover"] button *,
    div[data-baseweb="popover"] svg {
        color: #ffffff !important;
        fill: #ffffff !important;
        stroke: #ffffff !important;
    }
    div[data-baseweb="popover"] [role="menuitem"],
    div[data-baseweb="popover"] li[role="menuitem"],
    div[data-baseweb="popover"] button {
        background: transparent !important;
    }
    div[data-baseweb="popover"] [role="menuitem"]:hover,
    div[data-baseweb="popover"] li[role="menuitem"]:hover,
    div[data-baseweb="popover"] button:hover {
        background: rgba(255, 255, 255, 0.12) !important;
    }
    .stAlert {
        border-radius: 18px !important;
        border: 1px solid rgba(255, 122, 69, 0.14) !important;
    }
    .account-table {
        width: 100%;
        border-collapse: separate;
        border-spacing: 0;
        overflow: hidden;
        border-radius: 18px;
        border: 1px solid rgba(15, 76, 129, 0.14);
        box-shadow: 0 12px 26px rgba(10, 29, 47, 0.08);
        background: #ffffff;
        margin-top: 0.8rem;
    }
    .account-table th {
        background: var(--table-blue);
        color: #ffffff !important;
        text-align: left;
        padding: 0.85rem 1rem;
        font-weight: 800;
        border-right: 1px solid rgba(255, 255, 255, 0.18);
    }
    .account-table th:last-child {
        border-right: none;
    }
    .account-table td {
        padding: 0.8rem 1rem;
        color: var(--brand-dark) !important;
        border-top: 1px solid rgba(15, 76, 129, 0.08);
        background: rgba(255, 255, 255, 0.98);
        font-weight: 600;
    }
    .account-table tr:nth-child(even) td {
        background: #f4f8fc;
    }
    .account-table tr:hover td {
        background: #eaf3fb;
    }
    .account-table .status-active {
        display: inline-flex;
        border-radius: 999px;
        padding: 0.18rem 0.55rem;
        background: #e2f4e7;
        color: #155b2c !important;
        font-size: 0.82rem;
        font-weight: 800;
    }
    .account-table .status-inactive {
        display: inline-flex;
        border-radius: 999px;
        padding: 0.18rem 0.55rem;
        background: #eef2f6;
        color: #52677a !important;
        font-size: 0.82rem;
        font-weight: 800;
    }
    .action-table-header {
        background: var(--table-blue);
        color: #ffffff !important;
        border-radius: 0;
        padding: 0.55rem 0.7rem;
        font-weight: 800;
        min-height: 38px;
        display: flex;
        align-items: center;
        border-right: 1px solid rgba(255, 255, 255, 0.16);
        font-size: 0.9rem;
    }
    .action-header-spacer {
        height: 38px;
        min-height: 38px;
        background: transparent;
        border: none;
    }
    .action-table-cell {
        background: rgba(255, 255, 255, 0.98);
        color: var(--brand-dark) !important;
        border-bottom: 1px solid rgba(15, 76, 129, 0.08);
        padding: 0.48rem 0.7rem;
        min-height: 38px;
        display: flex;
        align-items: center;
        font-weight: 600;
        font-size: 0.9rem;
    }
    .action-table-cell.alt {
        background: #f4f8fc;
    }
    .action-table-action {
        background: rgba(255, 255, 255, 0.98);
        border-bottom: 1px solid rgba(15, 76, 129, 0.08);
        padding: 0.22rem 0.3rem;
        min-height: 38px;
        display: flex;
        align-items: center;
        justify-content: center;
    }
    .action-table-action.alt {
        background: #f4f8fc;
    }
    .action-table-action .stButton button {
        width: 1.9rem !important;
        height: 1.9rem !important;
        min-height: 1.9rem !important;
        padding: 0 !important;
        border-radius: 10px !important;
        background: #fde8e5 !important;
        color: #8a1c12 !important;
        box-shadow: none !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
    }
    .action-table-action .stButton button:hover {
        background: #f7c9c2 !important;
    }
    .action-table-action .stButton button svg {
        color: #8a1c12 !important;
        fill: #8a1c12 !important;
        stroke: #8a1c12 !important;
    }
    div[class*="st-key-delete_user_"] button,
    div[class*="st-key-delete_session_"] button {
        width: 1.9rem !important;
        height: 1.9rem !important;
        min-height: 1.9rem !important;
        padding: 0 !important;
        border-radius: 10px !important;
        background: #fde8e5 !important;
        color: #8a1c12 !important;
        box-shadow: none !important;
        border: 1px solid rgba(138, 28, 18, 0.08) !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
    }
    div[class*="st-key-delete_user_"],
    div[class*="st-key-delete_session_"] {
        height: 39px !important;
        min-height: 39px !important;
        max-height: 39px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        margin: 0 !important;
        padding: 0 !important;
        border-bottom: 1px solid rgba(15, 76, 129, 0.08) !important;
        background: rgba(255, 255, 255, 0.98) !important;
    }
    div[class*="st-key-delete_user_"] .stButton,
    div[class*="st-key-delete_session_"] .stButton {
        margin: 0 !important;
        padding: 0 !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
    }
    div[class*="st-key-delete_user_"] [data-testid="stButton"],
    div[class*="st-key-delete_session_"] [data-testid="stButton"] {
        margin: 0 !important;
        padding: 0 !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
    }
    div[class*="st-key-delete_user_"] button,
    div[class*="st-key-delete_session_"] button {
        margin: 0 auto !important;
        transform: translateY(0) !important;
    }
    div[data-testid="stVerticalBlock"]:has(button[title^="Delete "]),
    div[data-testid="stElementContainer"]:has(button[title^="Delete "]),
    div[data-testid="stButton"]:has(button[title^="Delete "]) {
        height: 39px !important;
        min-height: 39px !important;
        max-height: 39px !important;
        margin: 0 !important;
        padding: 0 !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        background: rgba(255, 255, 255, 0.98) !important;
        border-bottom: 1px solid rgba(15, 76, 129, 0.08) !important;
    }
    div[data-testid="stVerticalBlock"]:has(button[title^="Delete "]) button,
    div[data-testid="stElementContainer"]:has(button[title^="Delete "]) button,
    div[data-testid="stButton"]:has(button[title^="Delete "]) button {
        margin: 0 !important;
    }
    div[class*="st-key-delete_user_"] button:hover,
    div[class*="st-key-delete_session_"] button:hover {
        background: #f7c9c2 !important;
    }
    div[class*="st-key-delete_user_"] button svg,
    div[class*="st-key-delete_session_"] button svg {
        color: #8a1c12 !important;
        fill: #8a1c12 !important;
        stroke: #8a1c12 !important;
        width: 1rem !important;
        height: 1rem !important;
    }
    .grid-table {
        display: grid;
        width: 100%;
        border: 1px solid rgba(15, 76, 129, 0.12);
        border-radius: 14px;
        overflow: hidden;
        box-shadow: 0 12px 26px rgba(10, 29, 47, 0.06);
    }
    .grid-table-users {
        grid-template-columns: 1.45fr 1.2fr 0.75fr 1.35fr;
    }
    .grid-table-sessions {
        grid-template-columns: 1.25fr 0.95fr 1.35fr 0.9fr 0.82fr 0.55fr 0.55fr 0.55fr 0.65fr;
    }
    .grid-table-header,
    .grid-table-row {
        display: contents;
    }
    .grid-table-header .grid-cell {
        background: var(--table-blue);
        color: #ffffff !important;
        font-weight: 800;
        border-right: 1px solid rgba(255, 255, 255, 0.16);
        min-height: 38px;
    }
    .grid-table-header .grid-cell:last-child {
        border-right: none;
    }
    .grid-cell {
        padding: 0.52rem 0.72rem;
        min-height: 39px;
        display: flex;
        align-items: center;
        color: var(--brand-dark) !important;
        background: rgba(255, 255, 255, 0.98);
        border-bottom: 1px solid rgba(15, 76, 129, 0.08);
        font-weight: 600;
        font-size: 0.9rem;
    }
    .grid-table-row.alt .grid-cell {
        background: #f4f8fc;
    }
    .grid-table-row:last-child .grid-cell {
        border-bottom: none;
    }
    .grid-delete-wrap {
        min-height: 39px;
        display: flex;
        align-items: center;
        justify-content: center;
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


def spritecloud_logo_html(size: str = "lg", include_mark: bool = True) -> str:
    logo_size = "spritecloud-logo-lg" if size == "lg" else "spritecloud-logo-sm"
    brand_size = "spritecloud-brand-lg" if size == "lg" else "spritecloud-brand-sm"
    mark_size = "" if size == "lg" else "spritecloud-mark-sm"
    mark = (
        f'<div class="spritecloud-mark {mark_size}">'
        '<span class="mark-s">s</span><span class="mark-c">c</span>'
        "</div>"
        if include_mark
        else ""
    )
    return (
        f'<div class="spritecloud-brand {brand_size}">'
        f"{mark}"
        f'<div class="spritecloud-logo {logo_size}">'
        '<span class="sprite-part">sprite</span><span class="cloud-part">Cloud</span>'
        "</div>"
        "</div>"
    )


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
                        {spritecloud_logo_html("lg")}
                        <div class="brand-product-name">QA Health Check</div>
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
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                display_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1
            )
            """
        )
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
            CREATE TABLE IF NOT EXISTS session_assignments (
                session_id INTEGER NOT NULL,
                username TEXT NOT NULL,
                PRIMARY KEY (session_id, username),
                FOREIGN KEY(session_id) REFERENCES scan_sessions(id),
                FOREIGN KEY(username) REFERENCES users(username)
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
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS draft_answers (
                username TEXT NOT NULL,
                session_id INTEGER NOT NULL,
                question_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                question TEXT NOT NULL,
                score INTEGER NOT NULL,
                note TEXT,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (username, session_id, question_id),
                FOREIGN KEY(username) REFERENCES users(username),
                FOREIGN KEY(session_id) REFERENCES scan_sessions(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                action TEXT NOT NULL,
                detail TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        ensure_column(conn, "submissions", "session_id INTEGER REFERENCES scan_sessions(id)")
        ensure_column(conn, "submissions", "username TEXT")
        ensure_column(conn, "users", "team_role TEXT")
        ensure_column(conn, "answers", "question_id INTEGER")
        ensure_column(conn, "scan_sessions", "session_code TEXT")
        ensure_column(conn, "scan_sessions", "is_open INTEGER NOT NULL DEFAULT 1")
        ensure_column(conn, "scan_sessions", "min_participants INTEGER NOT NULL DEFAULT 1")
        seed_default_users(conn)
        remove_old_demo_users(conn)
        backfill_session_codes(conn)
        migrate_legacy_submissions(conn)
        backfill_session_codes(conn)
        backfill_question_ids(conn)
        conn.commit()


def ensure_column(conn: sqlite3.Connection, table_name: str, column_def: str) -> None:
    column_name = column_def.split()[0]
    existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table_name})")}
    if column_name not in existing:
        conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_def}")


def password_hash(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, _ = stored_hash.split("$", 1)
    except ValueError:
        return False
    return hmac.compare_digest(password_hash(password, salt), stored_hash)


def get_app_setting(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    return None if row is None else str(row[0])


def set_app_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        """
        INSERT INTO app_settings (key, value)
        VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """,
        (key, value),
    )


def seed_default_users(conn: sqlite3.Connection) -> None:
    created_at = datetime.now().isoformat(timespec="seconds")
    default_admins = [user for user in DEFAULT_USERS if user[2] == "admin"]
    default_participants = [user for user in DEFAULT_USERS if user[2] == "participant"]

    for username, password, role in default_admins:
        exists = conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone()
        if exists:
            continue
        conn.execute(
            """
            INSERT INTO users (username, password_hash, role, display_name, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (username, password_hash(password), role, "Administrator", created_at),
        )

    if get_app_setting(conn, "demo_participants_seeded") == "1":
        return

    for username, password, role in default_participants:
        exists = conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone()
        if exists:
            continue
        conn.execute(
            """
            INSERT INTO users (username, password_hash, role, display_name, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (username, password_hash(password), role, username, created_at),
        )
    set_app_setting(conn, "demo_participants_seeded", "1")


def remove_old_demo_users(conn: sqlite3.Connection) -> None:
    for username in OLD_DEMO_USERNAMES:
        row = conn.execute(
            """
            SELECT display_name, role
            FROM users
            WHERE username = ?
            """,
            (username,),
        ).fetchone()
        if not row:
            continue
        display_name, role = row
        if role != "participant" or display_name != username:
            continue
        conn.execute("DELETE FROM draft_answers WHERE username = ?", (username,))
        conn.execute("DELETE FROM session_assignments WHERE username = ?", (username,))
        conn.execute("DELETE FROM users WHERE username = ?", (username,))


def generate_session_code() -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(8))


def unique_session_code(conn: sqlite3.Connection) -> str:
    while True:
        code = generate_session_code()
        exists = conn.execute("SELECT 1 FROM scan_sessions WHERE session_code = ?", (code,)).fetchone()
        if not exists:
            return code


def backfill_session_codes(conn: sqlite3.Connection) -> None:
    rows = conn.execute("SELECT id FROM scan_sessions WHERE session_code IS NULL OR session_code = ''").fetchall()
    for (session_id,) in rows:
        conn.execute("UPDATE scan_sessions SET session_code = ? WHERE id = ?", (unique_session_code(conn), session_id))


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
    min_participants: int = 1,
    assigned_users: list[str] | None = None,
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
            session_id = int(existing[0])
            update_session_assignments(conn, session_id, assigned_users or [])
            conn.commit()
            return session_id

        cur = conn.execute(
            """
            INSERT INTO scan_sessions (
                client_name, team_name, session_name, session_date, scan_version, created_at,
                session_code, min_participants, is_open
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                client_name,
                team_name,
                session_name,
                session_date.isoformat(),
                scan_version,
                datetime.now().isoformat(timespec="seconds"),
                unique_session_code(conn),
                max(1, int(min_participants)),
            ),
        )
        update_session_assignments(conn, int(cur.lastrowid), assigned_users or [])
        conn.commit()
        return int(cur.lastrowid)


def update_session_assignments(conn: sqlite3.Connection, session_id: int, usernames: list[str]) -> None:
    conn.execute("DELETE FROM session_assignments WHERE session_id = ?", (session_id,))
    for username in usernames:
        conn.execute(
            "INSERT OR IGNORE INTO session_assignments (session_id, username) VALUES (?, ?)",
            (session_id, username),
        )


def save_submission(session_id: int, username: str, participant_name: str, answers: list[dict[str, Any]]) -> int:
    with sqlite3.connect(DB_PATH) as conn:
        session = conn.execute("SELECT team_name, is_open FROM scan_sessions WHERE id = ?", (session_id,)).fetchone()
        if not session:
            raise ValueError("Invalid session selected.")
        if int(session[1]) != 1:
            raise ValueError("This session is closed.")
        existing = conn.execute(
            "SELECT id FROM submissions WHERE session_id = ? AND username = ?",
            (session_id, username),
        ).fetchone()
        if existing:
            raise ValueError("You have already submitted this scan session.")

        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO submissions (team_name, participant_name, created_at, session_id, username)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session[0], participant_name, datetime.now().isoformat(timespec="seconds"), session_id, username),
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
        conn.execute("DELETE FROM draft_answers WHERE username = ? AND session_id = ?", (username, session_id))
        conn.commit()
    return submission_id


def log_event(username: str, action: str, detail: str = "") -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO audit_log (username, action, detail, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (username, action, detail, datetime.now().isoformat(timespec="seconds")),
        )
        conn.commit()


def authenticate_user(username: str, password: str) -> dict[str, Any] | None:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            """
            SELECT username, password_hash, role, display_name
            FROM users
            WHERE LOWER(username) = LOWER(?) AND is_active = 1
            """,
            (username.strip(),),
        ).fetchone()
    if not row or not verify_password(password, row[1]):
        return None
    return {"username": row[0], "role": row[2], "display_name": row[3]}


def normalize_username(username: str) -> str:
    return re.sub(r"[^a-z0-9._-]", "", username.strip().lower())


def normalize_display_name(display_name: str) -> str:
    return " ".join(part.capitalize() for part in display_name.strip().split())


def load_users(role: str | None = None) -> pd.DataFrame:
    query = """
        SELECT username, role, display_name, COALESCE(team_role, '') AS team_role, created_at, is_active
        FROM users
    """
    params: tuple[Any, ...] = ()
    if role:
        query += " WHERE role = ?"
        params = (role,)
    query += " ORDER BY role, display_name, username"
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(query, conn, params=params)


def participant_usernames(active_only: bool = True) -> list[str]:
    with sqlite3.connect(DB_PATH) as conn:
        where = "WHERE role = 'participant'"
        if active_only:
            where += " AND is_active = 1"
        rows = conn.execute(
            f"SELECT username FROM users {where} ORDER BY display_name, username"
        ).fetchall()
    return [row[0] for row in rows]


def user_label_lookup(usernames: list[str] | None = None) -> dict[str, str]:
    users_df = load_users("participant")
    if usernames is not None:
        users_df = users_df[users_df["username"].isin(usernames)]
    labels = {}
    for _, row in users_df.iterrows():
        role_suffix = f" - {row['team_role']}" if str(row.get("team_role", "")).strip() else ""
        labels[row["username"]] = f"{row['display_name']}{role_suffix}"
    return labels


def create_participant_account(participant_name: str, team_role: str, password: str) -> str:
    clean_display_name = normalize_display_name(participant_name)
    clean_username = clean_display_name
    clean_team_role = normalize_display_name(team_role)
    if not clean_username:
        raise ValueError("Enter a participant name.")
    if not clean_team_role:
        raise ValueError("Enter a team role.")
    if len(password) < 6:
        raise ValueError("Use a password of at least 6 characters.")

    with sqlite3.connect(DB_PATH) as conn:
        exists = conn.execute("SELECT 1 FROM users WHERE username = ?", (clean_username,)).fetchone()
        if exists:
            raise ValueError("This participant already exists.")
        conn.execute(
            """
            INSERT INTO users (username, password_hash, role, display_name, team_role, created_at, is_active)
            VALUES (?, ?, 'participant', ?, ?, ?, 1)
            """,
            (
                clean_username,
                password_hash(password),
                clean_display_name,
                clean_team_role,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        conn.commit()
    return clean_username


def update_participant_account(
    username: str,
    team_role: str,
    is_active: bool,
    new_password: str = "",
) -> None:
    clean_team_role = normalize_display_name(team_role)
    if not clean_team_role:
        raise ValueError("Enter a team role.")
    if new_password and len(new_password) < 6:
        raise ValueError("Use a password of at least 6 characters.")

    with sqlite3.connect(DB_PATH) as conn:
        exists = conn.execute(
            "SELECT 1 FROM users WHERE username = ? AND role = 'participant'",
            (username,),
        ).fetchone()
        if not exists:
            raise ValueError("Participant account not found.")
        conn.execute(
            "UPDATE users SET display_name = ?, team_role = ?, is_active = ? WHERE username = ?",
            (normalize_display_name(username), clean_team_role, 1 if is_active else 0, username),
        )
        if new_password:
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE username = ?",
                (password_hash(new_password), username),
            )
        conn.commit()


def count_user_submissions(username: str) -> int:
    with sqlite3.connect(DB_PATH) as conn:
        return int(
            conn.execute(
                "SELECT COUNT(*) FROM submissions WHERE username = ?",
                (username,),
            ).fetchone()[0]
        )


def delete_participant_account(username: str) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        exists = conn.execute(
            "SELECT 1 FROM users WHERE username = ? AND role = 'participant'",
            (username,),
        ).fetchone()
        if not exists:
            raise ValueError("Participant account not found.")
        conn.execute("DELETE FROM draft_answers WHERE username = ?", (username,))
        conn.execute("DELETE FROM session_assignments WHERE username = ?", (username,))
        conn.execute("DELETE FROM users WHERE username = ? AND role = 'participant'", (username,))
        conn.commit()


def count_session_submissions(session_id: int) -> int:
    with sqlite3.connect(DB_PATH) as conn:
        return int(
            conn.execute(
                "SELECT COUNT(*) FROM submissions WHERE session_id = ?",
                (session_id,),
            ).fetchone()[0]
        )


def delete_scan_session(session_id: int) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        submission_ids = [
            row[0]
            for row in conn.execute(
                "SELECT id FROM submissions WHERE session_id = ?",
                (session_id,),
            ).fetchall()
        ]
        for submission_id in submission_ids:
            conn.execute("DELETE FROM answers WHERE submission_id = ?", (submission_id,))
        conn.execute("DELETE FROM submissions WHERE session_id = ?", (session_id,))
        conn.execute("DELETE FROM draft_answers WHERE session_id = ?", (session_id,))
        conn.execute("DELETE FROM session_assignments WHERE session_id = ?", (session_id,))
        conn.execute("DELETE FROM scan_sessions WHERE id = ?", (session_id,))
        conn.commit()


def load_session_assignments(session_id: int) -> list[str]:
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT username FROM session_assignments WHERE session_id = ? ORDER BY username",
            (session_id,),
        ).fetchall()
    return [row[0] for row in rows]


def load_audit_log(limit: int = 200) -> pd.DataFrame:
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(
            """
            SELECT username, action, detail, created_at
            FROM audit_log
            ORDER BY created_at DESC
            LIMIT ?
            """,
            conn,
            params=(limit,),
        )


def find_session_for_user(session_code: str, username: str) -> dict[str, Any] | None:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            """
            SELECT id, client_name, team_name, session_name, session_date, scan_version, session_code, is_open
            FROM scan_sessions
            WHERE UPPER(session_code) = UPPER(?)
            """,
            (session_code.strip(),),
        ).fetchone()
        if not row:
            return None
        assigned_count = conn.execute(
            "SELECT COUNT(*) FROM session_assignments WHERE session_id = ?",
            (row[0],),
        ).fetchone()[0]
        is_assigned = conn.execute(
            "SELECT 1 FROM session_assignments WHERE session_id = ? AND username = ?",
            (row[0], username),
        ).fetchone()
    if assigned_count and not is_assigned:
        return None
    return {
        "id": row[0],
        "client_name": row[1],
        "team_name": row[2],
        "session_name": row[3],
        "session_date": row[4],
        "scan_version": row[5],
        "session_code": row[6],
        "is_open": row[7],
    }


def find_session_by_id_for_user(session_id: int, username: str) -> dict[str, Any] | None:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            """
            SELECT id, client_name, team_name, session_name, session_date, scan_version, session_code, is_open
            FROM scan_sessions
            WHERE id = ?
            """,
            (session_id,),
        ).fetchone()
        if not row:
            return None
        assigned_count = conn.execute(
            "SELECT COUNT(*) FROM session_assignments WHERE session_id = ?",
            (session_id,),
        ).fetchone()[0]
        is_assigned = conn.execute(
            "SELECT 1 FROM session_assignments WHERE session_id = ? AND username = ?",
            (session_id, username),
        ).fetchone()
    if assigned_count and not is_assigned:
        return None
    return {
        "id": row[0],
        "client_name": row[1],
        "team_name": row[2],
        "session_name": row[3],
        "session_date": row[4],
        "scan_version": row[5],
        "session_code": row[6],
        "is_open": row[7],
    }


def user_has_submission(session_id: int, username: str) -> bool:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT 1 FROM submissions WHERE session_id = ? AND username = ?",
            (session_id, username),
        ).fetchone()
    return row is not None


def save_draft_answers(session_id: int, username: str, answers: list[dict[str, Any]]) -> None:
    now = datetime.now().isoformat(timespec="seconds")
    with sqlite3.connect(DB_PATH) as conn:
        conn.executemany(
            """
            INSERT INTO draft_answers (username, session_id, question_id, category, question, score, note, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(username, session_id, question_id) DO UPDATE SET
                score = excluded.score,
                note = excluded.note,
                updated_at = excluded.updated_at
            """,
            [
                (
                    username,
                    session_id,
                    answer["question_id"],
                    answer["category"],
                    answer["question"],
                    answer["score"] if answer.get("score") is not None else 0,
                    answer.get("note", ""),
                    now,
                )
                for answer in answers
            ],
        )
        conn.commit()


def load_draft_answers(session_id: int, username: str) -> dict[int, dict[str, Any]]:
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            """
            SELECT question_id, score, note
            FROM draft_answers
            WHERE session_id = ? AND username = ?
            """,
            (session_id, username),
        ).fetchall()
    return {
        int(question_id): {"score": score if score in [1, 2, 3, 4, 5] else None, "note": note or ""}
        for question_id, score, note in rows
    }


def restore_draft_to_state(session_id: int, username: str) -> None:
    st.session_state["answer_key_prefix"] = f"session_{session_id}_{username}"
    restored_key = f"draft_restored_{session_id}_{username}"
    if st.session_state.get(restored_key):
        return
    for question_id, answer in load_draft_answers(session_id, username).items():
        if answer["score"] in [1, 2, 3, 4, 5]:
            st.session_state[answer_state_key("score", question_id)] = int(answer["score"])
        st.session_state[answer_state_key("note", question_id)] = answer["note"]
    st.session_state[restored_key] = True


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
                ss.session_code,
                ss.is_open,
                ss.min_participants,
                ss.created_at,
                COUNT(DISTINCT s.id) AS submission_count,
                COUNT(DISTINCT COALESCE(s.username, s.participant_name)) AS participant_count,
                COUNT(DISTINCT sa.username) AS assigned_count
            FROM scan_sessions ss
            LEFT JOIN submissions s ON s.session_id = ss.id
            LEFT JOIN session_assignments sa ON sa.session_id = ss.id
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
                COALESCE(s.username, s.participant_name) AS username,
                s.created_at,
                s.session_id,
                ss.client_name,
                ss.team_name AS session_team_name,
                ss.session_name,
                ss.session_date,
                ss.scan_version,
                ss.session_code,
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
        if answer.get("score") is None:
            issues.append(f"Question {answer['question_id']} needs a maturity score.")
        note = normalize_note(answer.get("note", ""))
        if len(note) < MIN_NOTE_LENGTH:
            issues.append(
                f"Question {answer['question_id']} needs a note of at least {MIN_NOTE_LENGTH} characters."
            )
    return issues


def scan_progress(answers: list[dict[str, Any]]) -> tuple[int, int, int]:
    completed = 0
    for answer in answers:
        if answer.get("score") is not None and len(normalize_note(answer.get("note", ""))) >= MIN_NOTE_LENGTH:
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
            angularaxis=dict(tickfont=dict(color=BRAND_PRIMARY, size=12)),
            radialaxis=dict(visible=True, range=[0, 5], tickvals=[1, 2, 3, 4, 5]),
        ),
        font=dict(color=BRAND_DARK),
        title_font=dict(color=BRAND_PRIMARY),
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
                {spritecloud_logo_html("sm")}
                <div class="brand-product-name">QA Health Check</div>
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


def brand_dataframe(dataframe: pd.DataFrame):
    return (
        dataframe.style.set_properties(
            **{
                "background-color": BRAND_PRIMARY,
                "color": "#ffffff",
                "border-color": "rgba(255, 255, 255, 0.16)",
                "font-weight": "600",
            }
        )
        .set_table_styles(
            [
                {
                    "selector": "thead th",
                    "props": [
                        ("background-color", BRAND_SECONDARY),
                        ("color", "#ffffff"),
                        ("font-weight", "800"),
                        ("border-color", "rgba(255, 255, 255, 0.18)"),
                    ],
                },
                {
                    "selector": "tbody tr:nth-child(even) td",
                    "props": [
                        ("background-color", "#0e436f"),
                        ("color", "#ffffff"),
                    ],
                },
            ]
        )
    )


def render_brand_dataframe(dataframe: pd.DataFrame) -> None:
    st.dataframe(brand_dataframe(dataframe), use_container_width=True, hide_index=True)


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
    render_brand_dataframe(table)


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
                    <span>tailored insights, top 3 priorities, and PDF export with actions ready for the field</span>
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
    progress_cols[1].metric("Required per question", "Score + note added")
    progress_cols[2].metric("Progress", f"{percentage}%")
    st.caption("Progress is based on questions that have both a selected score and a substantive required note.")
    st.markdown("</div>", unsafe_allow_html=True)


def render_sidebar_navigation(options: list[str]) -> str:
    current_page = st.session_state.get("page", options[0])
    if current_page not in options:
        current_page = options[0]
        st.session_state["page"] = current_page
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


def current_user() -> dict[str, Any] | None:
    return st.session_state.get("user")


def require_login() -> dict[str, Any]:
    user = current_user()
    if user:
        return user

    st.markdown("## Sign in")
    st.caption("Access your QA Health Check workspace.")
    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login")
    if submitted:
        user = authenticate_user(username, password)
        if user:
            st.session_state["user"] = user
            log_event(user["username"], "login", "Successful login")
            st.rerun()
        st.error("Invalid username or password.")
    st.stop()


def render_user_box(user: dict[str, Any]) -> None:
    st.markdown("**Logged in**")
    st.write(f"{user['display_name']} (`{user['role']}`)")
    if st.button("Logout", use_container_width=True):
        log_event(user["username"], "logout", "Manual logout")
        for key in ["user", "page", "selected_user_session_id"]:
            st.session_state.pop(key, None)
        st.rerun()


def render_account_table(users_df: pd.DataFrame) -> None:
    rows = []
    for _, row in users_df.iterrows():
        status = "Active" if int(row["is_active"]) == 1 else "Inactive"
        status_class = "status-active" if status == "Active" else "status-inactive"
        rows.append(
            "<tr>"
            f"<td>{html.escape(str(row['display_name']))}</td>"
            f"<td>{html.escape(str(row.get('team_role', '')))}</td>"
            f"<td><span class='{status_class}'>{status}</span></td>"
            f"<td>{html.escape(str(row['created_at']))}</td>"
            "</tr>"
        )
    table_html = (
        "<table class='account-table'>"
        "<thead><tr><th>Name</th><th>Team role</th><th>Status</th><th>Created</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table>"
    )
    st.markdown(table_html, unsafe_allow_html=True)


def render_cell(value: Any, alt: bool = False) -> None:
    alt_class = " alt" if alt else ""
    st.markdown(
        f"<div class='action-table-cell{alt_class}'>{html.escape(str(value))}</div>",
        unsafe_allow_html=True,
    )


def render_header(value: str) -> None:
    st.markdown(
        f"<div class='action-table-header'>{html.escape(value)}</div>",
        unsafe_allow_html=True,
    )


def grid_table_html(headers: list[str], rows: list[list[Any]], table_class: str) -> str:
    header_html = "<div class='grid-table-header'>" + "".join(
        f"<div class='grid-cell'>{html.escape(header)}</div>" for header in headers
    ) + "</div>"
    row_html = []
    for idx, row in enumerate(rows):
        alt_class = " alt" if idx % 2 == 1 else ""
        row_html.append(
            f"<div class='grid-table-row{alt_class}'>"
            + "".join(f"<div class='grid-cell'>{value}</div>" for value in row)
            + "</div>"
        )
    return f"<div class='grid-table {table_class}'>{header_html}{''.join(row_html)}</div>"


def render_participant_rows(users_df: pd.DataFrame, admin_username: str) -> None:
    widths = [1.55, 1.3, 0.75, 1.35, 0.28]
    header_cols = st.columns(widths, gap=None)
    for col, label in zip(header_cols, ["Name", "Team role", "Status", "Created", ""]):
        with col:
            if label:
                render_header(label)
            else:
                st.markdown("<div class='action-header-spacer'></div>", unsafe_allow_html=True)

    for idx, row in users_df.reset_index(drop=True).iterrows():
        alt = idx % 2 == 1
        row_cols = st.columns(widths, gap=None)
        status = "Active" if int(row["is_active"]) == 1 else "Inactive"
        status_class = "status-active" if status == "Active" else "status-inactive"
        values = [row["display_name"], row.get("team_role", ""), None, row["created_at"]]
        for col, value in zip(row_cols[:4], values):
            with col:
                if value is None:
                    alt_class = " alt" if alt else ""
                    st.markdown(
                        f"<div class='action-table-cell{alt_class}'><span class='{status_class}'>{status}</span></div>",
                        unsafe_allow_html=True,
                    )
                else:
                    render_cell(value, alt)
        with row_cols[4]:
            if st.button(
                "",
                icon=":material/delete:",
                key=f"delete_user_{row['username']}",
                help=f"Delete {row['display_name']}",
            ):
                delete_participant_account(str(row["username"]))
                log_event(admin_username, "delete_user", f"Deleted participant account {row['username']}")
                st.rerun()


def render_sessions_table(sessions_df: pd.DataFrame) -> None:
    columns = [
        ("client_name", "Client"),
        ("team_name", "Team"),
        ("session_name", "Session"),
        ("session_code", "Code"),
        ("session_date", "Date"),
        ("is_open", "Open"),
        ("min_participants", "Min participants"),
        ("participant_count", "Completed"),
        ("assigned_count", "Assigned"),
    ]
    rows = []
    for _, row in sessions_df.iterrows():
        cells = []
        for key, _label in columns:
            value = row.get(key, "")
            if key == "is_open":
                value = "Yes" if int(value) == 1 else "No"
            cells.append(f"<td>{html.escape(str(value))}</td>")
        rows.append(f"<tr>{''.join(cells)}</tr>")

    headers = "".join(f"<th>{html.escape(label)}</th>" for _key, label in columns)
    table_html = (
        "<table class='account-table'>"
        f"<thead><tr>{headers}</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table>"
    )
    st.markdown(table_html, unsafe_allow_html=True)


def render_session_rows(sessions_df: pd.DataFrame, admin_username: str) -> None:
    columns = [
        ("client_name", "Client"),
        ("team_name", "Team"),
        ("session_name", "Session"),
        ("session_code", "Code"),
        ("session_date", "Date"),
        ("is_open", "Open"),
        ("min_participants", "Min"),
        ("participant_count", "Done"),
        ("assigned_count", "Assigned"),
    ]
    widths = [1.2, 0.95, 1.25, 0.9, 0.8, 0.48, 0.55, 0.55, 0.65, 0.28]
    header_cols = st.columns(widths, gap=None)
    for col, (_key, label) in zip(header_cols[:-1], columns):
        with col:
            render_header(label)
    with header_cols[-1]:
        st.markdown("<div class='action-header-spacer'></div>", unsafe_allow_html=True)

    for idx, row in sessions_df.reset_index(drop=True).iterrows():
        alt = idx % 2 == 1
        row_cols = st.columns(widths, gap=None)
        for col, (key, _label) in zip(row_cols[:-1], columns):
            value = row.get(key, "")
            if key == "is_open":
                value = "Yes" if int(value) == 1 else "No"
            with col:
                render_cell(value, alt)
        with row_cols[-1]:
            if st.button(
                "",
                icon=":material/delete:",
                key=f"delete_session_{int(row['id'])}",
                help=f"Delete session {row['session_name']}",
            ):
                delete_scan_session(int(row["id"]))
                log_event(admin_username, "delete_session", f"Deleted session {int(row['id'])}")
                st.rerun()


def render_session_share_box(selected_session: pd.Series, assigned_usernames: list[str], labels: dict[str, str]) -> None:
    session_code = str(selected_session["session_code"])
    participant_names = [labels.get(username, username) for username in assigned_usernames]
    participants_line = ", ".join(participant_names) if participant_names else "the assigned participants"
    mail_text = (
        "Hi,\n\n"
        "Please complete the QA Health Check for this session.\n\n"
        f"Client: {selected_session['client_name']}\n"
        f"Team: {selected_session['team_name']}\n"
        f"Session: {selected_session['session_name']}\n"
        f"Session code: {session_code}\n\n"
        "Open the QA Health Check app, sign in with your account, and enter the session code above.\n\n"
        "Thanks.\n"
        "Your QA engineer"
    )

    st.markdown("### Share session code")
    code_col, info_col = st.columns([0.45, 0.55])
    with code_col:
        st.text_input(
            "Session code",
            value=session_code,
            key=f"session_code_copy_{int(selected_session['id'])}",
            help="Select and copy this code to share it with participants.",
        )
    with info_col:
        st.caption(f"Assigned to: {participants_line}")
        st.caption("Participants use this code after signing in.")
    st.text_area(
        "Mail text",
        value=mail_text,
        height=150,
        key=f"session_mail_text_{int(selected_session['id'])}",
    )


def render_score_guide(sticky: bool = False) -> None:
    sticky_class = " score-guide-sticky" if sticky else ""
    st.markdown(
        f"""
        <div id="qa-score-guide" class="score-guide{sticky_class}">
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
    if sticky:
        components.html(
            """
            <script>
            (() => {
                const parentWindow = window.parent;
                const parentDocument = parentWindow.document;
                const body = parentDocument.body;
                const previousUpdate = parentWindow.__qaScoreGuideUpdate;
                const previousInterval = parentWindow.__qaScoreGuideInterval;

                if (previousUpdate) {
                    parentWindow.removeEventListener("scroll", previousUpdate);
                    parentWindow.removeEventListener("resize", previousUpdate);
                }
                if (previousInterval) {
                    parentWindow.clearInterval(previousInterval);
                }

                const updateGuide = () => {
                    const guide = parentDocument.querySelector(".score-guide-sticky");
                    const firstQuestion = parentDocument.querySelector(".question-shell");

                    if (!guide || !firstQuestion || parentWindow.innerWidth <= 1200) {
                        body.classList.remove("score-guide-live");
                        return;
                    }

                    const guideTop = parseFloat(parentWindow.getComputedStyle(guide).top) || 288;
                    const scrollY = parentWindow.scrollY || parentDocument.documentElement.scrollTop || 0;
                    const firstQuestionTop = firstQuestion.getBoundingClientRect().top + scrollY;
                    const shouldShow = scrollY + guideTop >= firstQuestionTop - 8;

                    body.classList.toggle("score-guide-live", shouldShow);
                };

                parentWindow.__qaScoreGuideUpdate = updateGuide;
                parentWindow.addEventListener("scroll", updateGuide, { passive: true });
                parentWindow.addEventListener("resize", updateGuide);
                parentWindow.__qaScoreGuideInterval = parentWindow.setInterval(updateGuide, 500);
                parentWindow.setTimeout(updateGuide, 50);
                parentWindow.setTimeout(updateGuide, 250);
            })();
            </script>
            """,
            height=0,
        )


def answer_state_key(kind: str, question_id: int) -> str:
    prefix = st.session_state.get("answer_key_prefix", "default")
    return f"{prefix}_{kind}_{question_id}"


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
    st.radio(
        "Maturity score",
        [1, 2, 3, 4, 5],
        index=None,
        horizontal=True,
        key=answer_state_key("score", question["id"]),
    )
    st.text_area(
        "Notes",
        key=answer_state_key("note", question["id"]),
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
                "score": st.session_state.get(answer_state_key("score", question["id"])),
                "note": st.session_state.get(answer_state_key("note", question["id"]), ""),
            }
        )
    return answers


st.set_page_config(page_title="QA Scan Light", page_icon="QA", layout="wide")
st.markdown(APP_STYLE, unsafe_allow_html=True)
init_db()
user = require_login()
render_brand_header()

with st.sidebar:
    st.markdown(
        f"""
        <div class="sidebar-brand">
            <div class="sidebar-brand-row">
                {spritecloud_logo_html("sm")}
                <div class="sidebar-brand-title">QA Health Check</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    render_user_box(user)
    st.markdown("---")
    if user["role"] == "admin":
        page = render_sidebar_navigation(["Session management", "Sessions & reporting", "Data export", "Audit log"])
    else:
        page = render_sidebar_navigation(["Fill in scan"])
    st.markdown("---")
    st.write("Scoring")
    st.write("1 = low maturity")
    st.write("2 = basic maturity")
    st.write("3 = medium maturity")
    st.write("4 = high maturity")
    st.write("5 = leading maturity")
    st.write(f"Total questions: {TOTAL_QUESTIONS}")


if page == "Fill in scan":
    st.header("Fill in scan")
    render_scan_intro()

    code_col, action_col = st.columns([1, 0.3])
    session_code = code_col.text_input("Session code", value=st.session_state.get("last_session_code", ""), placeholder="E.g. A1B2C3D4")
    if action_col.button("Open session", use_container_width=True):
        session = find_session_for_user(session_code, user["username"])
        if session:
            st.session_state["selected_user_session_id"] = int(session["id"])
            st.session_state["last_session_code"] = session["session_code"]
            log_event(user["username"], "open_session", f"Opened session code {session['session_code']}")
            st.rerun()
        else:
            st.error("No open session found for this code and user.")

    selected_session_id = st.session_state.get("selected_user_session_id")
    selected_session = find_session_by_id_for_user(int(selected_session_id), user["username"]) if selected_session_id else None

    if not selected_session:
        st.info("Enter the session code you received from the admin.")
    elif int(selected_session["is_open"]) != 1:
        st.warning("This session is closed.")
    elif user_has_submission(int(selected_session["id"]), user["username"]):
        st.success("You have already submitted this scan. Thanks.")
    else:
        st.info(
            f"Session: {selected_session['client_name']} | {selected_session['team_name']} | "
            f"{selected_session['session_name']}"
        )
        restore_draft_to_state(int(selected_session["id"]), user["username"])
        progress_slot = st.container()

        question_col, guide_col = st.columns([1.55, 0.45])
        with question_col:
            for category in CATEGORY_ORDER:
                category_questions = [question for question in QUESTION_BANK if question["category"] == category]
                with st.expander(f"{category} ({len(category_questions)} questions)", expanded=(category == CATEGORY_ORDER[0])):
                    for question in category_questions:
                        render_question_input(question)
        with guide_col:
            render_score_guide(sticky=True)

        with progress_slot:
            render_scan_progress(collect_answers())

        save_col, submit_col = st.columns([0.25, 0.25])
        if save_col.button("Save draft"):
            save_draft_answers(int(selected_session["id"]), user["username"], collect_answers())
            log_event(user["username"], "save_draft", f"Session {selected_session['id']}")
            st.success("Draft saved.")

        if submit_col.button("Submit scan", type="primary"):
            answers = collect_answers()
            answer_issues = validate_answers(answers)
            if answer_issues:
                st.error("Every question needs a selected score and a substantive note before submission.")
                for issue in answer_issues[:8]:
                    st.caption(issue)
            else:
                try:
                    submission_id = save_submission(
                        int(selected_session["id"]),
                        user["username"],
                        user["display_name"],
                        answers,
                    )
                    log_event(user["username"], "submit_scan", f"Session {selected_session['id']}, submission {submission_id}")
                    st.success(f"Scan saved. Submission ID: {submission_id}")
                except ValueError as exc:
                    st.error(str(exc))

elif page == "Session management":
    st.header("Session management")
    participants_df = load_users("participant")
    participant_options = participant_usernames(active_only=True)
    participant_labels = user_label_lookup()

    with st.expander("Participant accounts", expanded=True):
        create_col, manage_col = st.columns(2)
        with create_col:
            st.markdown("### Create account")
            with st.form("create_participant_account"):
                new_display_name = st.text_input("Participant name", placeholder="E.g. Ted Tester")
                new_team_role = st.text_input("Team role", placeholder="E.g. Tester")
                new_password = st.text_input("Temporary password", type="password")
                create_account = st.form_submit_button("Create participant")
            if create_account:
                try:
                    created_username = create_participant_account(new_display_name, new_team_role, new_password)
                    log_event(user["username"], "create_user", f"Created participant account {created_username}")
                    st.success(f"Account created for {normalize_display_name(new_display_name)}.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

        with manage_col:
            st.markdown("### Manage account")
            if participants_df.empty:
                st.info("No participant accounts yet.")
            else:
                all_participant_usernames = participants_df["username"].tolist()
                all_labels = user_label_lookup(all_participant_usernames)
                selected_username = st.selectbox(
                    "Participant",
                    all_participant_usernames,
                    format_func=lambda username: all_labels.get(username, username),
                )
                selected_user = participants_df.loc[participants_df["username"] == selected_username].iloc[0]
                st.text_input("Participant name", value=str(selected_user["display_name"]), disabled=True)
                edit_team_role = st.text_input("Team role", value=str(selected_user.get("team_role", "")))
                edit_active = st.checkbox("Account is active", value=bool(selected_user["is_active"]))
                reset_password = st.text_input("New password", type="password", placeholder="Leave empty to keep current password")
                if st.button("Save account changes"):
                    try:
                        update_participant_account(selected_username, edit_team_role, edit_active, reset_password)
                        log_event(user["username"], "update_user", f"Updated participant account {selected_username}")
                        st.success("Account updated.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))

        if participants_df.empty:
            st.caption("Create participant accounts before assigning people to a scan session.")
        else:
            render_participant_rows(participants_df, user["username"])

    with st.expander("Create scan session", expanded=True):
        session_col_1, session_col_2 = st.columns(2)
        client_name = session_col_1.text_input("Client name", placeholder="E.g. Municipality X")
        team_name = session_col_2.text_input("Team name", placeholder="E.g. Team Portals")
        session_name = session_col_1.text_input("Session name", placeholder="E.g. Q2 maturity scan")
        session_date = session_col_2.date_input("Scan date", value=date.today())
        min_participants = st.number_input("Minimum participants before reporting", min_value=1, max_value=100, value=1)
        assigned_users = st.multiselect(
            "Assigned participants",
            participant_options,
            default=participant_options,
            format_func=lambda username: participant_labels.get(username, username),
        )
        if st.button("Create session", type="primary"):
            if not client_name.strip() or not team_name.strip():
                st.error("Enter at least a client name and team name.")
            elif not assigned_users:
                st.error("Assign at least one participant to the session.")
            else:
                derived_session_name = session_name.strip() or f"{team_name.strip()} scan {session_date.isoformat()}"
                session_id = create_or_get_session(
                    client_name.strip(),
                    team_name.strip(),
                    derived_session_name,
                    session_date,
                    DEFAULT_SCAN_VERSION,
                    int(min_participants),
                    assigned_users,
                )
                session_row = load_sessions().loc[lambda frame: frame["id"] == session_id].iloc[0]
                log_event(user["username"], "create_session", f"Session {session_id}")
                st.success(f"Session created. Code: {session_row['session_code']}")

    sessions_df = load_sessions()
    if sessions_df.empty:
        st.info("No sessions available yet.")
    else:
        st.markdown("### Sessions")
        render_session_rows(sessions_df, user["username"])
        sessions_df = sessions_df.copy()
        sessions_df["label"] = sessions_df.apply(session_label, axis=1) + " | " + sessions_df["session_code"].astype(str)
        selected_session_id = st.selectbox(
            "Manage session",
            options=sessions_df["id"].tolist(),
            format_func=lambda session_id: sessions_df.loc[sessions_df["id"] == session_id, "label"].iloc[0],
        )
        selected = sessions_df.loc[sessions_df["id"] == selected_session_id].iloc[0]
        assigned_now = load_session_assignments(int(selected_session_id))
        assignment_options = sorted(set(participant_options + assigned_now), key=lambda username: participant_labels.get(username, username))
        assignment_labels = user_label_lookup(assignment_options)
        render_session_share_box(selected, assigned_now, assignment_labels)
        updated_assignments = st.multiselect(
            "Assigned participants for selected session",
            assignment_options,
            default=assigned_now,
            format_func=lambda username: assignment_labels.get(username, username),
        )
        open_state = st.checkbox("Session is open", value=bool(selected["is_open"]))
        if st.button("Update selected session"):
            if not updated_assignments:
                st.error("Assign at least one participant to the session.")
                st.stop()
            with sqlite3.connect(DB_PATH) as conn:
                conn.execute("UPDATE scan_sessions SET is_open = ? WHERE id = ?", (1 if open_state else 0, int(selected_session_id)))
                update_session_assignments(conn, int(selected_session_id), updated_assignments)
                conn.commit()
            log_event(user["username"], "update_session", f"Session {selected_session_id}")
            st.success("Session updated.")
            st.rerun()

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
        render_brand_dataframe(
            sessions_df[["client_name", "team_name", "session_name", "session_code", "session_date", "participant_count", "min_participants"]].rename(
                columns={
                    "client_name": "Client",
                    "team_name": "Team",
                    "session_name": "Session",
                    "session_code": "Code",
                    "session_date": "Date",
                    "participant_count": "Participants",
                    "min_participants": "Minimum",
                }
            )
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
        if session_answers.empty:
            st.info("This session has no completed scans yet.")
            st.stop()
        if int(session_meta.get("participant_count", 0)) < int(sessions_df.loc[sessions_df["id"] == selected_session_id, "min_participants"].iloc[0]):
            st.warning("This session has fewer completed participants than the configured reporting threshold.")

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

elif page == "Data export":
    st.header("Data export")
    sessions_df = load_sessions()
    answers_df = load_answers()
    if sessions_df.empty or answers_df.empty:
        st.info("No scans have been completed yet.")
    else:
        st.markdown("### Sessions")
        render_brand_dataframe(sessions_df)
        st.download_button("Download sessions CSV", sessions_df.to_csv(index=False).encode("utf-8"), "qa_scan_light_sessions.csv", "text/csv")
        st.markdown("### Answers")
        render_brand_dataframe(answers_df)
        st.download_button("Download answers CSV", answers_df.to_csv(index=False).encode("utf-8"), "qa_scan_light_answers.csv", "text/csv")
        log_event(user["username"], "view_export", "Opened data export page")

else:
    st.header("Audit log")
    audit_df = load_audit_log()
    if audit_df.empty:
        st.info("No audit events yet.")
    else:
        render_brand_dataframe(audit_df)
        st.download_button("Download audit CSV", audit_df.to_csv(index=False).encode("utf-8"), "qa_scan_light_audit.csv", "text/csv")
