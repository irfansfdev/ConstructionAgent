from src.agent import MODEL_BUSY, ask_guarded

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
        if answer == MODEL_BUSY:
            print(answer)
        else:
            print(answer or "Gemini was busy, please try again")
        print()
    print("Goodbye.")

if __name__ == "__main__":
    main()
