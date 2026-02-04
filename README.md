# Legal Tabular Review

A web application for extracting structured data from legal documents using AI. Upload contracts, agreements, or legal documents in PDF/HTML format, and automatically extract 20+ key fields into organized tables for easy review and comparison.

## Features

- **Multi-document upload** - Process up to 6 documents at once
- **AI-powered extraction** - Uses Google Gemini API to extract 20 legal fields including parties, dates, payment terms, liability clauses, IP rights, warranties, and more
- **Smart preprocessing** - Handles both PDF and HTML documents with intelligent text extraction and cleanup
- **Side-by-side comparison** - Compare multiple documents in a unified table view
- **Multiple export formats** - Download tables as CSV, Excel (XLSX), or PDF
- **Error resilience** - Automatic API key rotation with quota management and retry logic
- **Clean UI** - Modern React interface with real-time status updates

## Architecture

- **Backend**: FastAPI (Python 3.9+) with Google Generative AI
- **Frontend**: React 18 + TypeScript + Vite
- **AI Model**: gemini-2.5-flash-lite
- **Document Processing**: PyPDF2 for PDFs, BeautifulSoup for HTML
- **Export**: pandas (CSV/XLSX), xhtml2pdf (PDF)

## Installation & Setup

### Prerequisites

- Python 3.9 or higher
- Node.js 16+ and npm
- Google Gemini API keys (get from [Google AI Studio](https://aistudio.google.com/))

### Backend Setup

1. Navigate to the backend directory:
```bash
cd legal-tabular-review/backend
```

2. Install Python dependencies:
```bash
pip install -r requirements.txt
```

3. Configure API keys in `config.py`:
   - Open `backend/config.py`
   - Add your Google Gemini API keys to the `API_KEYS` list
   - At least 2 keys recommended for quota management

4. Start the backend server:
```bash
python app.py
```

Backend will run at `http://localhost:8000`

### Frontend Setup

1. Navigate to the frontend directory:
```bash
cd legal-tabular-review/frontend
```

2. Install dependencies:
```bash
npm install
```

3. Start the development server:
```bash
npm run dev
```

Frontend will run at `http://localhost:5173`

## Usage

1. **Upload Documents**
   - Open `http://localhost:5173` in your browser
   - Click "Choose files" and select PDF or HTML legal documents (max 6)
   - Click "Upload Selected Files"

2. **Extract Data**
   - Select uploaded files using checkboxes
   - Click "Extract selected" or "Extract all uploaded files"
   - Wait for extraction (typically 30-60 seconds per document)

3. **View Tables**
   - Click "Generate table" on any extracted document
   - Review the 20 extracted fields with confidence scores and citations
   - Switch between multiple documents using tabs

4. **Compare Documents**
   - Generate tables for 2 or more documents
   - Click "Show side-by-side comparison"
   - View all documents in a unified comparison table

5. **Export Data**
   - Click CSV, XLSX, or PDF buttons to download
   - Works for both single tables and comparisons

6. **Manage Files**
   - Delete individual files with the X button
   - Use "Delete All" to clear all extracted documents

## Extracted Fields

The system extracts 20 key fields from legal documents:

1. Document Type
2. Parties Involved
3. Effective Date
4. Termination Date/Duration
5. Governing Law/Jurisdiction
6. Payment Terms
7. Key Obligations
8. Confidentiality Terms
9. Liability Limitations
10. Dispute Resolution
11. Amendment Provisions
12. Notice Requirements
13. IP Rights
14. Warranties
15. Indemnification
16. Force Majeure
17. Insurance Requirements
18. Audit Rights
19. Termination for Convenience
20. Special Conditions

Each field includes:
- Extracted value
- Source citation (page/section reference)
- Confidence level (High/Medium/Low)
- Additional notes or context

## Documentation

Detailed documentation available in the `docs/` folder:

- **[ARCHITECTURE.md](docs/ARCHITECTURE.md)** - System design, component boundaries, data flow, and detailed process flows
- **[FUNCTIONAL_DESIGN.md](docs/FUNCTIONAL_DESIGN.md)** - User workflows, API behaviors, edge cases, and state transitions
- **[TESTING.md](docs/TESTING.md)** - Testing strategy, QA checklist, known issues, and performance notes

DOCX versions also available for each document.

## Project Structure

```
legal-tabular-review/
├── backend/
│   ├── app.py              # FastAPI application entry point
│   ├── config.py           # Configuration and API key management
│   ├── models.py           # Pydantic data models
│   ├── prompts.py          # Gemini extraction prompt template
│   ├── requirements.txt    # Python dependencies
│   ├── api/
│   │   └── routes.py       # REST API endpoints
│   └── services/
│       ├── extraction.py   # Document processing & AI extraction
│       └── comparison.py   # Table comparison logic
├── frontend/
│   ├── src/
│   │   ├── App.tsx         # Main React component
│   │   └── App.css         # Styling
│   ├── package.json        # Node dependencies
│   └── vite.config.ts      # Vite configuration
├── data/                   # Uploaded documents (temporary)
├── extracted-files/        # Extracted JSON files
├── docs/                   # Documentation
└── README.md              # This file
```

## API Endpoints

- `POST /upload` - Upload documents
- `POST /extract` - Extract data from documents
- `GET /extracted` - List all extracted files
- `GET /extracted/{filename}` - Get specific extraction
- `DELETE /extracted/{filename}` - Delete specific extraction
- `DELETE /extracted/all` - Delete all extractions
- `GET /download/{filename}/{format}` - Download single table
- `POST /download/comparison/{format}` - Download comparison table

## Troubleshooting

**Backend won't start**
- Ensure Python 3.9+ is installed
- Check all dependencies installed: `pip install -r requirements.txt`
- Verify API keys configured in `config.py`

**Frontend won't start**
- Ensure Node.js 16+ is installed
- Run `npm install` in frontend directory
- Check for port conflicts (default 5173)

**Extraction fails**
- Check API key validity and quota
- Ensure document is valid PDF or HTML
- Large files (>700k characters) are auto-truncated
- Check backend console for detailed error messages

**API quota errors**
- System automatically rotates between configured keys
- Add more API keys in `config.py` for better quota management
- Free tier has rate limits - wait a few minutes between large batches

## License

This project is provided as-is for demonstration and evaluation purposes.
