"""
独立判卷脚本 - 使用GPT-5.2模型重新评估答案正确性
遍历results目录下的所有JSON文件，使用大模型判断extracted_answer和reference_answer是否匹配
现在会结合题目上下文进行判断，以处理形式不同但语义等价的答案
"""
import os
import json
from openai import OpenAI
from config import API_KEY, API_BASE_URL, RESULTS_PATH

# 数据集路径配置
DATASET_PATHS = {
    "olympiad": os.path.join(os.path.dirname(__file__), "olympiad", "test.jsonl"),
    "research": os.path.join(os.path.dirname(__file__), "research", "test.jsonl"),
}

# 缓存已加载的题目数据
_problem_cache = {}

# 初始化OpenAI客户端
client = OpenAI(
    base_url=API_BASE_URL,
    api_key=API_KEY
)

# 判卷提示词模板
EVALUATION_PROMPT = """You are an expert evaluator. Your task is to determine if the extracted answer is correct based on the problem context and reference answer.

**Problem:**
{problem}

**Extracted Answer (from model):**
{extracted_answer}

**Reference Answer (correct answer):**
{reference_answer}

**Instructions:**
1. First, understand the problem and what it is asking for.
2. Compare the extracted answer with the reference answer in the context of the problem.
3. They may be expressed in different formats (e.g., "U=CT" vs "U(T,P)=CT" vs "CT") but could be equivalent given the problem context.
4. Consider mathematical equivalence (e.g., "2π" vs "2*pi" vs "6.28", but be careful with approximations).
5. Consider different notations (e.g., "E=mc²" vs "E=mc^2" vs "E = m * c^2").
6. Consider context-specific equivalence: if the problem defines certain variables or asks for a specific form, answers that are equivalent under those constraints should be considered correct.
7. Ignore minor formatting differences, whitespace, LaTeX delimiters (like \\(, \\), \\[, \\]), and case differences.
8. If the extracted answer is missing, empty, "None", "N/A", or clearly wrong, return FALSE.
9. If the answers are mathematically or physically equivalent (even with different variable names or equivalent expressions), return TRUE.
10. Be lenient with equivalent mathematical forms (e.g., "a/b" vs "a * b^(-1)" vs "a * 1/b").

**CRITICAL: Output Format**
You MUST respond with EXACTLY one word: either "TRUE" or "FALSE" (all uppercase, no quotes, no explanation, no other text, no punctuation).

Your judgment:"""


def load_problems(dataset_type):
    """
    加载指定数据集的所有题目
    
    Args:
        dataset_type: 数据集类型 ("olympiad" 或 "research")
    
    Returns:
        dict: question_id -> problem 的映射
    """
    if dataset_type in _problem_cache:
        return _problem_cache[dataset_type]
    
    filepath = DATASET_PATHS.get(dataset_type)
    if not filepath or not os.path.exists(filepath):
        print(f"  Warning: Dataset file not found for '{dataset_type}'")
        return {}
    
    problems = {}
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            for idx, line in enumerate(f):
                if line.strip():
                    data = json.loads(line)
                    problems[idx] = data.get('problem', '')
        _problem_cache[dataset_type] = problems
        print(f"  Loaded {len(problems)} problems from {dataset_type}")
    except Exception as e:
        print(f"  Error loading problems: {e}")
        return {}
    
    return problems


def get_problem(dataset_type, question_id):
    """
    获取指定题目的内容
    
    Args:
        dataset_type: 数据集类型
        question_id: 题目ID
    
    Returns:
        str: 题目内容，如果找不到则返回空字符串
    """
    problems = load_problems(dataset_type)
    return problems.get(question_id, "")


def evaluate_answer(extracted_answer, reference_answer, problem=""):
    """
    使用GPT-5.2模型判断答案是否正确
    
    Args:
        extracted_answer: 模型提取的答案
        reference_answer: 参考答案
        problem: 题目内容（可选，用于上下文判断）
    
    Returns:
        bool: True表示答案正确，False表示答案错误，None表示无法判断
    """
    # 处理None值
    if extracted_answer is None:
        extracted_answer = ""
    if reference_answer is None:
        reference_answer = ""
    
    # 转换为字符串并清理
    extracted_answer = str(extracted_answer).strip()
    reference_answer = str(reference_answer).strip()
    
    # 处理空值情况
    if not extracted_answer or extracted_answer.lower() in ["none", "n/a", "null", "nan"]:
        return False
    
    if not reference_answer or reference_answer.lower() in ["none", "n/a", "null", "nan"]:
        return None  # 无法判断，因为没有参考答案
    
    # 如果两个答案完全相同（忽略大小写和空白），直接返回True
    if extracted_answer.lower().replace(" ", "") == reference_answer.lower().replace(" ", ""):
        return True
    
    # 处理题目内容
    if not problem:
        problem = "(No problem context provided)"
    
    # 构建提示词
    prompt = EVALUATION_PROMPT.format(
        problem=problem,
        extracted_answer=extracted_answer,
        reference_answer=reference_answer
    )
    
    try:
        # 调用GPT-5.2模型
        response = client.chat.completions.create(
            model="gemini-3-flash-preview",
            messages=[{
                "role": "user",
                "content": prompt
            }],
            # temperature=1.0,  # 低温度确保输出稳定
            # max_tokens=10  # 限制输出长度，只需要TRUE/FALSE
        )
        
        # 提取响应内容
        result_text = response.choices[0].message.content.strip().upper()
        
        # 清理可能的标点符号和多余字符
        result_text = result_text.replace(".", "").replace(",", "").replace("!", "").replace("?", "")
        result_text = result_text.split()[0] if result_text.split() else result_text
        
        # 解析结果
        if result_text == "TRUE" or result_text.startswith("TRUE"):
            return True
        elif result_text == "FALSE" or result_text.startswith("FALSE"):
            return False
        else:
            # 如果模型没有按格式输出，尝试其他方式判断
            print(f"  Warning: Unexpected model output: '{result_text}'")
            # 尝试从输出中提取布尔值
            if "TRUE" in result_text or "CORRECT" in result_text or "YES" in result_text:
                return True
            elif "FALSE" in result_text or "INCORRECT" in result_text or "NO" in result_text or "WRONG" in result_text:
                return False
            return None
            
    except Exception as e:
        print(f"  Error calling model: {e}")
        return None


def process_json_file(filepath):
    """
    处理单个JSON文件，更新is_correct字段（仅修改此字段，其他字段保持不变）
    
    Args:
        filepath: JSON文件路径
    
    Returns:
        bool: 是否成功处理
    """
    try:
        # 读取JSON文件
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # 检查必要字段
        if 'extracted_answer' not in data:
            print(f"  Skipping: missing 'extracted_answer' field")
            return False
        
        if 'reference_answer' not in data:
            print(f"  Skipping: missing 'reference_answer' field")
            return False
        
        # 获取答案
        extracted_answer = data.get('extracted_answer')
        reference_answer = data.get('reference_answer')
        
        # 获取题目内容
        dataset_type = data.get('dataset_type', '')
        question_id = data.get('question_id')
        problem = ""
        if dataset_type and question_id is not None:
            problem = get_problem(dataset_type, question_id)
        
        # 判断答案是否正确
        print(f"  Extracted: {extracted_answer}")
        print(f"  Reference: {reference_answer}")
        if problem:
            # 显示题目的前100个字符
            problem_preview = problem[:100] + "..." if len(problem) > 100 else problem
            print(f"  Problem: {problem_preview}")
        
        is_correct = evaluate_answer(extracted_answer, reference_answer, problem)
        
        if is_correct is None:
            print(f"  Result: Could not determine (keeping original value: {data.get('is_correct')})")
            return False
        
        # 检查值是否真的改变了
        old_value = data.get('is_correct')
        if old_value == is_correct:
            print(f"  Result: {is_correct} (unchanged)")
            return True
        
        # 更新is_correct字段（仅此字段，其他字段保持不变）
        data['is_correct'] = is_correct
        
        # 保存文件（保持原有格式，只修改is_correct字段）
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        print(f"  Result: {is_correct} (was {old_value}) ✓")
        return True
        
    except json.JSONDecodeError as e:
        print(f"  Error parsing JSON: {e}")
        return False
    except Exception as e:
        print(f"  Error processing: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """
    主函数：遍历results目录下的所有JSON文件并重新判卷
    """
    if not os.path.exists(RESULTS_PATH):
        print(f"Error: Results directory '{RESULTS_PATH}' does not exist!")
        return
    
    # 获取所有JSON文件
    json_files = []
    for filename in os.listdir(RESULTS_PATH):
        if filename.endswith('.json'):
            json_files.append(os.path.join(RESULTS_PATH, filename))
    
    if not json_files:
        print(f"No JSON files found in {RESULTS_PATH}")
        return
    
    print(f"Found {len(json_files)} JSON files to process")
    print("=" * 60)
    
    # 统计信息
    processed = 0
    skipped = 0
    errors = 0
    
    # 处理每个文件
    for i, filepath in enumerate(json_files, 1):
        print(f"\n[{i}/{len(json_files)}] Processing: {os.path.basename(filepath)}")
        print("-" * 60)
        
        if process_json_file(filepath):
            processed += 1
        else:
            skipped += 1
    
    # 输出统计信息
    print("\n" + "=" * 60)
    print("Summary:")
    print(f"  Total files: {len(json_files)}")
    print(f"  Successfully processed: {processed}")
    print(f"  Skipped: {skipped}")
    print(f"  Errors: {errors}")
    print("=" * 60)


if __name__ == '__main__':
    main()
