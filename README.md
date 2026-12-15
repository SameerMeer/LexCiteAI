# LexCiteAI



**AI-Powered Legal Research Assistant for Indian IT and Data Protection Law**



LexCiteAI is a Django-based legal research assistant designed to help users search Indian IT and data protection legislation and generate answers grounded in retrieved legal provisions.



It combines keyword search, semantic search, LLM-based answer generation and citation/evidence verification to reduce unsupported legal claims.



## 1. Project Overview



LexCiteAI currently focuses on:



- Information Technology Act, 2000

- Digital Personal Data Protection Act, 2023

- Digital Personal Data Protection Rules, 2025



### Key Features



- **Legal document library:** Store and browse legal documents and extracted sections.

- **PDF parsing:** Extract section numbers, headings and legal text from uploaded PDFs.

- **Hybrid retrieval:** Combine SQLite FTS5 keyword search with FAISS semantic search.

- **Semantic embeddings:** Use Sentence Transformers with `all-MiniLM-L6-v2`.

- **AI answer generation:** Generate answers using the Groq API and `openai/gpt-oss-120b`.

- **Citation validation:** Check generated citations against available legal provisions.

- **Evidence verification:** Validate answer claims against retrieved legal text.

- **Unsupported-question handling:** Refuse to provide an answer when sufficient supporting evidence is unavailable.

- **Source references:** Display relevant legal sections for verification.



## 2. Technology Stack



| Component | Technology |

|---|---|

| Backend | Python, Django |

| Database | SQLite |

| Keyword retrieval | SQLite FTS5 |

| Semantic retrieval | FAISS |

| Embedding model | Sentence Transformers |

| LLM provider | Groq API |

| LLM model | openai/gpt-oss-120b |

| PDF processing | PyMuPDF |

| Testing | Django Test Framework |



## 3. Project Structure



```text

LexCiteAI/

â”‚

â”œâ”€â”€ accounts/

â”œâ”€â”€ ai_engine/

â”œâ”€â”€ config/

â”œâ”€â”€ evaluation/

â”œâ”€â”€ legal_library/

â”‚   â”œâ”€â”€ migrations/

â”‚   â”œâ”€â”€ services/

â”‚   â”‚   â”œâ”€â”€ citation_validator.py

â”‚   â”‚   â”œâ”€â”€ evidence_verifier.py

â”‚   â”‚   â”œâ”€â”€ fts_search.py

â”‚   â”‚   â”œâ”€â”€ hybrid_search.py

â”‚   â”‚   â”œâ”€â”€ legal_rag.py

â”‚   â”‚   â”œâ”€â”€ ollama_service.py

â”‚   â”‚   â”œâ”€â”€ pdf_parser.py

â”‚   â”‚   â””â”€â”€ semantic_search.py

â”‚   â”œâ”€â”€ templates/

â”‚   â””â”€â”€ tests/

â”œâ”€â”€ reports/

â”œâ”€â”€ research/

â”œâ”€â”€ retrieval/

â”œâ”€â”€ scripts/

â”œâ”€â”€ manage.py

â”œâ”€â”€ requirements.txt

â””â”€â”€ .gitignore

```



## 4. Requirements



- Python 3.13 recommended

- pip

- Git

- Groq API key

- Internet connection for installing dependencies and accessing the Groq API



The application uses SQLite, so a separate database server is not required.



## 5. Installation



### Step 1: Clone the repository



```bash

git clone https://github.com/SameerMeer/LexCiteAI.git

cd LexCiteAI

```



### Step 2: Create a virtual environment



**Windows PowerShell:**



```powershell

python -m venv venv

.\\venv\\Scripts\\Activate.ps1

```



### Step 3: Install dependencies



```bash

python -m pip install --upgrade pip

pip install -r requirements.txt

```



### Step 4: Configure environment variables



Create a `.env` file in the project root directory.



```env

DJANGO_SECRET_KEY=your_django_secret_key

DJANGO_DEBUG=True

GROQ_API_KEY=your_groq_api_key

```



Generate a Django secret key using:



```powershell

python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

```



Replace the example values with your own credentials.



**Important:** Never upload the `.env` file or expose API keys publicly.



### Step 5: Apply database migrations



```bash

python manage.py migrate

```



### Step 6: Create an administrator account



```bash

python manage.py createsuperuser

```



Follow the prompts to create your login credentials.



### Step 7: Start the application



```bash

python manage.py runserver

```



Open the application:



http://127.0.0.1:8000/



Django administration:



http://127.0.0.1:8000/admin/



## 6. Legal Document Setup



The source PDFs are not included in the Git repository because the `media/` directory is excluded.



To populate the legal library:



1\. Obtain the relevant official legal PDF documents.

2\. Start the Django application.

3\. Open the Django admin panel.

4\. Create the legal document records and upload their corresponding PDF files.

5\. Use the document short names configured by the application:

&#x20;  - `IT Act`

&#x20;  - `DPDP Act`

&#x20;  - `DPDP Rules`



After uploading the PDFs, import the sections using Django's shell:



```bash

python manage.py shell

```



Run:



```python

from legal_library.services.importer import import_legal_document



import_legal_document("IT Act")

import_legal_document("DPDP Act")

import_legal_document("DPDP Rules")

```



Exit the shell:



```python

exit()

```



The import process extracts legal sections and synchronizes the keyword search index. Use the corresponding official source documents for accurate legal research.



## 7. Using LexCiteAI



1\. Start the Django development server.

2\. Open the legal document library.

3\. Browse the available legal documents.

4\. Open the legal question-answering page.

5\. Enter a question related to the supported legislation.

6\. Review the generated answer and its citations.

7\. Open the referenced legal provisions to inspect their text.



Example research question:



> What are the responsibilities of a Data Fiduciary under the Digital Personal Data Protection Act, 2023?



The system retrieves relevant provisions, generates an answer and checks its citations and supporting evidence.



## 8. Testing



Run the complete legal-library test suite:



```bash

python manage.py test legal_library.tests

```



The project test suite contains 51 tests, which passed during development.



Run Django's configuration check:



```bash

python manage.py check

```



## 9. Current Limitations and Future Improvements



LexCiteAI is a working development-stage project. The following improvements remain:



- Complete saved research threads and matter-based organization.

- Complete the bundled 40-question evaluation dashboard and reporting.

- Add more comprehensive clean-machine installation testing.

- Improve packaging and deployment for production environments.

- Expand testing across additional legal documents and question types.



The current application should be used as a legal research aid, not as a substitute for professional legal advice. Generated answers must always be checked against the original legal text.



## 10. Security Notes



- Store API keys in environment variables.

- Do not commit `.env`, database files or private documents.

- Use a secure Django secret key.

- Disable debug mode and configure production security settings before deployment.

- Restrict access to uploaded legal documents where required.



## 11. Project Links



**GitHub Repository:**

https://github.com/SameerMeer/LexCiteAI



**Developer:** Sameer Meer



**Project:** Cited Legal Research Assistant for Indian IT and Data Protection Law



**Version:** 1.0.0



---



*Developed as part of the Cehpoint AI Engineering Intern (LLM Agents \& Tool Use) five-day practical project.*

