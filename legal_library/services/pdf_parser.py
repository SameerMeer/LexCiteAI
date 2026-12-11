
import pymupdf
import re


# ============================================================
# 1. EXTRACT TEXT FROM PDF
# ============================================================

def extract_pdf_pages(pdf_path, min_font_size=10.0):
    """
    Extract text from PDF pages.

    Args:
        pdf_path: Path to the PDF document.
        min_font_size: Minimum font size to retain.
                       Use None to retain all font sizes.

    Returns:
        List of dictionaries containing page numbers and text.
    """

    document = pymupdf.open(pdf_path)

    pages = []

    try:
        for page_index, page in enumerate(document):

            page_data = page.get_text("dict")

            extracted_lines = []

            for block in page_data["blocks"]:

                if "lines" not in block:
                    continue

                for line in block["lines"]:

                    line_parts = []

                    for span in line["spans"]:

                        # Apply font-size filtering only when configured.
                        if (
                            min_font_size is not None
                            and span["size"] < min_font_size
                        ):
                            continue

                        line_parts.append(span["text"])

                    line_text = "".join(line_parts).strip()

                    if line_text:
                        extracted_lines.append(line_text)

            pages.append({
                "page_number": page_index + 1,
                "text": "\n".join(extracted_lines)
            })

    finally:
        document.close()

    return pages


# ============================================================
# 2. DETECT SECTION START
# ============================================================

def detect_section_start(line):
    """
    Detect section headings.

    Supported examples:

    1. 1. Short title
    2. 3A. Electronic signature
    3. 3[3A. Electronic signature
    4. 2[10A. Validity of contracts
    5. 20.[Omitted.]
    6. 91.[Amendment of Act 45 of 1860.]
    """

    pattern = re.compile(
        r"^\s*(?:\d+(?=\s*\[)\s*)?\[?"
        r"(\d+[A-Z]?)\.\s*"
    )

    return pattern.match(line)


# ============================================================
# 3. EXTRACT SECTION HEADINGS
# ============================================================

def extract_section_headings(pages, start_page=7, end_page=37):
    """
    Extract section numbers and headings.

    Handles:
    - Normal headings
    - Amendment prefixes
    - Multi-line headings
    - Omitted provisions
    - Section boundaries

    Page range is configurable for each document.
    """

    sections = []

    heading_separator = re.compile(r"\.\s*[–—-]")

    for page in pages:

        # Use the configured page range.
        if not start_page <= page["page_number"] <= end_page:
            continue

        lines = [
            line.strip()
            for line in page["text"].splitlines()
            if line.strip()
        ]

        i = 0

        while i < len(lines):

            match = detect_section_start(lines[i])

            if not match:
                i += 1
                continue

            section_number = match.group(1)

            combined = lines[i]

            start_line = i
            j = i + 1

            # Join heading continuation lines.
            # Never cross into another section or chapter.
            while (
                j < len(lines)
                and j <= start_line + 2
                and not detect_section_start(lines[j])
                and not lines[j].startswith("CHAPTER ")
            ):

                # Stop after finding the heading separator.
                if heading_separator.search(combined):
                    break

                combined += " " + lines[j]

                j += 1

            # ------------------------------------------------
            # CHECK FOR OMITTED PROVISIONS
            # ------------------------------------------------

            is_omitted = bool(
                re.search(
                    r"\bomitted by\b|\[\s*omitted\s*\]",
                    combined,
                    re.IGNORECASE
                )
            )

            if is_omitted:

                omitted_match = re.search(
                    r"\[([^\]]+)\]",
                    combined[match.end():]
                )

                if omitted_match:

                    heading = omitted_match.group(1).strip()

                    heading = heading.rstrip(".")

                else:

                    heading = "Omitted provision"

                sections.append({
                    "section_number": section_number,
                    "heading": heading,
                    "page_start": page["page_number"],
                    "is_omitted": True,
                    "omission_note": combined
                })

                i = j

                continue

            # ------------------------------------------------
            # EXTRACT ACTIVE SECTION HEADING
            # ------------------------------------------------

            separator = heading_separator.search(combined)

            if separator:

                heading = combined[
                    match.end():separator.start()
                ].strip()

                sections.append({
                    "section_number": section_number,
                    "heading": heading,
                    "page_start": page["page_number"],
                    "is_omitted": False,
                    "omission_note": ""
                })

                i = j

            else:

                i += 1

    return sections


# ============================================================
# 4. EXTRACT COMPLETE SECTION TEXT
# ============================================================

def extract_full_sections(pages, start_page=7, end_page=37):
    """
    Extract complete statutory provisions.

    Each section contains:
    - Section number
    - Heading
    - Complete provision text
    - Starting PDF page
    - Ending PDF page
    - Omitted provision status

    Text continues until the next detected section.

    Page range is configurable for each document.
    """

    # First, obtain the validated heading inventory.
    heading_records = extract_section_headings(
        pages,
        start_page=start_page,
        end_page=end_page
    )

    # Create a lookup using page number and section number.
    heading_lookup = {
        (section["page_start"], section["section_number"]): section
        for section in heading_records
    }

    extracted_sections = []

    current_section = None
    skip_chapter_caption = False

    def save_current_section():

        if current_section is None:
            return

        current_section["full_text"] = "\n".join(
            current_section.pop("text_lines")
        ).strip()

        extracted_sections.append(current_section.copy())

    # Process the configured statutory pages in order.
    for page in pages:

        page_number = page["page_number"]

        if not start_page <= page_number <= end_page:
            continue

        lines = [
            line.strip()
            for line in page["text"].splitlines()
            if line.strip()
        ]

        for line in lines:

            # Ignore printed page numbers and watermark.
            if line == str(page_number):
                continue

            if line.lower() == "indiacode":
                continue

            # Ignore chapter labels and their captions.
            if re.match(
                r"^CHAPTER\s*[IVXLC0-9]+$",
                line,
                re.IGNORECASE
            ):
                skip_chapter_caption = True
                continue

            if skip_chapter_caption:
                skip_chapter_caption = False
                continue

            # Check whether this line begins a new section.
            match = detect_section_start(line)

            if match:

                section_number = match.group(1)

                lookup_key = (
                    page_number,
                    section_number
                )

                metadata = heading_lookup.get(lookup_key)

                # Only validated section headings create boundaries.
                if metadata:

                    # Save the previous section.
                    save_current_section()

                    # Start the new section.
                    current_section = {
                        "section_number": section_number,
                        "heading": metadata["heading"],
                        "page_start": page_number,
                        "page_end": page_number,
                        "is_omitted": metadata["is_omitted"],
                        "omission_note": metadata["omission_note"],
                        "text_lines": [line]
                    }

                    continue

            # Add remaining text to the current section.
            if current_section is not None:

                current_section["text_lines"].append(line)

                current_section["page_end"] = page_number

    # Save the final section.
    save_current_section()

    return extracted_sections
