"""
Core GitaDBX Engine - Business Logic Module
Handles: Rate limiting, SQL generation, querying, explanations, quizzes, cross-references
"""

import os
import re
import time
import json
import threading
import warnings
import duckdb
import pandas as pd
import numpy as np
from collections import deque
from typing import Dict, List, Tuple, Optional
from groq import Groq
from config import Config

warnings.filterwarnings("ignore")


class RateLimiter:
    """Thread-safe rate limiter for API calls"""
    
    def __init__(self, max_calls: int = 12, window: int = 60):
        self.max_calls = max_calls
        self.window = window
        self.calls = deque()
        self.lock = threading.Lock()

    def wait_if_needed(self):
        """Apply rate limit if needed"""
        with self.lock:
            now = time.time()
            while self.calls and self.calls[0] < now - self.window:
                self.calls.popleft()

            if len(self.calls) >= self.max_calls:
                sleep_time = self.window - (now - self.calls[0]) + 0.1
                if sleep_time > 0:
                    time.sleep(min(sleep_time, 2))
                self.calls.clear()

            self.calls.append(now)


def auto_detect_columns(df: pd.DataFrame) -> Tuple[Dict, List]:
    """Auto-detect column types from dataset"""
    cols = df.columns.tolist()
    cols_lower = [c.lower() for c in cols]

    detected = {
        "chapter": None,
        "verse": None,
        "id": None,
        "english": None,
        "hindi": None,
        "telugu": None,
        "sanskrit": None,
        "sloka": None,
        "text": None,
        "meaning": None,
        "translation": None,
    }

    for i, col_lower in enumerate(cols_lower):
        col = cols[i]

        if "chapter" in col_lower or col_lower == "ch":
            detected["chapter"] = col
        elif "verse" in col_lower or col_lower == "vs":
            detected["verse"] = col
        elif col_lower == "id" or "bg" in col_lower:
            detected["id"] = col
        elif "engmeaning" in col_lower or "eng_meaning" in col_lower or ("english" in col_lower and "meaning" in col_lower):
            detected["english"] = col
        elif "english" in col_lower or "eng" in col_lower:
            detected["english"] = col
        elif "hinmeaning" in col_lower or "hin_meaning" in col_lower or ("hindi" in col_lower and "meaning" in col_lower):
            detected["hindi"] = col
        elif "hindi" in col_lower or "hin" in col_lower:
            detected["hindi"] = col
        elif "te_translation" in col_lower or "telugu" in col_lower or "tel" in col_lower:
            detected["telugu"] = col
        elif "sloka" in col_lower or "shloka" in col_lower or "sanskrit" in col_lower:
            detected["sanskrit"] = col
        elif "meaning" in col_lower:
            detected["meaning"] = col
        elif "translation" in col_lower:
            detected["translation"] = col
        elif "text" in col_lower or "content" in col_lower:
            detected["text"] = col

    return detected, cols


class GitaEngine:
    """Core Gita database and AI engine"""
    
    def __init__(self, csv_path: str):
        """Initialize engine with CSV file"""
        self.csv_path = csv_path
        self.df_raw = None
        self.conn = None
        self.col_detect = {}
        self.all_cols = []
        self.total_rows = 0
        self.chapters = 0
        
        # Initialize Groq client
        self.client = Groq(api_key=Config.GROQ_API_KEY)
        self.rate_limiter = RateLimiter(
            max_calls=Config.RATE_LIMIT_CALLS,
            window=Config.RATE_LIMIT_WINDOW
        )
        
        # Load CSV and initialize
        self._load_csv()
        self._init_duckdb()
    
    def _load_csv(self):
        """Load CSV file"""
        if not os.path.exists(self.csv_path):
            raise FileNotFoundError(f"CSV file not found: {self.csv_path}")
        
        self.df_raw = pd.read_csv(self.csv_path)
        self.col_detect, self.all_cols = auto_detect_columns(self.df_raw)
        self.df_raw = self.df_raw.fillna("")
        self.total_rows = len(self.df_raw)
        self.chapters = int(self.df_raw[self.col_detect["chapter"]].nunique()) if self.col_detect["chapter"] else 1
        
        print(f"✅ CSV Loaded: {os.path.basename(self.csv_path)}")
        print(f"   Rows: {self.total_rows:,} | Columns: {len(self.all_cols)} | Chapters: {self.chapters}")
    
    def _init_duckdb(self):
        """Initialize DuckDB connection"""
        self.conn = duckdb.connect(":memory:")
        self.conn.execute(f"CREATE TABLE gita AS SELECT * FROM read_csv_auto('{self.csv_path}', header=True)")
        
        if self.col_detect["chapter"]:
            try:
                self.conn.execute(f"CREATE INDEX idx_chapter ON gita({self.col_detect['chapter']})")
            except:
                pass
        
        print(f"📊 DuckDB Ready: {self.total_rows:,} rows · {self.chapters} chapters\n")
    
    def is_telugu(self, text: str) -> bool:
        """Detect if text contains Telugu script"""
        telugu_pattern = re.compile(r'[\u0C00-\u0C7F]')
        if telugu_pattern.search(text):
            return True
        
        telugu_keywords = ["telugu lo", "telugulo", "telugu లో", "తెలుగు", "అర్థం", "వివరణ", "సమాధానం"]
        text_lower = text.lower()
        for kw in telugu_keywords:
            if kw.lower() in text_lower:
                return True
        return False
    
    def get_language_instruction(self, question: str) -> str:
        """Return language instruction based on question script"""
        if self.is_telugu(question):
            return "IMPORTANT: The user has asked in Telugu. You MUST respond entirely in Telugu language (తెలుగు లిపిలో సమాధానం ఇవ్వండి). Use Telugu script throughout your answer."
        return "Respond in English."
    
    def generate_sql(self, question: str, retry: int = 0) -> str:
        """Generate SQL from natural language with retry logic"""
        max_retries = 1
        
        try:
            self.rate_limiter.wait_if_needed()
            
            cols_list = ", ".join(self.all_cols[:15])
            
            system = f"""Convert English to DuckDB SQL. Return ONLY SQL (no markdown, no backticks).
Table: gita | Columns: {cols_list}
Rules:
1. Use exact column names from the list above
2. Add LIMIT 20 unless aggregating
3. Use GROUP BY for aggregations
4. Return valid DuckDB syntax only
5. Do NOT use subqueries unless necessary"""
            
            resp = self.client.chat.completions.create(
                model=Config.LLM_MODEL,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": f"Q: {question}\n\nSQL:"}
                ],
                temperature=0,
                max_tokens=250,
            )
            
            sql = resp.choices[0].message.content.strip()
            sql = re.sub(r"```.*?```", "", sql, flags=re.DOTALL).strip()
            
            # Validate SQL
            self._validate_sql(sql)
            return sql
            
        except Exception as e:
            if retry < max_retries:
                print(f"⚠️  SQL generation retry {retry + 1}/{max_retries}: {str(e)[:50]}")
                time.sleep(1)
                return self.generate_sql(question, retry + 1)
            else:
                raise
    
    def _validate_sql(self, sql: str):
        """Validate SQL before execution"""
        sql_upper = sql.upper()
        
        # Check for dangerous operations
        dangerous_keywords = ["DROP", "DELETE", "TRUNCATE", "ALTER", "INSERT", "UPDATE"]
        for keyword in dangerous_keywords:
            if keyword in sql_upper:
                raise ValueError(f"❌ SQL validation failed: {keyword} not allowed")
        
        # Must have SELECT
        if "SELECT" not in sql_upper:
            raise ValueError("❌ SQL validation failed: Must start with SELECT")
        
        # Limit check for non-aggregates
        if "GROUP BY" not in sql_upper and "LIMIT" not in sql_upper:
            raise ValueError("❌ SQL validation failed: Add LIMIT for non-aggregate queries")
    
    def run_query(self, question: str) -> Dict:
        """Execute SQL query with error handling"""
        try:
            sql = self.generate_sql(question)
            df = self.conn.execute(sql).df()
            return {"ok": True, "sql": sql, "df": df, "error": None}
        except Exception as e:
            return {"ok": False, "sql": "", "df": None, "error": str(e)[:150]}
    
    def explain(self, question: str, df: Optional[pd.DataFrame]) -> str:
        """Generate explanation with language awareness"""
        self.rate_limiter.wait_if_needed()
        
        if df is None or df.empty:
            data_text = "No results found."
        else:
            data_text = df.to_string(index=False, max_rows=8)
        
        lang_instruction = self.get_language_instruction(question)
        
        system = f"""Answer concisely (80-120 words). Be scholarly. End with one insight.
{lang_instruction}"""
        
        resp = self.client.chat.completions.create(
            model=Config.LLM_MODEL,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": f"Data:\n{data_text}\n\nQ: {question}"}
            ],
            temperature=Config.LLM_TEMPERATURE,
            max_tokens=Config.LLM_MAX_TOKENS,
        )
        
        return resp.choices[0].message.content.strip()
    
    def generate_quiz_question(self) -> Dict:
        """Generate a quiz question from random verse"""
        try:
            row = self.df_raw.sample(1).iloc[0]
            
            text_col = (self.col_detect["english"] or self.col_detect["meaning"] or
                       self.col_detect["telugu"] or self.col_detect["hindi"] or
                       self.col_detect["text"] or self.all_cols[0])
            
            text_content = str(row.get(text_col, ""))[:150]
            
            chapter = row.get(self.col_detect["chapter"], "?") if self.col_detect["chapter"] else "?"
            verse = row.get(self.col_detect["verse"], "?") if self.col_detect["verse"] else "?"
            
            self.rate_limiter.wait_if_needed()
            
            resp = self.client.chat.completions.create(
                model=Config.LLM_MODEL,
                messages=[
                    {"role": "system", "content": 'Generate 4 ENGLISH concepts related to Bhagavad Gita. Return valid JSON: {"correct": "concept", "options": ["c1", "c2", "c3", "c4"]}'}
                    , {"role": "user", "content": f"Verse excerpt: {text_content}\n\nJSON:"}
                ],
                temperature=0.7,
                max_tokens=200,
            )
            
            try:
                result = json.loads(resp.choices[0].message.content.strip())
                options = result.get("options", [])
                correct = result.get("correct", "")
                
                if not options or len(options) < 4:
                    raise ValueError("Invalid options")
            except:
                options = ["Duty (Dharma)", "Knowledge (Jnana)", "Devotion (Bhakti)", "Liberation (Moksha)"]
                correct = "Duty (Dharma)"
            
            options_copy = options.copy()
            np.random.shuffle(options_copy)
            
            return {
                "question": f"What concept is emphasized in this verse?\n\nVerse (Ch {chapter}:{verse})\n\n\"{text_content}\"",
                "options": options_copy,
                "correct": correct,
                "chapter": chapter,
                "verse": verse,
                "text": text_content
            }
        
        except Exception as e:
            print(f"Error generating question: {e}")
            return {
                "question": "What is the primary teaching of Bhagavad Gita?",
                "options": ["Duty and Action", "Meditation Only", "Surrender to Gods", "Rejection of World"],
                "correct": "Duty and Action",
                "chapter": "?",
                "verse": "?"
            }
    
    def check_quiz_answer(self, user_answer: str, correct_answer: str, verse_context: str = "") -> Dict:
        """Check quiz answer and generate feedback"""
        user_ans_normalized = user_answer.strip().lower()
        correct_ans_normalized = correct_answer.strip().lower()
        
        is_correct = (user_ans_normalized == correct_ans_normalized or
                     user_ans_normalized in correct_ans_normalized or
                     correct_ans_normalized in user_ans_normalized)
        
        if is_correct:
            result_message = "✅ CORRECT! Excellent understanding of the Gita!"
        else:
            result_message = f"❌ INCORRECT\n\n📌 Correct Answer: {correct_answer}"
        
        self.rate_limiter.wait_if_needed()
        
        try:
            resp = self.client.chat.completions.create(
                model=Config.LLM_MODEL,
                messages=[
                    {"role": "system", "content": "Explain the concept briefly in simple English (60-80 words). Focus on philosophical significance."}
                    , {"role": "user", "content": f"Concept: {correct_answer}\n\nVerse Context: {verse_context}\n\nExplain:"}
                ],
                temperature=0.6,
                max_tokens=150,
            )
            explanation = resp.choices[0].message.content.strip()
        except Exception as e:
            explanation = f"This is a key concept in the Bhagavad Gita teachings."
        
        return {
            "is_correct": is_correct,
            "message": result_message,
            "explanation": explanation,
            "correct_answer": correct_answer,
            "user_answer": user_answer
        }
    
    def get_chapter_stats(self) -> Dict:
        """Generate chapter statistics"""
        try:
            if not self.col_detect["chapter"]:
                return {
                    "chapters": 1,
                    "total_verses": self.total_rows,
                    "stats": []
                }
            
            stats = self.df_raw.groupby(self.col_detect["chapter"]).size().reset_index(name='Verses')
            stats = stats.sort_values(self.col_detect["chapter"]).astype({self.col_detect["chapter"]: int})
            
            return {
                "chapters": len(stats),
                "total_verses": stats['Verses'].sum(),
                "avg_per_chapter": stats['Verses'].mean(),
                "stats": stats.to_dict('records')
            }
        except Exception as e:
            return {"error": str(e)[:100]}
    
    def find_related_verses(self, search_term: str, limit: int = 10) -> List[Dict]:
        """Find related verses across all text columns"""
        try:
            # Extract clean keyword
            filler_pattern = (
                r"^\s*(find|search|show|get|look for|verses?|slokas?|shlokas?|"
                r"about|related to|on|for|me|us|link|links|cross[\s-]?ref(?:erence)?s?|"
                r"in the gita|from gita|of gita)\s+"
            )
            clean_term = re.sub(filler_pattern, "", search_term.strip(), flags=re.IGNORECASE).strip()
            clean_term = re.sub(filler_pattern, "", clean_term, flags=re.IGNORECASE).strip()
            
            if len(clean_term) < 2:
                clean_term = search_term.strip()
            
            if not clean_term:
                return []
            
            # Search across all string columns
            mask = pd.Series([False] * len(self.df_raw), index=self.df_raw.index)
            for col in self.all_cols:
                if self.df_raw[col].dtype == object:
                    col_mask = self.df_raw[col].astype(str).str.contains(
                        re.escape(clean_term), case=False, na=False, regex=True
                    )
                    mask = mask | col_mask
            
            related = self.df_raw[mask].head(limit)
            
            # If no matches, try semantic expansion
            if len(related) == 0:
                self.rate_limiter.wait_if_needed()
                try:
                    kw_resp = self.client.chat.completions.create(
                        model=Config.LLM_MODEL,
                        messages=[
                            {"role": "system", "content": "You are a Bhagavad Gita scholar. Given a concept, return 5 closely related English keywords. Return ONLY JSON array: [\"keyword1\", \"keyword2\", \"keyword3\", \"keyword4\", \"keyword5\"]"}
                            , {"role": "user", "content": f"Concept: {clean_term}"}
                        ],
                        temperature=0.3,
                        max_tokens=100,
                    )
                    kw_text = kw_resp.choices[0].message.content.strip()
                    kw_text = re.sub(r"```.*?```", "", kw_text, flags=re.DOTALL).strip()
                    keywords = json.loads(kw_text)
                except:
                    keywords = [clean_term]
                
                for kw in keywords:
                    for col in self.all_cols:
                        if self.df_raw[col].dtype == object:
                            col_mask = self.df_raw[col].astype(str).str.contains(
                                re.escape(kw), case=False, na=False, regex=True
                            )
                            mask = mask | col_mask
                related = self.df_raw[mask].head(limit)
            
            # Format results
            results = []
            for _, row in related.iterrows():
                ch = row.get(self.col_detect["chapter"], "?") if self.col_detect["chapter"] else "?"
                vs = row.get(self.col_detect["verse"], "?") if self.col_detect["verse"] else "?"
                verse_id = row.get(self.col_detect["id"], "") if self.col_detect["id"] else ""
                
                primary_col = (self.col_detect["english"] or self.col_detect["meaning"] or
                              self.col_detect["telugu"] or self.col_detect["hindi"] or
                              self.col_detect["text"] or self.all_cols[0])
                
                primary_text = str(row.get(primary_col, "")).strip()
                
                results.append({
                    "chapter": ch,
                    "verse": vs,
                    "id": verse_id,
                    "text": primary_text,
                    "search_term": clean_term
                })
            
            return results
        
        except Exception as e:
            print(f"Error in cross-reference: {str(e)}")
            return []
