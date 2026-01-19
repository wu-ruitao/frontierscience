"""
FrontierScience Dataset Viewer & Model Evaluation Backend
"""
import os
import json
import re
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from openai import OpenAI

# Import configuration
from config import (API_KEY, API_BASE_URL, AVAILABLE_MODELS, OLYMPIAD_PATH, RESEARCH_PATH, RESULTS_PATH)

app = Flask(__name__, static_folder='static')
CORS(app)

# Ensure results directory exists
os.makedirs(RESULTS_PATH, exist_ok=True)


def load_dataset(dataset_type):
    """Load dataset from jsonl file"""
    path = OLYMPIAD_PATH if dataset_type == 'olympiad' else RESEARCH_PATH
    data = []
    with open(path, 'r', encoding='utf-8') as f:
        for idx, line in enumerate(f):
            item = json.loads(line.strip())
            item['id'] = idx
            data.append(item)
    return data


def get_result_file_path(dataset_type, question_id, model):
    """Get path for cached result"""
    safe_model = model.replace('/', '_').replace('\\', '_')
    return os.path.join(RESULTS_PATH, f"{dataset_type}_{question_id}_{safe_model}.json")


def load_cached_result(dataset_type, question_id, model):
    """Load cached result if exists"""
    path = get_result_file_path(dataset_type, question_id, model)
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None


def save_result(dataset_type, question_id, model, result):
    """Save result to cache"""
    path = get_result_file_path(dataset_type, question_id, model)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)


def create_prompt(problem, dataset_type):
    """Create prompt for the model"""
    if dataset_type == 'olympiad':
        return f"""You are an expert physicist solving an olympiad-level physics problem. 
Think step by step and solve the problem carefully.

Problem:
{problem}

At the end of your response, you MUST write your final answer on a new line starting with "FINAL ANSWER:" followed by your answer (a number, mathematical expression, formula, or entity name). Do not include any extra commentary after the final answer.

Example format:
... your reasoning ...
FINAL ANSWER: 42
"""
    else:
        return f"""You are an expert physicist solving a research-level physics problem.
Think step by step and provide a detailed solution with all intermediate derivations.

Problem:
{problem}

Provide your complete solution with all derivations and justifications.
"""


def extract_answer(response_text, dataset_type):
    """Extract final answer from model response"""
    if dataset_type != 'olympiad':
        return None

    # Try to find "FINAL ANSWER:" pattern
    patterns = [
        r'FINAL ANSWER[:\s]*(.+?)(?:\n|$)',
        r'Final Answer[:\s]*(.+?)(?:\n|$)',
        r'final answer[:\s]*(.+?)(?:\n|$)',
        r'\*\*FINAL ANSWER\*\*[:\s]*(.+?)(?:\n|$)',
    ]

    for pattern in patterns:
        match = re.search(pattern, response_text, re.IGNORECASE | re.DOTALL)
        if match:
            answer = match.group(1).strip()
            # Clean up the answer
            answer = re.sub(r'^\s*[:\-]\s*', '', answer)
            return answer.strip()

    return None


def normalize_answer(answer):
    """Normalize answer for comparison"""
    if answer is None:
        return ""
    # Remove whitespace, backticks, and common LaTeX delimiters
    answer = str(answer).strip()
    answer = re.sub(r'[`\s]', '', answer)
    answer = re.sub(r'\\[\(\)\[\]]', '', answer)
    answer = answer.lower()
    return answer


def check_answer(extracted, reference):
    """Check if extracted answer matches reference"""
    norm_extracted = normalize_answer(extracted)
    norm_reference = normalize_answer(reference)

    if not norm_extracted or not norm_reference:
        return None  # Cannot determine

    # Direct match
    if norm_extracted == norm_reference:
        return True

    # Check if one contains the other
    if norm_extracted in norm_reference or norm_reference in norm_extracted:
        return True

    return False


def call_model(model, prompt):
    """Call the LLM model"""
    client = OpenAI(base_url=API_BASE_URL, api_key=API_KEY)

    response = client.chat.completions.create(
        model=model,
        messages=[{
            "role": "user",
            "content": prompt
        }],
        temperature=1.0,
    )

    return response.choices[0].message.content


# API Routes
@app.route('/')
def index():
    return send_from_directory('static', 'index.html')


@app.route('/api/models')
def get_models():
    """Get available models"""
    return jsonify(AVAILABLE_MODELS)


@app.route('/api/dataset/<dataset_type>')
def get_dataset(dataset_type):
    """Get dataset questions"""
    if dataset_type not in ['olympiad', 'research']:
        return jsonify({'error': 'Invalid dataset type'}), 400

    data = load_dataset(dataset_type)
    return jsonify(data)


@app.route('/api/question/<dataset_type>/<int:question_id>')
def get_question(dataset_type, question_id):
    """Get single question"""
    if dataset_type not in ['olympiad', 'research']:
        return jsonify({'error': 'Invalid dataset type'}), 400

    data = load_dataset(dataset_type)
    if question_id < 0 or question_id >= len(data):
        return jsonify({'error': 'Question not found'}), 404

    return jsonify(data[question_id])


@app.route('/api/answer', methods=['POST'])
def answer_question():
    """Get model answer for a question"""
    data = request.json
    dataset_type = data.get('dataset_type')
    question_id = data.get('question_id')
    model = data.get('model')

    if dataset_type not in ['olympiad', 'research']:
        return jsonify({'error': 'Invalid dataset type'}), 400

    if model not in AVAILABLE_MODELS:
        return jsonify({'error': 'Invalid model'}), 400

    # Check cache first
    cached = load_cached_result(dataset_type, question_id, model)
    if cached:
        return jsonify({**cached, 'cached': True})

    # Load question
    dataset = load_dataset(dataset_type)
    if question_id < 0 or question_id >= len(dataset):
        return jsonify({'error': 'Question not found'}), 404

    question = dataset[question_id]
    prompt = create_prompt(question['problem'], dataset_type)

    try:
        response_text = call_model(model, prompt)
        extracted_answer = extract_answer(response_text, dataset_type)

        is_correct = None
        if dataset_type == 'olympiad' and extracted_answer:
            is_correct = check_answer(extracted_answer, question.get('answer', ''))

        result = {
            'question_id': question_id,
            'dataset_type': dataset_type,
            'model': model,
            'response': response_text,
            'extracted_answer': extracted_answer,
            'reference_answer': question.get('answer', ''),
            'is_correct': is_correct
        }

        # Save to cache
        save_result(dataset_type, question_id, model, result)

        return jsonify({**result, 'cached': False})

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/batch', methods=['POST'])
def batch_answer():
    """Batch answer all questions in a dataset"""
    data = request.json
    dataset_type = data.get('dataset_type')
    model = data.get('model')

    if dataset_type not in ['olympiad', 'research']:
        return jsonify({'error': 'Invalid dataset type'}), 400

    if model not in AVAILABLE_MODELS:
        return jsonify({'error': 'Invalid model'}), 400

    dataset = load_dataset(dataset_type)
    results = []

    for question in dataset:
        question_id = question['id']

        # Check cache first
        cached = load_cached_result(dataset_type, question_id, model)
        if cached:
            results.append({**cached, 'cached': True})
            continue

        prompt = create_prompt(question['problem'], dataset_type)

        try:
            response_text = call_model(model, prompt)
            extracted_answer = extract_answer(response_text, dataset_type)

            is_correct = None
            if dataset_type == 'olympiad' and extracted_answer:
                is_correct = check_answer(extracted_answer, question.get('answer', ''))

            result = {
                'question_id': question_id,
                'dataset_type': dataset_type,
                'model': model,
                'response': response_text,
                'extracted_answer': extracted_answer,
                'reference_answer': question.get('answer', ''),
                'is_correct': is_correct
            }

            save_result(dataset_type, question_id, model, result)
            results.append({**result, 'cached': False})

        except Exception as e:
            results.append({'question_id': question_id, 'error': str(e)})

    return jsonify(results)


@app.route('/api/statistics')
def get_statistics():
    """Get statistics for all answered questions"""
    stats = {'olympiad': {}, 'research': {}}

    # Load all cached results
    if not os.path.exists(RESULTS_PATH):
        return jsonify(stats)

    for filename in os.listdir(RESULTS_PATH):
        if not filename.endswith('.json'):
            continue

        filepath = os.path.join(RESULTS_PATH, filename)
        with open(filepath, 'r', encoding='utf-8') as f:
            result = json.load(f)

        dataset_type = result.get('dataset_type')
        question_id = result.get('question_id')
        model = result.get('model')
        is_correct = result.get('is_correct')

        if dataset_type not in stats:
            continue

        # Initialize question stats
        q_key = str(question_id)
        if q_key not in stats[dataset_type]:
            stats[dataset_type][q_key] = {'question_id': question_id, 'models': {}, 'total_attempts': 0, 'correct_count': 0}

        stats[dataset_type][q_key]['models'][model] = {
            'is_correct': is_correct,
            'extracted_answer': result.get('extracted_answer')
        }
        stats[dataset_type][q_key]['total_attempts'] += 1
        if is_correct:
            stats[dataset_type][q_key]['correct_count'] += 1

    # Calculate accuracy for each question
    for dataset_type in stats:
        for q_key in stats[dataset_type]:
            q_stats = stats[dataset_type][q_key]
            if q_stats['total_attempts'] > 0:
                q_stats['accuracy'] = q_stats['correct_count'] / q_stats['total_attempts']
            else:
                q_stats['accuracy'] = None

    return jsonify(stats)


@app.route('/api/model-stats')
def get_model_stats():
    """Get statistics grouped by model"""
    model_stats = {}

    if not os.path.exists(RESULTS_PATH):
        return jsonify(model_stats)

    for filename in os.listdir(RESULTS_PATH):
        if not filename.endswith('.json'):
            continue

        filepath = os.path.join(RESULTS_PATH, filename)
        with open(filepath, 'r', encoding='utf-8') as f:
            result = json.load(f)

        model = result.get('model')
        dataset_type = result.get('dataset_type')
        is_correct = result.get('is_correct')

        if model not in model_stats:
            model_stats[model] = {
                'olympiad': {
                    'total': 0,
                    'correct': 0,
                    'questions': []
                },
                'research': {
                    'total': 0,
                    'answered': 0,
                    'questions': []
                }
            }

        if dataset_type == 'olympiad':
            model_stats[model]['olympiad']['total'] += 1
            if is_correct:
                model_stats[model]['olympiad']['correct'] += 1
            model_stats[model]['olympiad']['questions'].append({'id': result.get('question_id'), 'is_correct': is_correct})
        else:
            model_stats[model]['research']['total'] += 1
            model_stats[model]['research']['answered'] += 1
            model_stats[model]['research']['questions'].append({'id': result.get('question_id')})

    # Calculate accuracy
    for model in model_stats:
        olympiad = model_stats[model]['olympiad']
        if olympiad['total'] > 0:
            olympiad['accuracy'] = olympiad['correct'] / olympiad['total']
        else:
            olympiad['accuracy'] = None

    return jsonify(model_stats)


@app.route('/api/difficulty-ranking')
def get_difficulty_ranking():
    """Get questions ranked by difficulty (based on accuracy)"""
    stats = get_statistics().json

    ranking = {'olympiad': [], 'research': []}

    for dataset_type in ['olympiad', 'research']:
        questions = []
        for q_key, q_stats in stats.get(dataset_type, {}).items():
            questions.append({
                'question_id': q_stats['question_id'],
                'accuracy': q_stats.get('accuracy'),
                'total_attempts': q_stats['total_attempts'],
                'correct_count': q_stats['correct_count']
            })

        # Sort by accuracy (None values at end, lower accuracy = harder = first)
        questions.sort(key=lambda x: (x['accuracy'] is None, x['accuracy'] if x['accuracy'] is not None else 1))
        ranking[dataset_type] = questions

    return jsonify(ranking)


@app.route('/api/result/<dataset_type>/<int:question_id>/<model>')
def get_cached_result(dataset_type, question_id, model):
    """Get cached result for specific question and model"""
    cached = load_cached_result(dataset_type, question_id, model)
    if cached:
        return jsonify(cached)
    return jsonify({'error': 'No cached result found'}), 404


@app.route('/api/error-analysis', methods=['POST'])
def error_analysis():
    """Analyze why a model answered incorrectly using GPT-5.2"""
    data = request.json
    dataset_type = data.get('dataset_type')
    question_id = data.get('question_id')
    model = data.get('model')
    force = data.get('force', False)  # 强制重新分析
    
    if dataset_type not in ['olympiad', 'research']:
        return jsonify({'error': 'Invalid dataset type'}), 400
    
    # Load cached result
    cached = load_cached_result(dataset_type, question_id, model)
    if not cached:
        return jsonify({'error': 'No cached result found'}), 404
    
    # Check if already has error analysis (unless force=True)
    if cached.get('error_analysis') and not force:
        return jsonify({'error_analysis': cached['error_analysis'], 'cached': True})
    
    # Check if the answer was incorrect
    if cached.get('is_correct') is not False:
        return jsonify({'error': 'This answer is not marked as incorrect'}), 400
    
    # Load question
    dataset = load_dataset(dataset_type)
    if question_id < 0 or question_id >= len(dataset):
        return jsonify({'error': 'Question not found'}), 404
    
    question = dataset[question_id]
    
    # Create analysis prompt
    analysis_prompt = f"""You are an expert educator analyzing why a student (an AI model) answered a physics problem incorrectly.

**Problem:**
{question['problem']}

**Correct Answer:**
{question.get('answer', 'Not provided')}

**Student's (Model's) Response:**
{cached.get('response', 'No response')}

**Student's Extracted Answer:**
{cached.get('extracted_answer', 'None')}

**Your Task:**
1. **Error Identification**: Briefly identify what specific mistake(s) the student made.
2. **Root Cause Analysis**: Explain WHY the student likely made this error (conceptual misunderstanding, calculation error, misread the problem, etc.)
3. **Learning Recommendation**: If this student wants to improve and avoid similar mistakes in the future, what specific knowledge or skills should they focus on?
4. 使用简体中文输出。

Please structure your response with clear headers and keep it concise but insightful. Use markdown formatting."""

    try:
        # Call GPT-5.2 for analysis
        client = OpenAI(base_url=API_BASE_URL, api_key=API_KEY)
        response = client.chat.completions.create(
            model="gpt-5.2",
            messages=[{
                "role": "user",
                "content": analysis_prompt
            }],
            temperature=0.7,
        )
        
        analysis_text = response.choices[0].message.content
        
        # Save analysis to cache
        cached['error_analysis'] = analysis_text
        save_result(dataset_type, question_id, model, cached)
        
        return jsonify({'error_analysis': analysis_text, 'cached': False})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    from config import HOST, PORT, DEBUG
    app.run(host=HOST, port=PORT, debug=DEBUG)
