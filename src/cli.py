from src.agent import ask_guarded

def main():
    print("Karachi Construction Regulations Assistant (KBTPR 2002)")
    print("Sawal poochein (English ya Roman Urdu). Band karne ke liye 'exit' likhein.\n")
    while True:
        try:
            q = input("Ask your question (write exit to close): ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not q:
            continue
        if q.lower() in {"exit", "quit"}:
            break
        answer = ask_guarded(q)
        print(answer or "Gemini was busy, please try again")
        print()
    print("Goodbye.")

if __name__ == "__main__":
    main()
