from google import genai
import time

# 1. Setup the client
client = genai.Client(api_key="AIzaSyBmuUb4GasKq3nknUclPbtywVUxZbCIvyw")

# 2. Upload the 30-page PDF
# This uploads the file to Google's temporary storage (deleted after 48h)
print("Uploading file...")
try:
    sample_pdf = client.files.upload(file="EX-10.2.html")
    print(f"Upload successful! File name: {sample_pdf.name}")
except Exception as e:
    print(f"Upload failed: {e}")
    raise

# 3. Wait for the file to be processed
# (Crucial for larger PDFs so the model can 'index' the pages)
while sample_pdf.state.name == "PROCESSING":
    print(".", end="")
    time.sleep(2)
    sample_pdf = client.files.get(name=sample_pdf.name)

if sample_pdf.state.name == "FAILED":
    raise ValueError(sample_pdf.error)

# 4. Extract structured legal fields for tabular review
print("\nAnalyzing document for legal field extraction...")

# Legal Tabular Review Prompt - designed for consistent field extraction
prompt = """
You are a legal document analysis system designed for tabular review and comparison.

TASK: Extract key legal fields from this document in a structured format suitable for side-by-side comparison with other documents.

EXTRACTION REQUIREMENTS:
1. For each field, provide:
   - Field Name: The standardized field identifier
   - Value: The extracted information (use "Not Found" if absent)
   - Citation: Page number or section reference where found
   - Confidence: Your confidence level (High/Medium/Low)

2. Standard Legal Fields to Extract:
   - Document Type (e.g., Employment Agreement, NDA, Service Agreement)
   - Parties Involved (all named parties)
   - Effective Date
   - Termination Date / Duration
   - Governing Law / Jurisdiction
   - Payment Terms / Compensation
   - Key Obligations (summarized)
   - Confidentiality Terms
   - Liability Limitations
   - Dispute Resolution Method
   - Amendment Provisions
   - Notice Requirements
   - Any Special Conditions or Clauses

3. Output Format:
   You MUST return ONLY a valid JSON object (no markdown, no code blocks, no additional text).
   Use this exact schema:
   {
     "document_id": "extracted document identifier or title",
     "extraction_timestamp": "current analysis timestamp",
     "fields": [
       {
         "field_name": "standardized field name",
         "value": "extracted value or 'Not Found'",
         "citation": "page X, section Y, or specific location",
         "confidence": "High/Medium/Low",
         "notes": "optional context or ambiguities"
       }
     ]
   }
   
   IMPORTANT: Return ONLY the JSON object. Do not wrap it in markdown code blocks or add any explanatory text.

4. Normalization Rules:
   - Standardize date formats to YYYY-MM-DD
   - Use consistent entity names (full legal names)
   - Normalize currency to USD with original currency noted
   - Use standard legal terminology

5. Quality Guidelines:
   - Be precise with citations (page numbers, section headings)
   - Flag ambiguous or conflicting information
   - Note missing critical fields
   - Maintain consistency across similar field types

Please analyze this legal document and extract all relevant fields following the above requirements.
"""

response = client.models.generate_content(
    model="gemini-3-flash-preview",
    contents=[
        sample_pdf,
        prompt
    ]
)

print("-" * 30)
print("Raw response received. Processing...")

import json
import re

# Get the response text
response_text = response.text

# Clean the response (remove markdown code blocks if present)
# Remove ```json and ``` markers
cleaned_text = re.sub(r'^```json\s*', '', response_text, flags=re.MULTILINE)
cleaned_text = re.sub(r'^```\s*$', '', cleaned_text, flags=re.MULTILINE)
cleaned_text = cleaned_text.strip()

try:
    # Parse the JSON
    data = json.loads(cleaned_text)
    
    # Generate filename from document name
    doc_id = data.get('document_id', 'unknown_document')
    # Clean the document ID to create a valid filename
    clean_name = re.sub(r'[^\w\s-]', '', doc_id)  # Remove special characters
    clean_name = re.sub(r'[-\s]+', '_', clean_name)  # Replace spaces/hyphens with underscore
    clean_name = clean_name[:50]  # Limit length
    json_filename = f'{clean_name}.json'
    
    # Save to JSON file
    with open(json_filename, 'w', encoding='utf-8') as json_file:
        json.dump(data, json_file, indent=4, ensure_ascii=False)
    
    print("\n✓ JSON extraction successful!")
    print(f"✓ Saved to: {json_filename}")
    print(f"✓ Extracted {len(data.get('fields', []))} fields")
    
    # Display formatted output
    print("\n" + "=" * 60)
    print(f"Document ID: {data.get('document_id', 'N/A')}")
    print("=" * 60)
    for field in data.get('fields', []):
        print(f"\n{field.get('field_name', 'Unknown Field')}:")
        print(f"  Value: {field.get('value', 'N/A')}")
        print(f"  Citation: {field.get('citation', 'N/A')}")
        print(f"  Confidence: {field.get('confidence', 'N/A')}")
        if field.get('notes'):
            print(f"  Notes: {field.get('notes')}")
    
except json.JSONDecodeError as e:
    print(f"\n✗ JSON parsing failed: {e}")
    print("\nSaving raw response to 'raw_response.txt' for inspection...")
    with open('raw_response.txt', 'w', encoding='utf-8') as f:
        f.write(response_text)
    print("✓ Raw response saved. Please check the format.")