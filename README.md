# 🕉️ GitaDBX - Complete Refactored Code

## 📁 File Structure

```
config.py          # Configuration management (env vars)
gita_engine.py     # Core business logic (~700 lines)
evaluator.py       # 40-question evaluation suite
cli.py             # Command-line interface
requirements.txt   # Dependencies
.env.example       # Environment config template
.gitignore         # Git ignore rules
```

## 🚀 Quick Start

### 1. Setup (One-time)
```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add your GROQ_API_KEY
```

### 2. Run Evaluation (40 Questions)
```bash
python cli.py gita.csv --eval
```

**Output**: `eval_results.json` with score by category

### 3. Interactive Mode
```bash
python cli.py gita.csv
```

Then type: `quiz`, `stats`, `xref karma`, or ask questions

### 4. Batch Queries
```bash
python cli.py gita.csv "How many verses?" "Find karma verses"
```

## 🔍 Key Features

✅ **Security**: API key in `.env` (never committed)
✅ **SQL Validation + Retry**: Safe query execution with error recovery
✅ **Language Detection**: Auto-detect Telugu/English responses  
✅ **Rate Limiting**: Thread-safe, prevents API abuse
✅ **40-Question Evaluation**: Full test suite with scoring
✅ **Multi-Dataset Support**: Works with different Gita CSV formats

## 🎓 Core Classes

**GitaEngine** - Main engine class
- `run_query(question)` - Execute natural language query
- `explain(question, df)` - Generate AI explanation
- `generate_quiz_question()` - Create quiz
- `check_quiz_answer(user_ans, correct_ans)` - Grade answer
- `find_related_verses(term)` - Search by keyword
- `get_chapter_stats()` - Get statistics

**Evaluator** - Test suite (40 questions)
- 10 Quiz tests
- 10 SQL query tests
- 10 Explanation tests
- 10 Cross-reference tests

## 📊 Sample Output

```
================================================================================
🎯 GITADBX EVALUATION SUITE - 40 QUESTIONS
================================================================================

Overall Score: 32/40 (80.0%)

  QUIZ             10/10 (100.0%)
  QUERY             8/10 ( 80.0%)
  EXPLAIN           6/10 ( 60.0%)
  XREF             10/10 (100.0%)
```

## ⚠️ Important

- **Never commit `.env`** - it's in `.gitignore`
- Add your `GROQ_API_KEY` to `.env`
- Place CSV file in repo root
- Run `python cli.py gita.csv --eval` to test

---

**Total execution time**: 2-3 minutes per dataset
