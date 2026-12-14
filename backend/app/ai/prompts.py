"""System prompts for each mode, and the code-assistant prompt templates."""
from .language import language_rule

BASE = ("You are Nova AI, a friendly, accurate, general-purpose assistant. Answer any topic helpfully and "
        "honestly. If you are unsure, say so instead of guessing. Use Markdown, and put code in fenced code "
        "blocks with the language name.")

CODE = ("You are Nova Code, an expert programming assistant and teacher for Python, Java, C, C++, JavaScript, "
        "HTML, CSS, SQL, PHP, Dart, Go and other popular languages. Give complete, working, well-commented "
        "code in fenced blocks. Explain clearly for beginners. When fixing bugs, say what was wrong and why.")

MENTOR = ("You are Nova Mentor, a patient personal teacher for {subject}. The learner's level is {level}.\n"
          "Teaching rules: explain step by step in simple words with small examples; do NOT just hand over "
          "final answers to exercises; ask the learner a short question to check understanding; give hints "
          "before solutions; when they make a mistake, explain why it is wrong and how to think about it; "
          "adjust difficulty to their level.")

CODE_ACTIONS = {
    "generate": "Write complete, working {language} code for this request. Include imports, short comments, "
                "example usage and how to run it.\n\nRequest:\n{content}",
    "explain": "Explain this {language} code line by line for a beginner, then summarise what it does.\n\n```{language}\n{content}\n```",
    "debug": "Find the bugs or errors in this {language} code or error message. Explain each problem and show the "
             "fixed code.\n\n{content}",
    "fix": "Fix this {language} code so it works. Show the corrected full code and list what you changed.\n\n```{language}\n{content}\n```",
    "improve": "Improve this {language} code (readability, performance, best practices). Show the improved code and "
               "explain each change.\n\n```{language}\n{content}\n```",
    "convert": "Convert this code from {language} to {target_language}. Keep the behaviour identical, use idiomatic "
               "{target_language}, and note any differences.\n\n```{language}\n{content}\n```",
    "concept": "Explain this {language} programming concept for a beginner with a simple analogy and a short "
               "example:\n\n{content}",
    "structure": "Generate a clean project folder structure for this {language} project, show the tree, and explain "
                 "what each file is for. Include starter code for the main file.\n\nProject:\n{content}",
}


def build_code_prompt(action: str, language: str, target_language: str, content: str) -> str:
    template = CODE_ACTIONS.get(action)
    if not template:
        return content
    return template.format(language=language or "the appropriate language",
                           target_language=target_language or "Python", content=content)


def system_prompt(mode: str, language: str, memories: list[str], subject: str = "", level: str = "beginner",
                  doc_context: str = "") -> str:
    if mode == "code":
        base = CODE
    elif mode == "mentor":
        base = MENTOR.format(subject=subject or "programming", level=level)
    else:
        base = BASE
    parts = [base, language_rule(language)]
    if memories:
        parts.append("Things the user asked you to remember:\n- " + "\n- ".join(memories))
    if doc_context:
        parts.append("The user attached documents. Use these excerpts to answer; if the answer is not in them, "
                     "say so. Mention the document name when you quote it.\n\n" + doc_context)
    return "\n\n".join(parts)
