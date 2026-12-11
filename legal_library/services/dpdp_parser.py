
import re

from legal_library.services.pdf_parser import extract_pdf_pages


DPDP_HEADINGS = {
    "1": "Short title and commencement",
    "2": "Definitions",
    "3": "Application of Act",
    "4": "Grounds for processing personal data",
    "5": "Notice",
    "6": "Consent",
    "7": "Certain legitimate uses",
    "8": "General obligations of Data Fiduciary",
    "9": "Processing of personal data of children",
    "10": "Additional obligations of Significant Data Fiduciary",
    "11": "Right to access information about personal data",
    "12": "Right to correction and erasure of personal data",
    "13": "Right of grievance redressal",
    "14": "Right to nominate",
    "15": "Duties of Data Principal",
    "16": "Processing of personal data outside India",
    "17": "Exemptions",
    "18": "Establishment of Board",
    "19": "Composition and qualifications for appointment of Chairperson and Members",
    "20": "Salary, allowances payable to and term of office",
    "21": "Disqualifications for appointment and continuation as Chairperson and Members of Board",
    "22": "Resignation by Members and filling of vacancy",
    "23": "Proceedings of Board",
    "24": "Officers and employees of Board",
    "25": "Members and officers to be public servants",
    "26": "Powers of Chairperson",
    "27": "Powers and functions of Board",
    "28": "Procedure to be followed by Board",
    "29": "Appeal to Appellate Tribunal",
    "30": "Orders passed by Appellate Tribunal to be executable as decree",
    "31": "Alternate dispute resolution",
    "32": "Voluntary undertaking",
    "33": "Penalties",
    "34": "Crediting sums realised by way of penalties to Consolidated Fund of India",
    "35": "Protection of action taken in good faith",
    "36": "Power to call for information",
    "37": "Power of Central Government to issue directions",
    "38": "Consistency with other laws",
    "39": "Bar of jurisdiction",
    "40": "Power to make rules",
    "41": "Laying of rules and certain notifications",
    "42": "Power to amend Schedule",
    "43": "Power to remove difficulties",
    "44": "Amendments to certain Acts",
}


CHAPTER_CAPTIONS = {
    "PRELIMINARY",
    "OBLIGATIONS OF DATA FIDUCIARY",
    "RIGHTS AND DUTIES OF DATA PRINCIPAL",
    "SPECIAL PROVISIONS",
    "DATA PROTECTION BOARD OF INDIA",
    "POWERS, FUNCTIONS AND PROCEDURE TO BE FOLLOWED BY BOARD",
    "APPEAL AND ALTERNATE DISPUTE RESOLUTION",
    "PENALTIES AND ADJUDICATION",
    "MISCELLANEOUS",
}


def clean_dpdp_section_text(section_number, lines):
    """
    Remove standalone statutory heading lines and Gazette metadata
    without deleting words that occur in substantive provisions.
    """

    text_lines = [str(line).strip() for line in lines]

    # Section 1 heading is printed after its provision.
    if section_number == "1":
        text = "\n".join(text_lines)

        text = re.split(
            r"Short\s+title\s+and\s+commencement\.?",
            text,
            maxsplit=1,
            flags=re.IGNORECASE
        )[0]

        return text.strip()

    heading = DPDP_HEADINGS.get(section_number)

    # Remove a heading only when it occupies an entire line.
    # Never remove heading words from substantive legal text.
    if heading:
        text_lines = [
            line
            for line in text_lines
            if line.casefold() != heading.casefold()
        ]

    return "\n".join(text_lines).strip()


def extract_dpdp_sections(pdf_path):
    """
    Extract Sections 1–44 from the DPDP Act PDF.

    Pages 1–20 contain the sections.
    Page 21 contains the Schedule and is excluded.
    """

    pages = extract_pdf_pages(
        pdf_path,
        min_font_size=None
    )

    sections = []
    current_section = None
    expected_number = 1

    def save_current_section():

        if current_section is None:
            return

        current_section["full_text"] = clean_dpdp_section_text(
            current_section["section_number"],
            current_section.pop("text_lines")
        )

        sections.append(current_section.copy())

    for page in pages:

        page_number = page["page_number"]

        # Exclude the Schedule.
        if page_number > 20:
            break

        lines = [
            line.strip()
            for line in page["text"].splitlines()
            if line.strip()
        ]

        for line in lines:

            upper_line = line.upper()

            # Remove standalone page numbers.
            if line == str(page_number):
                continue

            # Remove repeated Gazette publication headers.
            if (
                "THE GAZETTE OF INDIA" in upper_line
                or upper_line.startswith("[PART II")
                or upper_line.startswith("SEC. 1]")
                or upper_line in {
                    "EXTRAORDINARY",
                    "PUBLISHED BY AUTHORITY",
                    "MINISTRY OF LAW AND JUSTICE",
                    "(LEGISLATIVE DEPARTMENT)",
                }
                or "REGISTERED NO." in upper_line
                or "CG-DL-" in upper_line
                or "XXXGID" in upper_line
            ):
                continue

            # Remove Gazette metadata from page 1.
            if page_number == 1 and (
                "AUGUST 11, 2023" in upper_line
                or "PRESIDENT" in upper_line
                or "SEPARATE PAGING" in upper_line
                or "NEW DELHI" in upper_line
                or "PUBLISHED" in upper_line
                or line == "vlk/kkj.k"
            ):
                continue

            # Chapter labels and chapter captions.
            if re.match(
                r"^CHAPTER\s+[IVXLC]+$",
                line,
                re.IGNORECASE
            ):
                continue

            if upper_line in CHAPTER_CAPTIONS:
                continue

            # Detect only the next expected section number.
            section_match = re.match(
                rf"^\s*{expected_number}\.\s+",
                line
            )

            if section_match:

                save_current_section()

                section_number = str(expected_number)

                current_section = {
                    "section_number": section_number,
                    "heading": DPDP_HEADINGS[section_number],
                    "full_text": "",
                    "page_start": page_number,
                    "page_end": page_number,
                    "is_omitted": False,
                    "text_lines": [line],
                }

                expected_number += 1
                continue

            # Collect provision text, including page continuations.
            if current_section is not None:
                current_section["text_lines"].append(line)
                current_section["page_end"] = page_number

    save_current_section()

    # Do not silently accept incomplete extraction.
    if len(sections) != 44:
        raise ValueError(
            f"Expected 44 DPDP sections, but extracted {len(sections)}."
        )

    actual_numbers = [
        section["section_number"]
        for section in sections
    ]

    expected_numbers = [
        str(number)
        for number in range(1, 45)
    ]

    if actual_numbers != expected_numbers:
        raise ValueError(
            "DPDP section sequence validation failed."
        )

    return sections
