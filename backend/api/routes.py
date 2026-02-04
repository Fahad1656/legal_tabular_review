"""API routes"""
from typing import List, Optional
import json

from fastapi import APIRouter, File, UploadFile, HTTPException
from fastapi.responses import FileResponse

from config import settings
from models import ExtractionRequest
from services import extract_document_fields

router = APIRouter()


@router.post("/upload")
async def upload_documents(files: List[UploadFile] = File(...)):
    """Upload legal documents (single or multiple, max 6 files)"""
    try:
        if len(files) > 6:
            raise HTTPException(status_code=400, detail="Maximum 6 files allowed")
        
        if len(files) == 0:
            raise HTTPException(status_code=400, detail="No files provided")
        
        uploaded_files = []
        
        for file in files:
            file_path = settings.DATA_DIR / file.filename
            content = await file.read()
            file_path.write_bytes(content)
            
            uploaded_files.append({
                "filename": file.filename,
                "file_path": str(file_path),
                "size": len(content)
            })
        
        return {
            "success": True,
            "total_files": len(uploaded_files),
            "files": uploaded_files
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/extract")
def extract_documents(request: ExtractionRequest):
    """
    Extract legal fields from selected documents in data folder.
    After successful extraction, source files are deleted from data folder.
    """
    try:
        if not request.file_names:
            raise HTTPException(status_code=400, detail="No file names provided")

        results = []

        for filename in request.file_names:
            file_path = settings.DATA_DIR / filename

            if not file_path.exists():
                results.append({
                    "success": False,
                    "filename": filename,
                    "error": f"File not found: {filename}"
                })
                continue

            try:
                result = extract_document_fields(str(file_path))
                result["filename"] = filename
                results.append(result)

                if result.get("success"):
                    file_path.unlink()

            except Exception as e:
                results.append({
                    "success": False,
                    "filename": filename,
                    "error": str(e)
                })

        successful = sum(1 for r in results if r.get("success"))

        return {
            "success": True,
            "total": len(results),
            "successful": successful,
            "failed": len(results) - successful,
            "results": results
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/extracted")
def list_extracted_files(filename: Optional[str] = None):
    """List extracted JSON files or return one when filename is provided"""
    try:
        if filename:
            normalized = filename
            if normalized.lower().endswith(".pdf"):
                normalized = normalized[:-4] + ".json"
            elif not normalized.lower().endswith(".json"):
                normalized = normalized + ".json"

            file_path = settings.EXTRACTED_DIR / normalized
            if not file_path.exists():
                raise HTTPException(status_code=404, detail="File not found")

            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)

        files = []
        for file_path in settings.EXTRACTED_DIR.glob("*.json"):
            files.append({
                "filename": file_path.name,
                "size": file_path.stat().st_size
            })

        return {
            "success": True,
            "total": len(files),
            "files": sorted(files, key=lambda x: x["filename"])
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/extracted/{filename}")
def get_extracted_file(filename: str):
    """Get a single extracted JSON file"""
    file_path = settings.EXTRACTED_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/extracted/{filename}")
def delete_extracted_file(filename: str):
    """Delete an extracted JSON file"""
    try:
        file_path = settings.EXTRACTED_DIR / filename
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File not found")
        
        file_path.unlink()
        
        return {
            "success": True,
            "message": f"File {filename} deleted successfully"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/extracted/all")
def delete_all_extracted_files():
    """Delete all extracted JSON files"""
    try:
        deleted_count = 0
        for file_path in settings.EXTRACTED_DIR.glob("*.json"):
            file_path.unlink()
            deleted_count += 1
        
        return {
            "success": True,
            "deleted_count": deleted_count,
            "message": f"Deleted {deleted_count} files successfully"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/download/{filename}/{format}")
def download_document_table(filename: str, format: str):
    """Download document table in CSV, XLSX, or PDF format"""
    try:
        # Load the JSON file
        json_path = settings.EXTRACTED_DIR / filename
        if not json_path.exists():
            raise HTTPException(status_code=404, detail="File not found")
        
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        doc_id = data.get('document_id', 'document')
        clean_name = doc_id.replace(' ', '_')[:50]
        
        if format.lower() == 'csv':
            import csv
            import io
            from fastapi.responses import StreamingResponse
            
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(['Field', 'Value', 'Citation', 'Confidence', 'Notes'])
            
            for field in data.get('fields', []):
                writer.writerow([
                    field.get('field_name', ''),
                    field.get('value', ''),
                    field.get('citation', ''),
                    field.get('confidence', ''),
                    field.get('notes', '')
                ])
            
            output.seek(0)
            return StreamingResponse(
                iter([output.getvalue()]),
                media_type="text/csv",
                headers={"Content-Disposition": f"attachment; filename={clean_name}.csv"}
            )
        
        elif format.lower() == 'xlsx':
            import pandas as pd
            import io
            from fastapi.responses import StreamingResponse
            
            fields_data = []
            for field in data.get('fields', []):
                fields_data.append({
                    'Field': field.get('field_name', ''),
                    'Value': field.get('value', ''),
                    'Citation': field.get('citation', ''),
                    'Confidence': field.get('confidence', ''),
                    'Notes': field.get('notes', '')
                })
            
            df = pd.DataFrame(fields_data)
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='Document Fields')
            
            output.seek(0)
            return StreamingResponse(
                iter([output.getvalue()]),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": f"attachment; filename={clean_name}.xlsx"}
            )
        
        elif format.lower() == 'pdf':
            from xhtml2pdf import pisa
            import io
            from fastapi.responses import StreamingResponse
            
            # Build HTML table matching the frontend styling
            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <style>
                    @page {{
                        size: a4 landscape;
                        margin: 1cm;
                    }}
                    body {{
                        font-family: Arial, Helvetica, sans-serif;
                        margin: 0;
                        padding: 10px;
                    }}
                    h1 {{
                        color: #1e293b;
                        font-size: 18px;
                        margin-bottom: 5px;
                    }}
                    .subtitle {{
                        color: #64748b;
                        font-size: 11px;
                        margin-bottom: 15px;
                    }}
                    table {{
                        width: 100%;
                        border-collapse: collapse;
                        margin-top: 10px;
                        font-size: 9px;
                    }}
                    th {{
                        background-color: #334155;
                        color: white;
                        padding: 8px 6px;
                        text-align: left;
                        font-weight: bold;
                        border: 1px solid #475569;
                    }}
                    td {{
                        padding: 6px;
                        border: 1px solid #ccc;
                        vertical-align: top;
                        word-wrap: break-word;
                    }}
                    tr:nth-child(even) {{
                        background-color: #f8fafc;
                    }}
                    .badge {{
                        display: inline-block;
                        padding: 2px 6px;
                        border-radius: 3px;
                        font-size: 8px;
                        font-weight: bold;
                    }}
                    .badge-high {{
                        background-color: #dcfce7;
                        color: #166534;
                    }}
                    .badge-medium {{
                        background-color: #fef9c3;
                        color: #854d0e;
                    }}
                    .badge-low {{
                        background-color: #fee2e2;
                        color: #991b1b;
                    }}
                </style>
            </head>
            <body>
                <h1>{doc_id}</h1>
                <p class="subtitle">{data.get('extraction_timestamp', '')}</p>
                <table>
                    <thead>
                        <tr>
                            <th width="18%">Field</th>
                            <th width="30%">Value</th>
                            <th width="15%">Citation</th>
                            <th width="12%">Confidence</th>
                            <th width="25%">Notes</th>
                        </tr>
                    </thead>
                    <tbody>
            """
            
            for field in data.get('fields', []):
                confidence = field.get('confidence', '').lower()
                badge_class = 'badge-high' if confidence == 'high' else 'badge-medium' if confidence == 'medium' else 'badge-low'
                
                html_content += f"""
                        <tr>
                            <td><strong>{field.get('field_name', '')}</strong></td>
                            <td>{field.get('value', '')}</td>
                            <td>{field.get('citation', '')}</td>
                            <td><span class="badge {badge_class}">{field.get('confidence', '')}</span></td>
                            <td>{field.get('notes', '—')}</td>
                        </tr>
                """
            
            html_content += """
                    </tbody>
                </table>
            </body>
            </html>
            """
            
            # Generate PDF from HTML using xhtml2pdf
            output = io.BytesIO()
            pisa_status = pisa.CreatePDF(html_content, dest=output)
            
            if pisa_status.err:
                raise HTTPException(status_code=500, detail="PDF generation failed")
            
            output.seek(0)
            return StreamingResponse(
                iter([output.getvalue()]),
                media_type="application/pdf",
                headers={"Content-Disposition": f"attachment; filename={clean_name}.pdf"}
            )
        
        else:
            raise HTTPException(status_code=400, detail="Invalid format. Use csv, xlsx, or pdf")
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/download/comparison/{format}")
def download_comparison_table(format: str, request: dict):
    """Download side-by-side comparison table in CSV, XLSX, or PDF format"""
    try:
        filenames = request.get('filenames', [])
        if not filenames:
            raise HTTPException(status_code=400, detail="No filenames provided")
        
        # Load all JSON files
        documents = []
        for filename in filenames:
            json_path = settings.EXTRACTED_DIR / filename
            if not json_path.exists():
                continue
            
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                documents.append(data)
        
        if not documents:
            raise HTTPException(status_code=404, detail="No valid files found")
        
        # Get all unique fields
        all_fields = set()
        for doc in documents:
            for field in doc.get('fields', []):
                all_fields.add(field.get('field_name', ''))
        
        field_names = sorted(list(all_fields))
        
        if format.lower() == 'csv':
            import csv
            import io
            from fastapi.responses import StreamingResponse
            
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Header row
            header = ['Field'] + [doc.get('document_id', 'Document') for doc in documents]
            writer.writerow(header)
            
            # Data rows
            for field_name in field_names:
                row = [field_name]
                for doc in documents:
                    field_data = next((f for f in doc.get('fields', []) if f.get('field_name') == field_name), None)
                    if field_data:
                        value = field_data.get('value', '')
                        citation = field_data.get('citation', '')
                        confidence = field_data.get('confidence', '')
                        row.append(f"{value} [{citation}] ({confidence})")
                    else:
                        row.append('Not Found')
                writer.writerow(row)
            
            output.seek(0)
            return StreamingResponse(
                iter([output.getvalue()]),
                media_type="text/csv",
                headers={"Content-Disposition": "attachment; filename=comparison.csv"}
            )
        
        elif format.lower() == 'xlsx':
            import pandas as pd
            import io
            from fastapi.responses import StreamingResponse
            
            comparison_data = []
            for field_name in field_names:
                row = {'Field': field_name}
                for doc in documents:
                    doc_id = doc.get('document_id', 'Document')
                    field_data = next((f for f in doc.get('fields', []) if f.get('field_name') == field_name), None)
                    if field_data:
                        value = field_data.get('value', '')
                        citation = field_data.get('citation', '')
                        confidence = field_data.get('confidence', '')
                        row[doc_id] = f"{value} [{citation}] ({confidence})"
                    else:
                        row[doc_id] = 'Not Found'
                comparison_data.append(row)
            
            df = pd.DataFrame(comparison_data)
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='Comparison')
            
            output.seek(0)
            return StreamingResponse(
                iter([output.getvalue()]),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": "attachment; filename=comparison.xlsx"}
            )
        
        elif format.lower() == 'pdf':
            from xhtml2pdf import pisa
            import io
            from fastapi.responses import StreamingResponse
            
            # Build HTML for comparison table
            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <style>
                    @page {{
                        size: a4 landscape;
                        margin: 1cm;
                    }}
                    body {{
                        font-family: Arial, Helvetica, sans-serif;
                        margin: 0;
                        padding: 10px;
                    }}
                    h1 {{
                        color: #1e293b;
                        font-size: 18px;
                        margin-bottom: 15px;
                    }}
                    table {{
                        width: 100%;
                        border-collapse: collapse;
                        margin-top: 10px;
                        font-size: 8px;
                    }}
                    th {{
                        background-color: #334155;
                        color: white;
                        padding: 8px 6px;
                        text-align: left;
                        font-weight: bold;
                        border: 1px solid #475569;
                    }}
                    td {{
                        padding: 6px;
                        border: 1px solid #ccc;
                        vertical-align: top;
                        word-wrap: break-word;
                    }}
                    tr:nth-child(even) {{
                        background-color: #f8fafc;
                    }}
                </style>
            </head>
            <body>
                <h1>Side-by-Side Comparison</h1>
                <table>
                    <thead>
                        <tr>
                            <th>Field</th>
            """
            
            for doc in documents:
                html_content += f"<th>{doc.get('document_id', 'Document')}</th>"
            
            html_content += """
                        </tr>
                    </thead>
                    <tbody>
            """
            
            for field_name in field_names:
                html_content += f"<tr><td><strong>{field_name}</strong></td>"
                for doc in documents:
                    field_data = next((f for f in doc.get('fields', []) if f.get('field_name') == field_name), None)
                    if field_data:
                        value = field_data.get('value', '')
                        citation = field_data.get('citation', '')
                        confidence = field_data.get('confidence', '')
                        html_content += f"<td>{value}<br/><small>{citation} • {confidence}</small></td>"
                    else:
                        html_content += "<td>Not Found</td>"
                html_content += "</tr>"
            
            html_content += """
                    </tbody>
                </table>
            </body>
            </html>
            """
            
            # Generate PDF
            output = io.BytesIO()
            pisa_status = pisa.CreatePDF(html_content, dest=output)
            
            if pisa_status.err:
                raise HTTPException(status_code=500, detail="PDF generation failed")
            
            output.seek(0)
            return StreamingResponse(
                iter([output.getvalue()]),
                media_type="application/pdf",
                headers={"Content-Disposition": "attachment; filename=comparison.pdf"}
            )
        
        else:
            raise HTTPException(status_code=400, detail="Invalid format. Use csv, xlsx, or pdf")
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
