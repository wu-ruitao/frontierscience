"""
Configuration file for FrontierScience Benchmark Evaluation
"""
import os

# API Configuration
# Option 1: Set environment variables OPENAI_API_KEY and OPENAI_BASE_URL
# Option 2: Edit this file directly (not recommended for production)

API_KEY = os.getenv('OPENAI_API_KEY', '')
API_BASE_URL = os.getenv('OPENAI_BASE_URL', 'http://35.220.164.252:3888/v1/')

# Available Models
AVAILABLE_MODELS = ["gemini-3-pro-preview", "gemini-3-flash-preview", "gpt-5.2", "claude-opus-4-5-20251101-thinking", "o3"]

# Data Paths
OLYMPIAD_PATH = 'olympiad/test.jsonl'
RESEARCH_PATH = 'research/test.jsonl'
RESULTS_PATH = 'results'

# Server Configuration
HOST = os.getenv('HOST', '0.0.0.0')
PORT = int(os.getenv('PORT', '5000'))
DEBUG = os.getenv('DEBUG', 'false').lower() == 'true'
