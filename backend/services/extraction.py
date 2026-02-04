"""Extraction service - Logic from test.py"""
import json
import re
import time
from pathlib import Path
from datetime import datetime
from google import genai
from bs4 import BeautifulSoup
import PyPDF2

from config import settings
from prompts import EXTRACTION_PROMPT


def preprocess_pdf(file_path: Path) -> str:
    """Extract text from PDF file"""
    try:
        text = ""
        with open(file_path, 'rb') as f:
            pdf_reader = PyPDF2.PdfReader(f)
            print(f"PDF has {len(pdf_reader.pages)} pages")
            
            for page_num, page in enumerate(pdf_reader.pages, 1):
                page_text = page.extract_text()
                if page_text:
                    text += f"\n--- Page {page_num} ---\n{page_text}"
        
        # Clean up excessive whitespace
        text = re.sub(r'\n\s*\n', '\n\n', text)
        text = re.sub(r' +', ' ', text)
        
        return text.strip()
    except Exception as e:
        print(f"PDF preprocessing failed: {e}")
        return None


def preprocess_html(file_path: Path) -> str:
    """Extract and clean text from HTML file"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # Remove script and style elements
        for script in soup(["script", "style"]):
            script.decompose()
        
        # Get text
        text = soup.get_text()
        
        # Clean up whitespace
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        text = '\n'.join(chunk for chunk in chunks if chunk)
        
        return text
    except Exception as e:
        print(f"HTML preprocessing failed: {e}")
        return None


def extract_document_fields(file_path: str) -> dict:
    """Extract legal fields from document using Gemini API"""
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    try:
        # Preprocess files to extract text
        cleaned_text = None
        file_suffix = file_path.suffix.lower()
        
        if file_suffix in ['.html', '.htm']:
            print(f"Preprocessing HTML file: {file_path.name}")
            cleaned_text = preprocess_html(file_path)
        elif file_suffix == '.pdf':
            print(f"Preprocessing PDF file: {file_path.name}")
            cleaned_text = preprocess_pdf(file_path)
        else:
            # For other text files, read directly
            try:
                cleaned_text = file_path.read_text(encoding='utf-8')
            except:
                print(f"Using original file: {file_path.name}")
        
        if not cleaned_text:
            raise Exception("Failed to extract text from document")
        
        # Truncate text to avoid token limits (approximately 100k tokens)
        max_chars = 700000
        if len(cleaned_text) > max_chars:
            print(f"Warning: Text is {len(cleaned_text)} chars, truncating to {max_chars} chars")
            cleaned_text = cleaned_text[:max_chars] + "\\n\\n[... Document truncated due to length ...]"
        
        print(f"Text extraction complete: {len(cleaned_text)} characters (~{len(cleaned_text.split())} words)")
        print("Analyzing document...")
        
        # Retry logic with API key switching on quota errors
        max_retries = len(settings.GEMINI_API_KEYS)
        for attempt in range(max_retries):
            try:
                # Initialize Gemini client with current API key
                client = genai.Client(api_key=settings.GEMINI_API_KEY)
                
                # Call Gemini API with text directly in prompt
                response = client.models.generate_content(
                    model=settings.GEMINI_MODEL,
                    contents=[EXTRACTION_PROMPT + "\n\nDOCUMENT TEXT:\n" + cleaned_text]
                )
                
                # If successful, break out of retry loop
                break
                
            except Exception as e:
                error_str = str(e)
                
                # Check for 503 overload errors
                if "503" in error_str and "UNAVAILABLE" in error_str:
                    wait_time = (attempt + 1) * 5  # Exponential backoff: 5s, 10s, 15s, 20s
                    print(f"\n⚠️ Model overloaded (503). Waiting {wait_time} seconds before retry {attempt + 1}/{max_retries}...")
                    time.sleep(wait_time)
                    
                    if attempt < max_retries - 1:
                        # Try next API key
                        settings.switch_api_key()
                        continue
                    else:
                        raise Exception("⚠️ Gemini API is overloaded. Please try again in a few minutes or use a different API key.")
                
                # Check if it's a quota exhausted error
                elif "429" in error_str and "RESOURCE_EXHAUSTED" in error_str:
                    print(f"\n⚠️ API quota exceeded for key #{settings.current_key_index + 1}")
                    
                    if attempt < max_retries - 1:
                        # Switch to next API key
                        settings.switch_api_key()
                        print(f"Retrying with API key #{settings.current_key_index + 1}...")
                        time.sleep(3)  # Brief wait before retry
                        continue
                    else:
                        print("\n✗ All API keys exhausted. Please wait for quota reset.")
                        raise Exception("⚠️ All Gemini API keys have exceeded their quota. Please try with a different API key or wait for quota reset.")
                
                # Check for 400 bad request errors
                elif "400" in error_str:
                    raise Exception("⚠️ Invalid request to Gemini API. Please check the document format or try with a different API key.")
                
                # Check for authentication errors
                elif "401" in error_str or "403" in error_str or "PERMISSION_DENIED" in error_str:
                    raise Exception("⚠️ API key authentication failed. Please use a valid Gemini API key.")
                
                # Generic API error
                elif "UNAVAILABLE" in error_str or "ServerError" in error_str:
                    raise Exception("⚠️ Gemini API is temporarily unavailable. Please try again later or use a different API key.")
                
                else:
                    # Different error, raise with user-friendly message
                    raise Exception(f"⚠️ Extraction failed: {error_str}. Please try with a different API key or try again later.")
        
        # Parse response
        response_text = response.text
        
        # Remove markdown code blocks more aggressively
        if response_text.startswith('```'):
            first_newline = response_text.find('\n')
            if first_newline > 0:
                response_text = response_text[first_newline+1:]
        
        if response_text.endswith('```'):
            last_backticks = response_text.rfind('```')
            if last_backticks > 0:
                response_text = response_text[:last_backticks]
        
        cleaned_response = response_text.strip()
        
        # Debug: Save raw response if JSON parsing fails
        if not cleaned_response:
            error_file = settings.EXTRACTED_DIR / f"error_response_{file_path.stem}.txt"
            error_file.write_text(f"Original response:\n{response_text}\n\nCleaned response:\n{cleaned_response}", encoding='utf-8')
            raise Exception(f"Empty response from Gemini. Raw response saved to {error_file}")
        
        try:
            data = json.loads(cleaned_response)
        except json.JSONDecodeError as e:
            # Save problematic response for debugging
            error_file = settings.EXTRACTED_DIR / f"error_response_{file_path.stem}.txt"
            error_file.write_text(f"Original response:\n{response_text}\n\nCleaned response:\n{cleaned_response}", encoding='utf-8')
            raise Exception(f"JSON parsing failed: {e}. Response saved to {error_file}")
        
        # Save JSON - use document_id or fallback to original filename
        doc_id = data.get('document_id', 'unknown')
        clean_name = re.sub(r'[^\w\s-]', '', doc_id)
        clean_name = re.sub(r'[-\s]+', '_', clean_name).strip('_')
        
        # If cleaned name is too short or empty, use original filename
        if len(clean_name) < 5:
            clean_name = file_path.stem  # Use original filename without extension
            clean_name = re.sub(r'[^\w\s-]', '', clean_name)
            clean_name = re.sub(r'[-\s]+', '_', clean_name)
        
        clean_name = clean_name[:100]  # Limit length
        json_filename = settings.EXTRACTED_DIR / f"{clean_name}.json"
        
        # If file exists, append timestamp to avoid overwriting
        if json_filename.exists():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            json_filename = settings.EXTRACTED_DIR / f"{clean_name}_{timestamp}.json"
        
        with open(json_filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        
        print(f"✓ Extraction saved to: {json_filename}")
        
        return {
            "success": True,
            "document_id": data.get('document_id'),
            "extraction_timestamp": data.get('extraction_timestamp'),
            "fields_count": len(data.get('fields', [])),
            "json_file": str(json_filename)
        }
    
    except Exception as e:
        print(f"✗ Extraction failed for {file_path.name}: {str(e)}")
        import traceback
        traceback.print_exc()
        raise
