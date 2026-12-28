"""Optional smoke command with a synthetic passage."""
from app.services import grounding, llm

if __name__ == "__main__":
    messages, sources = grounding.prepare("What is energy measured in?", [
        dict(id="demo", page=1, filename="demo.txt", text="The SI unit of energy is the joule.")
    ])
    print(list(grounding.verified([llm.ask_llm(messages)], sources)))
