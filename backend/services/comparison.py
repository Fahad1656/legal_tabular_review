"""Comparison service - Logic from convert_csv.py"""
import json
import csv
import glob
from pathlib import Path
from datetime import datetime
import pandas as pd

from config import settings


def generate_comparison_tables(output_format: str = "both") -> dict:
    """Generate comparison tables from extracted JSON files"""
    
    # Find JSON files
    json_files = [f for f in glob.glob(str(settings.BASE_DIR / '*.json')) 
                 if not Path(f).name.startswith('legal_review')]
    
    if not json_files:
        raise FileNotFoundError("No extraction JSON files found")
    
    # Load documents
    documents = []
    for json_file in sorted(json_files):
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if 'document_id' in data and 'fields' in data:
                    documents.append({
                        'filename': Path(json_file).name,
                        'document_id': data.get('document_id', 'Unknown'),
                        'timestamp': data.get('extraction_timestamp', 'N/A'),
                        'fields': data.get('fields', [])
                    })
        except:
            continue
    
    if not documents:
        raise ValueError("No valid extraction files found")
    
    # Collect all field names
    all_field_names = set()
    for doc in documents:
        for field in doc['fields']:
            all_field_names.add(field.get('field_name', ''))
    all_field_names = sorted(all_field_names)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = None
    excel_path = None
    
    # Generate CSV
    if output_format in ["csv", "both"]:
        csv_path = settings.OUTPUT_DIR / f"comparison_{timestamp}.csv"
        with open(csv_path, 'w', newline='', encoding='utf-8') as csv_file:
            headers = ['Field Name']
            for i in range(len(documents)):
                headers.extend([f'Doc{i+1}: Value', f'Doc{i+1}: Citation', f'Doc{i+1}: Confidence'])
            
            writer = csv.writer(csv_file)
            writer.writerow(headers)
            
            # Document IDs row
            doc_id_row = ['DOCUMENT ID']
            for doc in documents:
                doc_id_row.extend([doc['document_id'], doc['timestamp'], 'Metadata'])
            writer.writerow(doc_id_row)
            
            # Field rows
            for field_name in all_field_names:
                row = [field_name]
                for doc in documents:
                    field_data = next((f for f in doc['fields'] if f.get('field_name') == field_name), None)
                    if field_data:
                        row.extend([
                            field_data.get('value', 'Not Found'),
                            field_data.get('citation', 'N/A'),
                            field_data.get('confidence', 'N/A')
                        ])
                    else:
                        row.extend(['Not Found', 'N/A', 'N/A'])
                writer.writerow(row)
    
    # Generate Excel
    if output_format in ["excel", "both"]:
        excel_path = settings.OUTPUT_DIR / f"comparison_{timestamp}.xlsx"
        with pd.ExcelWriter(excel_path, engine='openpyxl') as writer:
            # Comparison sheet
            comparison_data = []
            doc_id_row = {'Field Name': 'DOCUMENT ID'}
            for i, doc in enumerate(documents, 1):
                doc_id_row[f'Doc{i}: Value'] = doc['document_id']
                doc_id_row[f'Doc{i}: Citation'] = doc['timestamp']
                doc_id_row[f'Doc{i}: Confidence'] = 'Metadata'
            comparison_data.append(doc_id_row)
            
            for field_name in all_field_names:
                row_data = {'Field Name': field_name}
                for i, doc in enumerate(documents, 1):
                    field_data = next((f for f in doc['fields'] if f.get('field_name') == field_name), None)
                    if field_data:
                        row_data[f'Doc{i}: Value'] = field_data.get('value', 'Not Found')
                        row_data[f'Doc{i}: Citation'] = field_data.get('citation', 'N/A')
                        row_data[f'Doc{i}: Confidence'] = field_data.get('confidence', 'N/A')
                    else:
                        row_data[f'Doc{i}: Value'] = 'Not Found'
                        row_data[f'Doc{i}: Citation'] = 'N/A'
                        row_data[f'Doc{i}: Confidence'] = 'N/A'
                comparison_data.append(row_data)
            
            pd.DataFrame(comparison_data).to_excel(writer, sheet_name='Comparison', index=False)
    
    return {
        "success": True,
        "documents_count": len(documents),
        "fields_count": len(all_field_names),
        "csv_file": str(csv_path) if csv_path else None,
        "excel_file": str(excel_path) if excel_path else None
    }
