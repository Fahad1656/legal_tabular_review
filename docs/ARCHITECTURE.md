# Architecture Design

## System Overview

Built this as a client-server setup. Frontend handles the UI bits (React/TypeScript), backend does the heavy lifting with FastAPI + Gemini API. Pretty straightforward separation - no shared state between them, just REST calls.

The whole system is designed around a simple pipeline: upload → extract → view/compare → download. Each stage is independent - you can upload without extracting, extract without viewing, etc. State lives in files (backend) and React state (frontend), nothing fancy.

## Component Boundaries

### Backend (FastAPI)
- **API Layer** (`api/routes.py`) - all the endpoints live here. Upload, extraction, listing, downloads, deletes.
- **Services** (`services/extraction.py`) - the actual document processing logic. Handles PDF/HTML text extraction, calls Gemini, parses responses.
- **Config** (`config.py`) - centralized settings. API keys, directory paths, model config. Also manages the API key rotation when we hit quota limits.
- **Models** (`models.py`) - Pydantic schemas for request validation.
- **Prompts** (`prompts.py`) - the structured prompt template for Gemini. Defines all 20 fields we extract plus output format requirements.

### Frontend (React + Vite)
Single-page app. All state management done with React hooks (useState/useEffect). No Redux or anything - didn't need that complexity for this scope.

Main state objects:
- `uploadedFiles` - files waiting to be extracted
- `extractedList` - available JSON files
- `generatedDocs` - loaded document data
- `generatedFilenames` - Set tracking which tables have been generated (prevents duplicate clicks)
- `activeDoc` - currently viewing table
- `comparisonDocs` - documents in side-by-side view

## Complete System Process Flow

### 1. Upload Phase
```
User selects files → Frontend validation (max 6, file types)
                  ↓
              FormData with files
                  ↓
         POST /upload endpoint
                  ↓
    Backend loops through each file
                  ↓
    Saves to data/{filename} with original name
                  ↓
    Returns file metadata (name, path, size)
                  ↓
    Frontend updates uploadedFiles state
                  ↓
    Files appear in checkboxes list
```

### 2. Extraction Phase (Most Complex)
```
User selects files to extract → Frontend builds {file_names: []}
                             ↓
                    POST /extract endpoint
                             ↓
            Backend loops through each filename
                             ↓
                   Reads file from data/
                             ↓
            File type detection (.pdf, .html, .htm)
                             ↓
        ┌────────────────┴────────────────┐
        │                                 │
    .pdf file                        .html/.htm file
        │                                 │
    PyPDF2.PdfReader                BeautifulSoup
        │                                 │
    Extract text per page           Remove script/style tags
        │                                 │
    Add page markers                Get clean text
        │                                 │
    └────────────────┬────────────────┘
                     │
            Merge to single text string
                     ↓
        Clean whitespace/formatting
                     ↓
        Check length (> 700k chars?)
                     ↓
            Yes → Truncate to 700k + warning
            No → Use full text
                     ↓
        Build Gemini API request:
        EXTRACTION_PROMPT + "\n\nDOCUMENT TEXT:\n" + cleaned_text
                     ↓
        Initialize retry loop (max 4 attempts)
                     ↓
        ┌─── Attempt API call ───┐
        │   genai.Client.generate │
        └──────────┬──────────────┘
                   │
        ┌──────────┴──────────┐
        │                     │
    Success              Exception
        │                     │
        │                 Check error type:
        │                     │
        │         ┌───────────┴────────────┐
        │         │                        │
        │     429 Error               503 Error
        │         │                        │
        │   Switch API key          Wait 5/10/15/20s
        │   Retry immediately        Switch API key
        │         │                  Retry
        │         │                        │
        │     400/401/403            Other Error
        │         │                        │
        │   Return clear error      Generic error msg
        │         │                        │
        │         └────────┬───────────────┘
        │                  │
        │         All retries exhausted?
        │                  │
        │             Yes → Fail
        │             No → Retry
        │                  │
        └──────────────────┘
                   │
            Success response
                   ↓
        Strip markdown code blocks (```json)
                   ↓
        Parse JSON from response
                   ↓
        Validation: has document_id, fields array?
                   ↓
        Extract document_id for filename
                   ↓
        Sanitize (remove special chars, replace spaces with _)
                   ↓
        Check if < 5 chars? → Use original filename
                   ↓
        Check if file exists? → Add timestamp
                   ↓
        Save JSON to extracted-files/{clean_name}.json
                   ↓
        Delete original file from data/
                   ↓
        Return {success: true, document_id, fields_count, json_file}
                   ↓
        Backend aggregates all results
                   ↓
        Returns {success, total, successful, failed, results: [...]}
                   ↓
        Frontend updates state:
        - Removes succeeded files from uploadedFiles
        - Calls fetchExtractedList() to refresh
        - Shows status message with success/fail counts
```

### 3. View/Table Generation Phase
```
User clicks "Generate table" button
                   ↓
    GET /extracted?filename={name}
                   ↓
    Backend reads JSON from extracted-files/
                   ↓
    Returns full JSON object
                   ↓
    Frontend receives data
                   ↓
    Adds to generatedDocs array (if not already there)
                   ↓
    Adds filename to generatedFilenames Set
                   ↓
    Sets activeDoc to this document
                   ↓
    Renders table with 5 columns:
    - Field name
    - Value
    - Citation
    - Confidence (color-coded badge)
    - Notes
                   ↓
    Button changes to "Table generated" (disabled)
                   ↓
    Tab appears at top for this document
```

### 4. Comparison Phase
```
User generates 2+ tables
                   ↓
    "Show side-by-side comparison" enables
                   ↓
    User clicks button
                   ↓
    Frontend logic (no backend call):
    - Sets comparisonDocs = generatedDocs
    - Extracts all unique field names
    - Sorts alphabetically
                   ↓
    Renders comparison table:
    - First column: field names
    - Other columns: one per document
    - Cells: value + citation + confidence
    - "Not Found" if field missing in doc
                   ↓
    Replaces single table view
                   ↓
    "Close" button returns to tab view
```

### 5. Download Phase

#### Single Document Download
```
User clicks CSV/XLSX/PDF button
                   ↓
    GET /download/{filename}/{format}
                   ↓
    Backend reads JSON from extracted-files/
                   ↓
    Format-specific generation:
    
    CSV:
    - io.StringIO buffer
    - csv.writer writes header + rows
    - Returns as text/csv stream
    
    XLSX:
    - pandas DataFrame from fields
    - ExcelWriter with openpyxl
    - Returns as spreadsheet stream
    
    PDF:
    - Build HTML template with table
    - CSS for styling (landscape A4)
    - xhtml2pdf converts to PDF bytes
    - Returns as PDF stream
                   ↓
    Browser receives blob with Content-Disposition header
                   ↓
    Frontend creates temporary download link
                   ↓
    Clicks programmatically
                   ↓
    File downloads with document_id as filename
```

#### Comparison Download
```
User clicks CSV/XLSX/PDF in comparison view
                   ↓
    POST /download/comparison/{format}
    Body: {filenames: [doc1.json, doc2.json, ...]}
                   ↓
    Backend loads all JSON files
                   ↓
    Extracts all unique field names
                   ↓
    Format-specific generation:
    
    CSV:
    - Header: Field, Doc1, Doc2, Doc3...
    - Rows: field name + values from each doc
    
    XLSX:
    - Same structure as CSV
    - Formatted with pandas
    
    PDF:
    - HTML table with dynamic columns
    - One column per document
    - Landscape format
                   ↓
    Same download flow as single doc
```

### 6. Delete Phase
```
Individual Delete:
User clicks X button → Confirmation dialog
                   ↓
    DELETE /extracted/{filename}
                   ↓
    Backend deletes JSON file
                   ↓
    Frontend updates all state:
    - Remove from extractedList
    - Remove from generatedFilenames Set
    - Remove from generatedDocs
    - Clear activeDoc if it was this file
    - Clear comparisonDocs if included this file

Bulk Delete:
User clicks "Delete All" → Confirmation with count
                   ↓
    DELETE /extracted/all
                   ↓
    Backend loops through all JSONs, deletes each
                   ↓
    Returns deleted_count
                   ↓
    Frontend clears all state
```

## Data Flow & Transformations

### File → Text
- **PDF**: PyPDF2 extracts per-page text → concatenate with page markers → clean whitespace
- **HTML**: BeautifulSoup removes tags → get_text() → clean multiple spaces/newlines
- **Other**: Try direct UTF-8 read, fallback to error

### Text → Extraction Request
- Truncate if > 700k chars (prevents token limit errors)
- Prepend structured prompt (20 fields, JSON schema, requirements)
- Send to Gemini with retry logic

### Gemini Response → JSON
- Strip markdown code blocks (```json ... ```)
- Parse JSON.loads()
- Validate structure (document_id, fields array)
- Save with sanitized filename

### JSON → Table Display
- Load full JSON
- Map fields array to table rows
- Color-code confidence badges
- Show "—" for empty notes

### Multiple JSONs → Comparison
- Collect all field names across docs
- For each field, look up value in each doc
- Show "Not Found" for missing fields
- Align columns by document

### JSON → Download Formats
- **CSV**: Direct field mapping to rows
- **XLSX**: pandas DataFrame → Excel
- **PDF**: HTML template → xhtml2pdf conversion

## Storage

File-based, no database. Seemed overkill for this use case.

- `data/` - temporary storage for uploaded files (deleted after extraction)
- `extracted-files/` - permanent storage for JSON extraction results
- `output/` - unused in current implementation (was for CSV exports in earlier version)

JSON structure:
```json
{
  "document_id": "Supply Agreement",
  "extraction_timestamp": "2024-06-06T13:19:18.419710Z",
  "fields": [
    {
      "field_name": "Document Type",
      "value": "Supply Agreement",
      "citation": "Page 1",
      "confidence": "High",
      "notes": "Explicitly stated in title"
    },
    ...
  ]
}
```

Filenames are sanitized from the document_id that Gemini extracts. Fallback to original filename if doc_id is too short or weird.

## Key Design Decisions

**Why multiple API keys?** Free tier limits are brutal (250k tokens/min). With 4 keys we get 4x capacity. Auto-rotation on quota errors keeps things running smoothly. Originally tried with 1 key and hit limits constantly.

**Why file-based storage?** Simple, no schema migrations, easy to inspect/debug. JSON is human-readable which helped a lot during development. For production would definitely use a DB, but for demo this is perfect.

**Why client-side comparison?** Backend just serves the JSON. Frontend does the field merging and table layout. Keeps backend simple, gives frontend full control over UX. Also means comparison is instant (no API call).

**Why sequential extraction?** Tried parallel at first but hit rate limits even faster. Sequential is slower but more reliable. Could use a job queue for production.

**PDF/HTML preprocessing:** Direct file upload to Gemini API hit token limits hard (1M max). Preprocessing to plain text first gives us more control over what gets sent and lets us truncate intelligently. Also cheaper - text-only requests use fewer tokens.

**Why delete source files after extraction?** Keeps data/ folder clean. Original content preserved in extracted JSON. Could add "re-extract" feature later if needed but current flow assumes one-time extraction.

**Exponential backoff for 503s:** Started with fixed 3s retry but still failed often. Exponential (5s, 10s, 15s, 20s) gives API more time to recover. Combined with key switching gives us 4 chances with increasing delays.

## Error Handling

Backend catches Gemini errors (429, 503, 400, 401) and returns user-friendly messages. Frontend displays these in a status banner. All API errors bubble up with clear messaging - no silent failures.

Specific error flows:
- **429 (quota)**: Switch key immediately, retry with 3s delay
- **503 (overload)**: Exponential backoff + key switch
- **400 (bad request)**: Return error immediately (no retry)
- **401/403 (auth)**: Return error immediately (no retry)
- **Network errors**: Caught by frontend, user can retry manually

All extraction errors preserve the original file (no deletion) so user can try again with different settings/keys.

## State Management

Frontend state transitions:
- **selectedFiles**: Local file objects → cleared after upload
- **uploadedFiles**: Metadata from backend → removed after successful extraction
- **extractedList**: Filenames from backend → updated after extraction/delete
- **generatedDocs**: Full JSON objects → grows as user generates tables
- **generatedFilenames**: Set of filenames → prevents duplicate generation clicks
- **activeDoc**: Currently displayed table → null if none selected
- **comparisonDocs**: Array for side-by-side view → empty array when not comparing

No persistence across page reloads except for extracted JSON files. Everything else resets. This is intentional - clean slate on refresh keeps UI predictable.

## Performance Considerations

Bottlenecks:
- **Extraction time**: 20-90 seconds per doc (Gemini API latency, can't optimize)
- **Large file handling**: Truncation needed but loses data
- **Sequential processing**: Slow but necessary for rate limits


