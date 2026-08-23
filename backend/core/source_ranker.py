# Source reliability constants — used during ingestion and retrieval
# Lower rank = higher trust. Sources are applied in ascending rank order.

RELIABILITY_RANKS = {
    "agreement": 1,    # Signed customer agreements — always override general policy
    "policy": 2,       # Current support policy v3
    "sop": 3,          # Current SOP + Product Operations Guide
    "guide": 3,        # Same level as SOP
    "deprecated": 4,   # Old policy v2 — indexed but flagged, never authoritative
    "historical": 5,   # Historical ticket resolutions — context only, may be wrong
}

SOURCE_STATUS = {
    "agreement": "current",
    "policy": "current",
    "sop": "current",
    "guide": "current",
    "deprecated": "deprecated",
    "historical": "historical",
}

RANK_LABELS = {
    1: "HIGH",       # Customer agreement
    2: "HIGH",       # Current policy
    3: "MEDIUM",     # SOP / guide
    4: "DEPRECATED", # Old policy
    5: "HISTORICAL", # Ticket history
}

RANK_DESCRIPTIONS = {
    1: "Signed customer agreement — takes precedence over all other sources",
    2: "Current support policy — authoritative for all customers",
    3: "Current SOP / Product guide — operational guidance",
    4: "DEPRECATED policy — superseded, do not use for current requests",
    5: "Historical ticket resolution — context only, may contain incorrect guidance",
}

# File → source_type mapping
FILE_SOURCE_TYPES = {
    "01_Support_Policy_v3_CURRENT.pdf": "policy",
    "02_Support_Policy_v2_DEPRECATED.pdf": "deprecated",
    "03_Cancellation_and_Service_Credit_SOP_v4.pdf": "sop",
    "04_Product_Operations_Guide_and_Known_Issues.pdf": "guide",
    "05_Northstar_Logistics_Enterprise_Agreement.pdf": "agreement",
    "06_LumenWorks_Service_Agreement.pdf": "agreement",
}

# Account scope for agreement files
FILE_ACCOUNT_SCOPE = {
    "05_Northstar_Logistics_Enterprise_Agreement.pdf": "ACCT-001",
    "06_LumenWorks_Service_Agreement.pdf": "ACCT-002",
}
