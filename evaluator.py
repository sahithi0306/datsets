"""
Evaluation Suite - 40-question benchmark for GitaDBX
"""

import json
import random
from typing import List, Dict
from gita_engine import GitaEngine
from config import Config


class EvalQuestion:
    def __init__(self, category: str, question: str, check_fn=None):
        self.category = category
        self.question = question
        self.check_fn = check_fn or (lambda x: True)
        self.passed = False


class Evaluator:
    def __init__(self, engine: GitaEngine):
        self.engine = engine
        self.questions = []
        self.results = {
            "quiz": {"passed": 0, "total": 0},
            "query": {"passed": 0, "total": 0},
            "explain": {"passed": 0, "total": 0},
            "xref": {"passed": 0, "total": 0},
        }
        self._build_questions()
    
    def _build_questions(self):
        quiz_qs = [EvalQuestion("quiz", "Generate quiz question", lambda: self.engine.generate_quiz_question() is not None and "question" in self.engine.generate_quiz_question() and "correct" in self.engine.generate_quiz_question())] * 10
        
        query_questions = [
            "How many verses are in chapter 1?",
            "Show me all verses from chapter 2",
            "Find verses with 'dharma' in them",
            "What is the meaning of the first verse?",
            "Show chapter statistics",
            "Find verses mentioning 'karma'",
            "Get verses from chapter 5 verse 10",
            "Count total verses in the dataset",
            "Show me the longest verse",
            "Find verses with 'yoga' concept",
        ]
        
        query_qs = [EvalQuestion("query", q, lambda q=q: self._check_query(q)) for q in query_questions]
        
        explain_questions = [
            "What does Dharma mean in the Gita?",
            "Explain the concept of Karma",
            "What is Bhakti Yoga?",
            "Describe the role of Arjuna",
            "What is the main teaching about duty?",
            "Explain Krishna's advice to Arjuna",
            "What is the significance of the Gita?",
            "Describe Jnana Yoga",
            "What is the path of renunciation?",
            "Explain the nature of the soul according to Gita",
        ]
        
        explain_qs = [EvalQuestion("explain", q, lambda q=q: self._check_explain(q)) for q in explain_questions]
        
        xref_terms = ["dharma", "karma", "yoga", "arjuna", "krishna", "action", "knowledge", "devotion", "liberation", "soul"]
        
        xref_qs = [EvalQuestion("xref", f"Find verses about {term}", lambda t=term: self._check_xref(t)) for term in xref_terms]
        
        self.questions = quiz_qs + query_qs + explain_qs + xref_qs
        random.shuffle(self.questions)
    
    def _check_query(self, question: str) -> bool:
        result = self.engine.run_query(question)
        return result["ok"] and result["df"] is not None
    
    def _check_explain(self, question: str) -> bool:
        result = self.engine.run_query(question)
        if result["ok"] and result["df"] is not None:
            explanation = self.engine.explain(question, result["df"])
            return len(explanation) > 20
        return False
    
    def _check_xref(self, term: str) -> bool:
        results = self.engine.find_related_verses(term, limit=5)
        return len(results) > 0
    
    def run_all(self) -> Dict:
        print("\n" + "="*80)
        print("🎯 GITADBX EVALUATION SUITE - 40 QUESTIONS")
        print("="*80 + "\n")
        
        passed_total = 0
        failed_total = 0
        
        for i, q in enumerate(self.questions, 1):
            try:
                result = q.check_fn()
                q.passed = result if isinstance(result, bool) else bool(result)
                
                self.results[q.category]["total"] += 1
                if q.passed:
                    self.results[q.category]["passed"] += 1
                    passed_total += 1
                    status = "✅"
                else:
                    failed_total += 1
                    status = "❌"
                
                if Config.EVAL_SHOW_DETAILS:
                    print(f"{status} Q{i:2d} [{q.category:7s}] {q.question[:50]}")
            
            except Exception as e:
                self.results[q.category]["total"] += 1
                failed_total += 1
                if Config.EVAL_SHOW_DETAILS:
                    print(f"❌ Q{i:2d} [{q.category:7s}] {q.question[:50]}")
        
        total = passed_total + failed_total
        percentage = (passed_total / total * 100) if total > 0 else 0
        
        print("\n" + "="*80)
        print("📊 EVALUATION RESULTS")
        print("="*80)
        print(f"\nOverall Score: {passed_total}/{total} ({percentage:.1f}%)\n")
        
        for category, stats in self.results.items():
            if stats["total"] > 0:
                cat_pct = (stats["passed"] / stats["total"] * 100)
                print(f"  {category.upper():15s} {stats['passed']:2d}/{stats['total']:2d} ({cat_pct:5.1f}%)")
        
        print("\n" + "="*80)
        
        return {
            "total": total,
            "passed": passed_total,
            "failed": failed_total,
            "percentage": percentage,
            "by_category": self.results
        }


def run_evaluation(csv_path: str):
    try:
        print(f"📂 Loading: {csv_path}")
        engine = GitaEngine(csv_path)
        evaluator = Evaluator(engine)
        results = evaluator.run_all()
        
        with open("eval_results.json", "w") as f:
            json.dump(results, f, indent=2)
        print(f"\n💾 Results saved to eval_results.json")
        
        return results
    
    except Exception as e:
        print(f"\n❌ Evaluation failed: {e}")
        return None


if __name__ == "__main__":
    import sys
    csv_path = sys.argv[1] if len(sys.argv) > 1 else "gita.csv"
    run_evaluation(csv_path)
