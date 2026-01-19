# FrontierScience Benchmark Evaluation Platform

A modern web-based platform for evaluating AI models on expert-level physics problems.

## Features

- **Dataset Viewer**: Browse and view problems from Olympiad and Research datasets
- **LaTeX Rendering**: Proper mathematical formula display using KaTeX
- **Model Evaluation**: Run AI models on selected questions
- **Answer Verification**: Automatic answer extraction and comparison for Olympiad questions
- **Result Caching**: Saves model responses to avoid redundant API calls
- **Statistics Dashboard**: View model performance and accuracy metrics
- **Difficulty Ranking**: Questions ranked by accuracy (hardest first)
- **Batch Processing**: Run models on all questions in a dataset
- **Theme Support**: Light and dark mode

## Installation

1. Install Python dependencies:

```bash
pip install -r requirements.txt
```

2. Configure your API key:

Edit `config.py` and set your API key:

```python
API_KEY = 'sk-your-actual-api-key'
```

Or set environment variables:

```bash
# Windows
set OPENAI_API_KEY=sk-your-api-key
set OPENAI_BASE_URL=http://35.220.164.252:3888/v1/

# Linux/Mac
export OPENAI_API_KEY=sk-your-api-key
export OPENAI_BASE_URL=http://35.220.164.252:3888/v1/
```

## Running the Application

```bash
python run.py
```

Then open your browser to: http://localhost:5000

## Project Structure

```
frontierscience/
├── app.py              # Flask backend server
├── config.py           # Configuration settings
├── run.py              # Application entry point
├── requirements.txt    # Python dependencies
├── static/
│   └── index.html      # Frontend application
├── olympiad/
│   └── test.jsonl      # Olympiad dataset (101 questions)
├── research/
│   └── test.jsonl      # Research dataset (61 questions)
├── results/            # Cached model responses (auto-created)
└── llm/
    └── example.py      # API usage example
```

## Available Models

- `gemini-3-pro-preview`
- `gemini-3-flash-preview`
- `gpt-5.2`
- `claude-opus-4-5-20251101-thinking`
- `o3`

## Usage Guide

### Viewing Questions

1. Select a dataset (Olympiad or Research) from the sidebar
2. Click on any question in the list to view its details
3. The question content and reference answer will be displayed with proper LaTeX rendering

### Running Model Evaluation

1. Select a model from the dropdown
2. Select a question
3. Click "Run Model" to get the model's response
4. For Olympiad questions, the system will:
   - Extract the model's final answer
   - Compare it with the reference answer
   - Show correct/incorrect status

### Batch Processing

1. Select a model from the dropdown
2. Click "Batch Run All" to evaluate all questions in the current dataset
3. Results are cached automatically

### Viewing Statistics

1. Click the "Statistics" tab in the navigation
2. View overall statistics and per-model performance
3. See accuracy rates for each model

### Difficulty Ranking

1. Click the "Difficulty Ranking" tab
2. Questions are ranked by accuracy (lowest accuracy = hardest)
3. Switch between Olympiad and Research datasets

## Result Caching

All model responses are saved in the `results/` directory. When you request the same question with the same model again, the cached result is returned instead of making a new API call.

To clear the cache, simply delete the files in the `results/` directory.

## Technical Notes

- The frontend uses KaTeX for LaTeX rendering
- Model responses are parsed to extract "FINAL ANSWER:" for comparison
- Research questions don't have automatic answer verification due to complex answer formats
- The backend uses Flask with CORS enabled for API access
