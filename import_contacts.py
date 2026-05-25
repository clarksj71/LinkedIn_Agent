import pandas as pd
import json
from pathlib import Path
from datetime import datetime

# ============================================================
# FILE PATHS
# ============================================================

EXCEL_FILE = r"C:\Users\clark\PycharmProjects\LinkedIn_Agent\Connections.xlsx"
OUTPUT_FILE = "contacts.json"

# ============================================================
# LOAD EXCEL
# ============================================================

print("\nLOADING EXCEL FILE...\n")

df = pd.read_excel(EXCEL_FILE)

print("COLUMNS FOUND:")
print(df.columns.tolist())

# ============================================================
# COLUMN DETECTION
# ============================================================

def find_column(possible_names):
    for col in df.columns:
        for name in possible_names:
            if name.lower() in col.lower():
                return col
    return None


first_name_col = find_column(["first name", "firstname"])
last_name_col = find_column(["last name", "lastname"])
full_name_col = find_column(["full name", "name"])

url_col = find_column([
    "linkedin",
    "profile",
    "url"
])

company_col = find_column([
    "company",
    "organization"
])

title_col = find_column([
    "title",
    "position",
    "job"
])

# NEW: CONNECTION DATE DETECTION
connection_date_col = find_column([
    "connected on",
    "connection date",
    "date connected",
    "connected"
])

print("\nMAPPED COLUMNS:")
print("First Name:", first_name_col)
print("Last Name:", last_name_col)
print("Full Name:", full_name_col)
print("LinkedIn URL:", url_col)
print("Company:", company_col)
print("Title:", title_col)
print("Connection Date:", connection_date_col)

# ============================================================
# HELPERS
# ============================================================

def clean_str(value):
    if pd.isna(value) or value is None:
        return ""

    s = str(value).strip()

    return "" if s.lower() == "nan" else s


def build_full_name(first_name, last_name, fallback_full):
    """
    Priority:
    1. first + last
    2. fallback full name
    """

    first = clean_str(first_name)
    last = clean_str(last_name)
    fallback = clean_str(fallback_full)

    if first or last:
        return " ".join([first, last]).strip()

    return fallback


def normalize_date(value):
    """
    Converts Excel / string / NaN into YYYY-MM-DD
    """

    if pd.isna(value) or value == "" or value is None:
        return ""

    try:
        # pandas timestamp
        if isinstance(value, pd.Timestamp):
            return value.strftime("%Y-%m-%d")

        # generic parse
        return pd.to_datetime(value).strftime("%Y-%m-%d")

    except Exception:
        return ""

# ============================================================
# BUILD CONTACT LIST
# ============================================================

contacts = []

for _, row in df.iterrows():

    # --------------------------------------------------------
    # NAME BUILDING
    # --------------------------------------------------------

    first_name = row[first_name_col] if first_name_col else ""
    last_name = row[last_name_col] if last_name_col else ""
    fallback_name = row[full_name_col] if full_name_col else ""

    full_name = build_full_name(
        first_name,
        last_name,
        fallback_name
    )

    full_name = clean_str(full_name)

    if not full_name:
        continue

    # --------------------------------------------------------
    # BASIC FIELDS
    # --------------------------------------------------------

    linkedin_url = clean_str(row[url_col]) if url_col else ""
    company = clean_str(row[company_col]) if company_col else ""
    title = clean_str(row[title_col]) if title_col else ""

    # --------------------------------------------------------
    # LAST CONTACTED LOGIC (IMPORTANT UPGRADE)
    #
    # PRIORITY:
    # 1. explicit last_contacted field
    # 2. LinkedIn connection date
    # 3. blank
    # --------------------------------------------------------

    existing_last_contacted = normalize_date(
        row.get("last_contacted", "")
    )

    connection_date = normalize_date(
        row[connection_date_col]
    ) if connection_date_col else ""

    last_contacted = (
        existing_last_contacted
        or connection_date
    )

    # --------------------------------------------------------
    # TIMES CONTACTED
    # --------------------------------------------------------

    if "times_contacted" in df.columns:
        try:
            times_contacted = int(row.get("times_contacted", 0))
        except:
            times_contacted = 0
    else:
        times_contacted = 0

    # --------------------------------------------------------
    # CONTACT RECORD
    # --------------------------------------------------------

    contact = {

        # BACKWARD COMPATIBILITY
        "name": full_name.split(" ")[0] if full_name else "",

        # CANONICAL IDENTITY
        "full_name": full_name,

        "linkedin_url": linkedin_url,

        "company": company,
        "title": title,

        # CRM STATE
        "last_contacted": last_contacted,

        "times_contacted": times_contacted,

        "status": "active"
    }

    contacts.append(contact)

print(f"\nTOTAL CONTACTS IMPORTED: {len(contacts)}")

# ============================================================
# SAVE JSON
# ============================================================

with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(contacts, f, indent=2)

print(f"\nSAVED TO: {OUTPUT_FILE}")
print("\nIMPORT COMPLETE.")