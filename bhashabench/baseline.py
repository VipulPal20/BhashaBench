"""Simple, intentionally limited extraction baseline. No access to labels."""
import json
import re
import unicodedata

STATES = {
    "UP": "Uttar Pradesh", "MP": "Madhya Pradesh", "MH": "Maharashtra",
    "KA": "Karnataka", "RJ": "Rajasthan", "DL": "Delhi", "TN": "Tamil Nadu",
    "WB": "West Bengal", "GJ": "Gujarat", "HR": "Haryana", "PB": "Punjab",
    "BR": "Bihar", "TS": "Telangana", "KL": "Kerala", "UK": "Uttarakhand",
    "OD": "Odisha",
}


def extract(text):
    text = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)
    pins = re.findall(r"(?<![0-9])([1-9][0-9]{2})[ -]?([0-9]{3})(?![0-9])", text)
    units = re.findall(r"\b(?:flat|house|unit|ghar|फ्लैट)\s*(?:no\.?|number|नंबर)?[ :#-]*([a-z]?-?\d+[a-z]?)", text, re.I)
    parts = [s.strip() for s in re.split(r"[,\n]", text)]
    city = parts[2] if len(parts) > 2 else ""
    state = ""
    for code, name in STATES.items():
        if re.search(rf"\b{name}\b", text, re.I) or re.search(rf"\b{code}\b", text):
            state = name
            city = re.split(rf"\s+\(?(?:{name}|{code})\b", city, flags=re.I)[0]
            break
    def labeled(label, default):
        match = re.search(rf"\b{label}[: ]+([a-z ]+)", text, re.I)
        return match.group(1).strip() if match else default

    return json.dumps(dict(flat=units[-1] if units else "", locality=labeled("area", parts[1] if len(parts)>1 else ""),
                           city=labeled("city", city), state=state,
                           pincode="".join(pins[-1]) if pins else ""))
