from legal_library.services.dpdp_rules_parser import (
    detect_schedule,
    detect_rule_start,
)

test_lines = [
    "1. Short title and commencement",
    "2. Definitions",
    "10. Verifiable consent for processing of personal data of child",
    "17.Appointment of Chairperson and other Members",
    "23. Calling for information from Data Fiduciary or intermediary",
    "1. Some numbered schedule entry",
    "(1) The Central Government shall...",
    "FIRST SCHEDULE",
]

print("RULE DETECTION TEST")

for line in test_lines:
    print(line, "->", detect_rule_start(line))