
import pymupdf
import re

pdf_path = "media/legal_documents/A2000-21.pdf"
document = pymupdf.open(pdf_path)

heading_start = re.compile(
    r"^\s*(?:\d+(?=\s*\[)\s*)?\[?\s*(\d+[A-Z]?)\.\s+"
)

heading_end = re.compile(r"\.\s*[–—-]")

for page_index in range(6, len(document)):
    lines = [
        line.strip()
        for line in document[page_index].get_text().splitlines()
        if line.strip()
    ]

    i = 0

    while i < len(lines):
        match = heading_start.match(lines[i])

        if not match:
            i += 1
            continue

        section_number = match.group(1)
        combined = lines[i]

        # Join up to three lines until the heading separator appears.
        j = i + 1

        while not heading_end.search(combined) and j < len(lines) and j <= i + 2:
            combined += " " + lines[j]
            j += 1

        separator = heading_end.search(combined)

        if separator:
            heading = combined[match.end():separator.start()].strip()

            print(
                f"PDF Page {page_index + 1}: "
                f"Section {section_number} - {heading}"
            )

            i = j
        else:
            i += 1

document.close()
