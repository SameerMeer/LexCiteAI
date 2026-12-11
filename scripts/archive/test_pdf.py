
import pymupdf

# Path to our uploaded IT Act PDF
pdf_path = "media/legal_documents/A2000-21.pdf"

# Open the PDF
document = pymupdf.open(pdf_path)

print("=" * 50)
print("LEXCITEAI - PDF EXTRACTION TEST")
print("=" * 50)

print("Total pages:", len(document))

# Extract text from the first page
first_page = document[0]
first_page_text = first_page.get_text()

print("\nFIRST PAGE TEXT:")
print("-" * 50)
print(first_page_text[:1500])

# Extract text from page 7
seventh_page = document[6]
seventh_page_text = seventh_page.get_text()

print("\nSEVENTH PAGE TEXT:")
print("-" * 50)
print(seventh_page_text[:2000])

document.close()
