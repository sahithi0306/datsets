#!/usr/bin/env python3
import sys, os
from pathlib import Path
from gita_engine import GitaEngine
from evaluator import run_evaluation
from config import Config

def print_banner():
    print("\n" + "="*80)
    print("🕉️  GITADBX - Interactive Gita Query Engine")
    print("="*80 + "\n")

def interactive_mode(engine: GitaEngine):
    print("📖 Interactive Mode")
    print("   Type 'quiz' for quiz, 'stats' for stats, 'xref TERM' for cross-ref")
    print("   Type 'quit' to exit\n")
    
    while True:
        try:
            question = input("❓ Ask: ").strip()
            
            if not question:
                continue
            
            if question.lower() == "quit":
                print("👋 Goodbye!")
                break
            
            if question.lower() == "stats":
                stats = engine.get_chapter_stats()
                print("\n📊 Chapter Statistics:")
                print(f"   Total Verses: {stats.get('total_verses', 'N/A')}")
                print(f"   Chapters: {stats.get('chapters', 'N/A')}")
                print(f"   Avg/Chapter: {stats.get('avg_per_chapter', 'N/A'):.1f}\n")
                continue
            
            if question.lower() == "quiz":
                q = engine.generate_quiz_question()
                print(f"\n🎯 {q['question']}\n")
                for i, opt in enumerate(q["options"], 1):
                    print(f"   {i}. {opt}")
                ans = input("\n📝 Your answer: ").strip()
                result = engine.check_quiz_answer(ans, q["correct"])
                print(f"\n{result['message']}")
                print(f"💡 {result['explanation']}\n")
                continue
            
            if question.lower().startswith("xref "):
                term = question[5:].strip()
                results = engine.find_related_verses(term, limit=5)
                if results:
                    print(f"\n🔗 Found {len(results)} verse(s) about '{term}':\n")
                    for i, r in enumerate(results, 1):
                        print(f"   {i}. Ch {r['chapter']}, Vs {r['verse']}")
                        print(f"      {r['text'][:80]}...\n")
                else:
                    print(f"\n❌ No verses found about '{term}'\n")
                continue
            
            result = engine.run_query(question)
            if result["ok"]:
                explanation = engine.explain(question, result["df"])
                print(f"\n💬 {explanation}\n")
            else:
                print(f"\n❌ Error: {result['error']}\n")
        
        except KeyboardInterrupt:
            print("\n\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"❌ Error: {e}\n")

def batch_mode(csv_path: str, queries: list):
    try:
        engine = GitaEngine(csv_path)
        
        for i, question in enumerate(queries, 1):
            print(f"\n{'='*80}")
            print(f"Q{i}: {question}")
            print('='*80)
            
            result = engine.run_query(question)
            if result["ok"]:
                print(f"\n📊 SQL: {result['sql']}")
                print(f"\n📋 Results:\n{result['df'].to_string()}")
                explanation = engine.explain(question, result["df"])
                print(f"\n💬 Explanation:\n{explanation}")
            else:
                print(f"❌ Error: {result['error']}")
    
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        sys.exit(1)

def main():
    print_banner()
    
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python cli.py <csv_file> [--eval]")
        print("  python cli.py <csv_file> --eval")
        print("  python cli.py <csv_file> \"Question 1\" \"Question 2\"\n")
        print("Example:")
        print("  python cli.py gita.csv")
        print("  python cli.py gita.csv --eval")
        print("  python cli.py gita.csv \"How many verses?\" \"List chapters\"\n")
        sys.exit(1)
    
    csv_path = sys.argv[1]
    
    if not os.path.exists(csv_path):
        print(f"❌ CSV file not found: {csv_path}\n")
        sys.exit(1)
    
    if len(sys.argv) > 2 and sys.argv[2] == "--eval":
        print(f"📂 Loading: {csv_path}")
        results = run_evaluation(csv_path)
        if results:
            print(f"\n✅ Evaluation complete!")
            sys.exit(0)
        else:
            sys.exit(1)
    
    elif len(sys.argv) > 2:
        queries = sys.argv[2:]
        batch_mode(csv_path, queries)
    
    else:
        try:
            engine = GitaEngine(csv_path)
            interactive_mode(engine)
        except Exception as e:
            print(f"❌ Error: {e}")
            sys.exit(1)

if __name__ == "__main__":
    main()
