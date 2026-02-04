"""Configuration settings"""
import os
from pathlib import Path

class Settings:
    # Directories
    BASE_DIR = Path(__file__).parent
    DATA_DIR = BASE_DIR.parent / "data"
    OUTPUT_DIR = BASE_DIR.parent / "output"
    EXTRACTED_DIR = BASE_DIR.parent / "extracted-files"
    
    # Gemini API - Multiple keys for quota management
    GEMINI_API_KEYS = [
        # "AIzaSyCMXo5jT3VW1JXxl3A9gPVh9EGVIv44VPc",
        # "AIzaSyBpcwyCVGDbgQy3uyrbt_YT_VXq00TQaBQ",
        "AIzaSyA3H6dRPKbfhAk0Br8PKtRFyyCU2YeNS4I",
        "AIzaSyDN4D6LiOb3Mis2zYVSNdoJRmwwIAB4_3c"
    ]
    current_key_index = 0
    GEMINI_API_KEY = GEMINI_API_KEYS[current_key_index]
    GEMINI_MODEL = "gemini-2.5-flash-lite"
    
    @classmethod
    def switch_api_key(cls):
        """Switch to the next API key when quota is exceeded"""
        cls.current_key_index = (cls.current_key_index + 1) % len(cls.GEMINI_API_KEYS)
        cls.GEMINI_API_KEY = cls.GEMINI_API_KEYS[cls.current_key_index]
        print(f"\n⚠️ Switched to API key #{cls.current_key_index + 1}")
        return cls.GEMINI_API_KEY
    
    def __init__(self):
        self.DATA_DIR.mkdir(exist_ok=True)
        self.OUTPUT_DIR.mkdir(exist_ok=True)
        self.EXTRACTED_DIR.mkdir(exist_ok=True)

settings = Settings()
