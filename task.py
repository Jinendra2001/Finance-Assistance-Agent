from crewai import Task

from agents import financial_analyst, verifier, investment_advisor, risk_assessor
from tools import pdf_search_tool

verification = Task(
    description=(
        "Read the uploaded financial document and verify its legitimacy.\n"
        "1. Confirm the document contains structured financial data (income statement, "
        "balance sheet, cash flow statement, or similar).\n"
        "2. Identify the reporting entity, document type, and reporting period.\n"
        "3. Flag any missing sections or data quality issues that could affect analysis."
    ),
    expected_output=(
        "A verification summary with:\n"
        "- Document type (e.g., 10-K, 10-Q, earnings update)\n"
        "- Reporting entity and period\n"
        "- Confirmation of key financial sections present\n"
        "- Any data quality warnings"
    ),
    agent=verifier,
    tools=[pdf_search_tool],
    async_execution=False,
)

analyze_financial_document = Task(
    description=(
        "Using the verified financial document, perform a thorough financial analysis "
        "to address the user's query: {query}\n"
        "1. Extract key financial metrics: revenue, net income, EPS, margins, debt levels, "
        "and cash flow figures.\n"
        "2. Identify year-over-year or quarter-over-quarter trends.\n"
        "3. Calculate or note important ratios (P/E, debt-to-equity, current ratio, etc.) "
        "where data is available.\n"
        "4. Summarize the company's financial health based on the data."
    ),
    expected_output=(
        "A structured financial analysis containing:\n"
        "- Key financial metrics with actual figures from the document\n"
        "- Trend analysis (growth rates, margin changes)\n"
        "- Financial ratios with interpretation\n"
        "- Overall financial health assessment\n"
        "- Direct answers to the user's specific query"
    ),
    agent=financial_analyst,
    tools=[pdf_search_tool],
    async_execution=False,
)

investment_analysis = Task(
    description=(
        "Based on the financial analysis above, develop investment recommendations "
        "relevant to the user's query: {query}\n"
        "1. Assess the company's valuation relative to its fundamentals and sector peers.\n"
        "2. Identify growth catalysts and headwinds from the financial data.\n"
        "3. Provide actionable recommendations for conservative, moderate, and aggressive "
        "investor profiles.\n"
        "4. Support every recommendation with specific data points from the analysis."
    ),
    expected_output=(
        "Investment recommendations including:\n"
        "- Valuation assessment (undervalued / fairly valued / overvalued)\n"
        "- Key growth drivers and concerns, each tied to document data\n"
        "- Tiered recommendations by risk tolerance\n"
        "- Suggested position sizing guidance\n"
        "- Disclaimer that this is informational and not personal financial advice"
    ),
    agent=investment_advisor,
    async_execution=False,
)

risk_assessment = Task(
    description=(
        "Evaluate the risks associated with the company and its financial position "
        "as revealed by the document analysis. User's query for context: {query}\n"
        "1. Identify market risks (sector trends, competition, macro factors).\n"
        "2. Assess credit and liquidity risks from balance sheet data.\n"
        "3. Note operational risks mentioned or implied in the document.\n"
        "4. Rate each risk by severity and likelihood.\n"
        "5. Propose concrete mitigation strategies for each identified risk."
    ),
    expected_output=(
        "A structured risk report with:\n"
        "- Risk matrix (severity x likelihood) for each identified risk\n"
        "- Market risk analysis with supporting data\n"
        "- Credit/liquidity risk assessment based on actual ratios\n"
        "- Operational risk factors\n"
        "- Specific mitigation strategies for each risk\n"
        "- Overall risk rating (Low / Moderate / High / Very High)"
    ),
    agent=risk_assessor,
    async_execution=False,
)