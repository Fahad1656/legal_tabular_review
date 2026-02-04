"""Request and Response models"""
from typing import List
from pydantic import BaseModel

class ExtractionRequest(BaseModel):
    file_names: List[str]  # List of filenames from data folder to extract

class ComparisonRequest(BaseModel):
    output_format: str = "both"  # csv, excel, or both
