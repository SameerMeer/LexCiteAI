from collections import Counter

from legal_library.services.dpdp_rules_parser import (
    extract_dpdp_rules_and_schedules,
)

pdf_path = r"media\legal_documents\DPDP_Rules_2025.pdf"

records = extract_dpdp_rules_and_schedules(pdf_path)

print("\nLEXCITEAI - DPDP RULES PARSER VALIDATION")
print("=" * 50)

print("TOTAL RECORDS:", len(records))

rule_records = [
    record for record in records
    if record["section_number"].isdigit()
]

schedule_records = [
    record for record in records
    if record["section_number"].startswith("SCHEDULE-")
]

print("TOTAL RULES:", len(rule_records))
print("TOTAL SCHEDULES:", len(schedule_records))

print("\nEXTRACTED RECORDS")
print("-" * 50)

for record in records:
    print(
        record["section_number"],
        "|",
        record["heading"],
        "| Pages:",
        record["page_start"],
        "-",
        record["page_end"],
        "| Characters:",
        len(record["full_text"]),
    )

expected_rules = [str(i) for i in range(1, 24)]

expected_schedules = [
    f"SCHEDULE-{i}" for i in range(1, 8)
]

actual_numbers = [
    record["section_number"] for record in records
]

duplicates = [
    number for number, count in Counter(actual_numbers).items()
    if count > 1
]

missing_rules = set(expected_rules) - set(actual_numbers)
missing_schedules = set(expected_schedules) - set(actual_numbers)

empty_records = [
    record["section_number"]
    for record in records
    if not record["full_text"].strip()
]

print("\nVALIDATION RESULTS")
print("-" * 50)
print("MISSING RULES:", missing_rules)
print("MISSING SCHEDULES:", missing_schedules)
print("DUPLICATES:", duplicates)
print("EMPTY RECORDS:", empty_records)

print(
    "TOTAL CHARACTER COUNT:",
    sum(len(record["full_text"]) for record in records)
)

if (
    len(records) == 30
    and len(rule_records) == 23
    and len(schedule_records) == 7
    and not missing_rules
    and not missing_schedules
    and not duplicates
    and not empty_records
):
    print("\nRESULT: ALL STRUCTURAL CHECKS PASSED")
else:
    print("\nRESULT: VALIDATION FAILED")