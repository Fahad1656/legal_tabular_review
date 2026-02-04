# Functional Design

## User Flows

### Upload & Extract Flow
1. User lands on page → auto-loads any existing extracted files
2. Click file picker → select up to 6 docs (PDF/HTML) → see chips showing selected files
3. Click "Upload" → files go to backend, button disables during upload
4. Success → files show in "uploaded" list with checkboxes
5. Select specific files OR click "Extract all"
6. Extract runs (can take 30-60s per doc depending on size) → progress in status banner
7. Success → files disappear from upload list, appear in extracted list
8. Fail → error shows in status banner with actionable message

### Table Generation Flow
1. Extracted files show with "Generate table" button
2. Click button → fetches JSON, renders table, button changes to "Table generated" (disabled)
3. Generated tables show as tabs at top of table view
4. Click tab → switches active table view
5. Can generate multiple tables, then compare

### Comparison Flow
1. Generate at least 2 tables
2. "Show side-by-side comparison" button enables
3. Click → replaces single table view with comparison table
4. All unique fields shown as rows, each doc as column
5. "Close comparison" → back to single table view

### Download Flow
- Single table: CSV/XLSX/PDF buttons above table
- Comparison: CSV/XLSX/PDF buttons in comparison header
- Click → immediate download, no page navigation

### Delete Flow
- Individual: X button on each extracted file → confirmation dialog → deletes JSON
- Bulk: "Delete All" button → confirmation → wipes all extracted files

## API Behaviors

### POST /upload
- Accepts 1-6 files via multipart/form-data
- Validates count, returns 400 if >6 or 0 files
- Saves to `data/` directory
- Returns file metadata (name, path, size)

### POST /extract
- Accepts `{file_names: string[]}`
- Processes each file sequentially (parallel would hit rate limits faster)
- Per-file result: `{success, filename, document_id, fields_count, json_file}` or `{success: false, filename, error}`
- Deletes source files on success only
- Returns aggregate: `{success, total, successful, failed, results: []}`

### GET /extracted
- No params → returns list of all JSON files
- With `?filename=X` → returns full JSON content
- 404 if file not found

### DELETE /extracted/{filename}
- Deletes single JSON file
- Returns success message

### DELETE /extracted/all
- Deletes all JSONs in directory
- Returns count of deleted files

### GET /download/{filename}/{format}
- Reads JSON, converts to requested format
- Streams response with proper Content-Disposition header
- Supports csv, xlsx, pdf

### POST /download/comparison/{format}
- Receives `{filenames: string[]}` in body
- Loads all JSONs, merges fields
- Generates comparison table in requested format

## Status Transitions

### File Lifecycle
```
Not Uploaded → Uploaded → Extracted → Deleted
                  ↓           ↓
               Extract     Delete
                Fails      (JSON)
```

### UI Button States
- Upload: disabled when no files selected OR uploading
- Extract: disabled when no files checked OR extracting
- Generate table: disabled after first click (tracked via Set)
- Download: disabled if no filename (shouldn't happen in practice)
- Comparison: disabled if <2 generated tables
- Delete All: disabled if no extracted files

## Edge Cases

**Large files (>700k chars)**
- Backend truncates to 700k with warning message
- Adds "[... Document truncated...]" note
- Extraction continues with truncated text

**Gemini API overload**
- Catches 503 errors
- Exponential backoff: 5s, 10s, 15s, 20s
- Tries all 4 API keys before failing
- Clear error message to user

**Quota exhaustion (429)**
- Immediate switch to next API key
- No wait time (trying different key)
- Fails after all 4 keys exhausted
- Message: "try different API key or wait"

**Duplicate document names**
- Filename sanitization from document_id
- If file exists, appends timestamp
- No overwrites

**Markdown in Gemini response**
- Aggressively strips \`\`\`json blocks
- Checks start/end of response
- Saves problematic responses to error files for debugging

**Empty/invalid JSON**
- JSON parsing wrapped in try/catch
- Saves raw response to `error_response_*.txt`
- Returns clear error to frontend

**Network failures**
- Frontend shows error in status banner
- Doesn't clear UI state (user can retry)
- Backend doesn't delete source files on failure

**Page refresh**
- useEffect auto-loads extracted files on mount
- No state lost (everything in files, not memory)
- Generated tables reset (intentional - clean state)

**Unsupported file types**
- Backend tries direct text read as fallback
- If fails, returns extraction error
- Frontend shows error message

**Missing API keys**
- Would crash on startup (config.py loads keys)
- Currently has 2 valid keys configured (first 2 commented out)
