from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import requests
from fuzzywuzzy import fuzz
import re
from config import BASE_URL, RECORDS_ENDPOINT, get_auth_headers



def fetch_issue_details(record_id, token):
    """Fetch complete details for a given issue ID."""
    url = f"{BASE_URL}/api/v1/Issue/{record_id}"
    headers = get_auth_headers(token)
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        return response.json().get("data", {})
    except requests.exceptions.RequestException:
        return {}


def fetch_all_records(token):
    """Fetch all records and enrich them with detailed issue data."""
    url = f"{BASE_URL}{RECORDS_ENDPOINT}"
    headers = get_auth_headers(token)
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        results = response.json().get("data", {}).get("result", [])
        enriched_records = []

        for record in results:
            record_id = record.get("id") or record.get("_id")
            if not record_id:
                continue

            detailed = fetch_issue_details(record_id, token)
            if not detailed:
                continue

            consultant_txn = detailed.get("consultantTransaction", {})

            enriched_records.append({
                "title": detailed.get("title", "N/A"),
                "details": detailed.get("details", "N/A"),
                "lessonLearnt": detailed.get("lessonLearnt", "N/A"),
                "risk_type": detailed.get("typeDescription", "N/A"),
                "transaction": consultant_txn.get("transactionName", "N/A"),
                "portfolio": consultant_txn.get("portfolioName", "N/A"),
                "sector": consultant_txn.get("sector", "N/A"),
            })

        return enriched_records

    except requests.exceptions.RequestException as e:
        print(f"Error fetching records: {e}")
        return []


def preprocess_query(query):
    """Extract relevant keywords from the query."""
    query = query.lower()
    stopwords = [
        "show", "me", "all", "the", "lessons", "learnt", "about", "in", "for",
        "risk", "issue", "mitigant", "mitigants", "risk issues", "record",
        "records", "lesson", "risks", "issues", "please", "can", "you", "display",
        "client", "sector", "counter-party", "counter", "party"
    ]
    return [w for w in re.findall(r'\w+', query) if w not in stopwords]


def semantic_search(records, query):
    """Fuzzy search over all fields."""
    keywords = preprocess_query(query)
    matches = []

    for record in records:
        combined_text = " ".join([
            record.get("title", ""),
            record.get("details", ""),
            record.get("lessonLearnt", ""),
            record.get("risk_type", ""),
            record.get("transaction", ""),
            record.get("portfolio", ""),
            record.get("sector", ""),
        ]).lower()

        if not keywords:
            continue

        score = max(fuzz.partial_ratio(word, combined_text) for word in keywords)
        if score > 60:
            matches.append(record)

    return matches


app = FastAPI(
    title="LUAN AI Bot API",
    description="LUAN – Infracredit’s AI Bot for lessons learnt API",
    version="1.0.0"
)

# Enable secure access from web/mobile (CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Bearer token authentication
security = HTTPBearer()


@app.get("/")
async def greet_user():
    """Greeting message like the console version."""
    return {
        "Hi, my name is LUAN Infracredit’s AI Bot."
    }


@app.get("/api/v1/records")
async def get_all_records(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Fetch and return all available records."""
    token = credentials.credentials
    records = fetch_all_records(token)

    if not records:
        raise HTTPException(status_code=404, detail="No records found from API.")
    return {"count": len(records), "data": records}


@app.get("/api/v1/search")
async def search_lessons(query: str, credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Perform a semantic search across all lessons."""
    token = credentials.credentials
    records = fetch_all_records(token)

    if not records:
        raise HTTPException(status_code=404, detail="No data found to search.")

    matches = semantic_search(records, query)
    if not matches:
        return {"message": f"No matching lessons found for query: '{query}'."}

    return {
        "query": query,
        "matches_count": len(matches),
        "results": matches
    }


def display_lessons(matches):
    """Display formatted results in CLI."""
    if not matches:
        print("\nSorry, I couldn’t find any matching lessons for your search.\n")
        return

    print(f"\nI found {len(matches)} matching record(s):\n")
    for i, record in enumerate(matches, start=1):
        print(f"{i}. Title: {record.get('title', 'N/A')}")
        print(f"   Portfolio: {record.get('portfolio', 'N/A')}")
        print(f"   Sector: {record.get('sector', 'N/A')}")
        print(f"   Transaction: {record.get('transaction', 'N/A')}")
        print(f"   Risk Type: {record.get('risk_type', 'N/A')}\n")
        print(f"   Issue Title: {record.get('title', 'N/A')}")
        print(f"   Issue Details: {record.get('details', 'N/A')}")
        print(f"   Lesson Learnt: {record.get('lessonLearnt', 'N/A')}")
        print("-" * 100)
    print()


def lesson_bot():
    """Interactive terminal mode (unchanged)."""
    print("Hi, my name is LUAN — Infracredit’s AI Bot.")
    print("How can I be of help to you today?\n")
    print("You can ask me things like:")
    print("  → Tell me all the Risk issues and mitigants for Counter-Party Pirano Energy")
    print("  → List all the Risk issues and mitigants for sector Clean Energy")
    print("  → Show me all the Risk issues and mitigants for Market Risk")
    print("\nType 'exit' anytime to quit.\n")

    token = input("Enter your API token: ").strip()
    records = fetch_all_records(token)
    if not records:
        print("No data found. Exiting bot.")
        return

    while True:
        query = input("You: ").strip()
        if query.lower() in ["exit", "quit", "bye"]:
            print("Goodbye! Greetings from LUAN.")
            break

        results = semantic_search(records, query)
        display_lessons(results)


if __name__ == "__main__":
    lesson_bot()
