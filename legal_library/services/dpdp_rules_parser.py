
import re
import pymupdf


RULE_HEADINGS = {
    "1": "Short title and commencement",
    "2": "Definitions",
    "3": "Notice given by Data Fiduciary to Data Principal",
    "4": "Registration and obligations of Consent Manager",
    "5": "Processing of personal data for provision or issue of subsidy, benefit, service, certificate, licence or permit by State and its instrumentalities",
    "6": "Reasonable security safeguards",
    "7": "Intimation of personal data breach",
    "8": "Time period for specified purpose to be deemed as no longer being served",
    "9": "Contact information of person to answer questions about processing",
    "10": "Verifiable consent for processing of personal data of child",
    "11": "Verifiable consent for processing of personal data of person with disability who has lawful guardian",
    "12": "Exemptions from certain obligations applicable to processing of personal data of child",
    "13": "Additional obligations of Significant Data Fiduciary",
    "14": "Rights of Data Principals",
    "15": "Transfer of personal data outside the territory of India",
    "16": "Exemption from Act for research, archiving or statistical purposes",
    "17": "Appointment of Chairperson and other Members",
    "18": "Salary, allowances and other terms and conditions of service of Chairperson and other Members",
    "19": "Procedure for meetings of Board and authentication of its orders, directions and instruments",
    "20": "Functioning of Board as digital office",
    "21": "Terms and conditions of appointment and service of officers and employees of Board",
    "22": "Appeal to Appellate Tribunal",
    "23": "Calling for information from Data Fiduciary or intermediary",
}


SCHEDULE_HEADINGS = {
    "SCHEDULE-1": "First Schedule — Conditions and obligations of Consent Manager",
    "SCHEDULE-2": "Second Schedule — Standards for processing of personal data",
    "SCHEDULE-3": "Third Schedule — Time period for specified Data Fiduciaries",
    "SCHEDULE-4": "Fourth Schedule — Exemptions relating to personal data of children",
    "SCHEDULE-5": "Fifth Schedule — Terms and conditions of service of Chairperson and other Members",
    "SCHEDULE-6": "Sixth Schedule — Terms and conditions of service of Board officers and employees",
    "SCHEDULE-7": "Seventh Schedule — Purposes and authorised persons",
}


def detect_schedule(line):

    schedule_names = {
        "FIRST": "SCHEDULE-1",
        "SECOND": "SCHEDULE-2",
        "THIRD": "SCHEDULE-3",
        "FOURTH": "SCHEDULE-4",
        "FIFTH": "SCHEDULE-5",
        "SIXTH": "SCHEDULE-6",
        "SEVENTH": "SCHEDULE-7",
    }

    match = re.match(
        r"^\s*(FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH)\s+SCHEDULE\s*$",
        line.strip(),
        re.IGNORECASE
    )

    if match:
        return schedule_names[match.group(1).upper()]

    return None


def detect_rule_start(line):

    match = re.match(
        r"^\s*(\d{1,2})\.\s*(?=[A-Z])",
        line
    )

    if match:
        rule_number = match.group(1)

        if rule_number in RULE_HEADINGS:
            return rule_number

    return None


def extract_english_pages(pdf_path):
    """
    Extract English Gazette pages 24–41.
    """

    document = pymupdf.open(pdf_path)
    pages = []

    try:
        for page_index in range(23, 41):

            page = document[page_index]

            pages.append({
                "page_number": page_index + 1,
                "text": page.get_text("text"),
            })

    finally:
        document.close()

    return pages


def clean_gazette_lines(text):
    """
    Remove Gazette headers, page numbers,
    Hindi headers and publication metadata.
    """

    cleaned_lines = []

    for line in text.splitlines():

        # Stop at publication footer.
        if (
            "Uploaded by Dte. of Printing" in line
            or "Published by the Controller of Publications" in line
        ):
            break

        stripped = line.strip()

        if not stripped:
            continue

        # Remove page numbers.
        if stripped.isdigit():
            continue

        # Remove English Gazette headers.
        if "THE GAZETTE OF INDIA" in stripped:
            continue

        if "EXTRAORDINARY" in stripped:
            continue

        if "PART II" in stripped and "SEC. 3" in stripped:
            continue

        # Remove Hindi Gazette headers.
        if stripped.startswith("[भाग"):
            continue

        if "भारत का रािपत्र" in stripped:
            continue

        # Remove publication metadata.
        if stripped.startswith("[F. No."):
            continue

        if stripped.startswith("AJIT KUMAR"):
            continue

        if stripped.startswith("Uploaded by Dte. of Printing"):
            continue

        if stripped.startswith("Digitally signed by"):
            continue

        if stripped.startswith("Date: 2025."):
            continue

        cleaned_lines.append(stripped)

    return cleaned_lines


def extract_dpdp_rules_and_schedules(pdf_path):
    """
    Extract Rules 1–23 and Schedules 1–7.

    Returns a list of dictionaries containing:
    section_number, heading, full_text,
    page_start, page_end and is_omitted.
    """

    pages = extract_english_pages(pdf_path)

    records = []

    current_record = None
    inside_schedules = False

    def save_current_record():

        if current_record is None:
            return

        full_text = "\n".join(
            current_record["text_lines"]
        ).strip()

        if not full_text:
            raise ValueError(
                f"Empty content: {current_record['section_number']}"
            )

        records.append({
            "section_number": current_record["section_number"],
            "heading": current_record["heading"],
            "full_text": full_text,
            "page_start": current_record["page_start"],
            "page_end": current_record["page_end"],
            "is_omitted": False,
        })

    for page in pages:

        page_number = page["page_number"]

        lines = clean_gazette_lines(page["text"])

        for line in lines:

            schedule_number = detect_schedule(line)

            if schedule_number:

                inside_schedules = True

                save_current_record()

                current_record = {
                    "section_number": schedule_number,
                    "heading": SCHEDULE_HEADINGS[schedule_number],
                    "page_start": page_number,
                    "page_end": page_number,
                    "text_lines": [line],
                }

                continue

            if not inside_schedules:

                rule_number = detect_rule_start(line)

                if rule_number:

                    save_current_record()

                    current_record = {
                        "section_number": rule_number,
                        "heading": RULE_HEADINGS[rule_number],
                        "page_start": page_number,
                        "page_end": page_number,
                        "text_lines": [line],
                    }

                    continue

            if current_record is not None:

                current_record["text_lines"].append(line)

                current_record["page_end"] = page_number

    save_current_record()

    return records
