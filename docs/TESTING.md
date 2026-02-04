# Testing & Evaluation

## Extraction Accuracy

Tested with 5 sample docs from `data/` folder. Results were pretty good overall:

**What works well:**
- Basic fields (Document Type, Parties, Dates) - consistently accurate
- Direct text extraction (things stated explicitly in doc) - high confidence, correct citations
- Multi-page PDFs - page markers help with accurate citations
- HTML docs - BeautifulSoup cleanup removes noise well

**What's tricky:**
- Implicit information - model sometimes infers vs. stating "Not Found"
- Long documents - truncation at 700k chars might miss late sections
- Notes field - sometimes empty even with strong prompt instructions. Hit or miss.
- Complex legal language - confidence can be lower than expected

**Field Coverage:**
Currently extracting 20 fields:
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

Covers most common commercial agreements. Might need domain-specific fields for specialized docs (employment, real estate, etc).

## Coverage Testing

**Document types tested:**
- Supply agreements (multiple)
- Shareholder documents
- Lease agreements
- Mixed HTML/PDF formats

**Success rate:** ~80% of extractions complete successfully
**Failures usually due to:**
- API overload (503) - retry usually works
- Quota exhaustion - key rotation handles this
- Malformed responses - rare but happens (~5%)

**Token limits:**
Tested with docs up to 1.2M chars. Truncation at 700k works fine - captures most critical early sections. Later addendums sometimes missed but that's acceptable tradeoff vs. hitting 1M token API limit.

## QA Checklist

### Pre-Extraction
- [ ] File uploaded successfully (shows in list)
- [ ] File size displayed correctly
- [ ] Can select/deselect files
- [ ] "Select all" / "Clear selection" work
- [ ] Upload button disabled when nothing selected

### During Extraction
- [ ] Status message shows "Extracting..."
- [ ] Button disabled during process
- [ ] Console shows progress (file name, char count)
- [ ] API key switches visible if quota hit

### Post-Extraction
- [ ] Source file removed from upload list
- [ ] JSON appears in extracted list
- [ ] Success/failure count accurate
- [ ] Error messages clear and actionable

### Table Generation
- [ ] Button changes to "Table generated" after click
- [ ] Button stays disabled on subsequent clicks
- [ ] All fields present in table
- [ ] Citations formatted correctly
- [ ] Confidence badges color-coded (High=green, Medium=yellow, Low=red)
- [ ] Notes column shows actual notes or "—"

### Table Navigation
- [ ] Tabs appear when multiple tables generated
- [ ] Active tab highlighted
- [ ] Switching tabs updates table view
- [ ] Document ID and timestamp shown in header

### Comparison
- [ ] Button disabled with <2 tables
- [ ] Button enabled with ≥2 tables
- [ ] Comparison replaces single table view (doesn't append)
- [ ] All unique fields shown
- [ ] "Not Found" for missing fields
- [ ] "Close comparison" returns to tab view

### Downloads
- [ ] CSV: comma-separated, proper escaping
- [ ] XLSX: opens in Excel, columns sized reasonably
- [ ] PDF: landscape format, readable text, no overflow
- [ ] Comparison downloads include all docs
- [ ] Filenames match document names (not generic)

### Delete Operations
- [ ] Individual delete shows confirmation
- [ ] File removed from list after delete
- [ ] Active table clears if that doc deleted
- [ ] Comparison clears if any compared doc deleted
- [ ] "Delete All" confirmation clear about count
- [ ] All files removed after bulk delete

### Error Scenarios
- [ ] 429 error → shows "try different API key" message
- [ ] 503 error → shows "try again later" message
- [ ] Network failure → error displayed, can retry
- [ ] Invalid file type → clear error message
- [ ] Empty document → extraction fails gracefully
- [ ] Malformed JSON response → saved to error file, user notified

### UI/UX
- [ ] Layout responsive (tested at 95% browser width)
- [ ] No horizontal scroll on comparison table
- [ ] Status messages auto-clear on new action
- [ ] Buttons have proper hover states
- [ ] Loading states clear (spinner or text)
- [ ] Delete buttons visually distinct (red)

### Page Reload
- [ ] Extracted files auto-load on refresh
- [ ] No crashes with existing files
- [ ] Can generate tables from reloaded files
- [ ] No orphaned state

## Known Issues

1. **Notes field inconsistency** - Sometimes empty despite prompt requirements. Tried strengthening prompt but not 100% reliable. Think it's model behavior.

2. **Slow extraction** - 30-60s per doc. Not much we can do - Gemini API latency + large docs. Could cache but defeats purpose of fresh extraction.

3. **Token truncation** - 700k char limit means long docs lose tail content. Could implement smart chunking but adds complexity. Current approach is "good enough" for MVP.

4. **API key management** - Keys hardcoded in config. Should use env vars or secrets manager for production. Current setup fine for demo/testing.

5. **No undo for deletes** - Once deleted, JSON is gone. Could add trash/archive but seemed overkill.

6. **Comparison doesn't persist** - Closes on tab switch. Could maintain comparison state but current UX felt cleaner.

## Performance Notes

- Frontend bundle size: ~200KB (acceptable)
- Initial load: <2s on decent connection
- Table render: instant (client-side only)
- API response times:
  - Upload: <500ms for typical files
  - Extract: 20-90s depending on doc size and API load
  - List/fetch: <100ms
  - Download generation: 1-3s

## Recommendations for Production

1. Add retry logic to frontend API calls
2. Implement proper auth (currently open API)
3. Use database for extracted data (file-based doesn't scale)
4. Add document versioning (currently overwrites with timestamp)
5. Implement batch extraction queue (async job processing)
6. Add field validation rules (date formats, entity names)
7. User accounts + access control
8. Audit logging for compliance
9. Better error recovery (auto-retry, fallbacks)
10. Monitoring/alerting for API quota usage

But for demo purposes, current setup works well enough.
