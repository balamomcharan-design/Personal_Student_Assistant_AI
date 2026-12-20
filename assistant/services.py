import json
import math
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class AIServiceError(Exception):
    """Raised when a configured AI provider cannot complete a request."""


def generate_with_ai(prompt, fallback, response_format=None):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return fallback

    body = json.dumps(
        {
            "model": os.getenv("AI_MODEL", "gpt-4o-mini"),
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a supportive academic assistant. Be accurate, concise, "
                        "student-friendly, and format lists clearly."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.6,
            **(
                {"response_format": {"type": response_format}}
                if response_format
                else {}
            ),
        }
    ).encode("utf-8")
    request = Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=25) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise AIServiceError(f"AI provider returned HTTP {error.code}: {detail[:300]}") from error
    except (URLError, TimeoutError) as error:
        raise AIServiceError(f"Could not reach the AI provider: {error}") from error
    except (json.JSONDecodeError, KeyError, IndexError, TypeError) as error:
        raise AIServiceError("The AI provider returned an unexpected response.") from error

    try:
        return payload["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError, AttributeError) as error:
        raise AIServiceError("The AI provider returned an unexpected response.") from error


def answer_student(message):
    if not isinstance(message, str):
        raise ValueError("Type a question before sending.")
    question = message.strip()
    if not question:
        raise ValueError("Type a question before sending.")
    fallback = local_answer(question)
    return generate_with_ai(
        f"Answer this college student's academic question in an approachable way:\n{question}",
        fallback,
    )


def local_answer(question):
    text = question.lower()
    if any(word in text for word in ("study plan", "schedule", "revise", "revision")):
        return (
            "Try 25-minute focused study blocks with 5-minute breaks. Start with the "
            "hardest topic, then use active recall: close your notes and explain the idea "
            "from memory. Add a short review tomorrow."
        )
    if any(word in text for word in ("python", "programming", "code", "coding")):
        return (
            "For programming, learn one concept at a time, write small programs, and "
            "debug your own errors. After the basics, build a project that solves a real "
            "problem and keep it in a version-controlled portfolio."
        )
    if any(word in text for word in ("exam", "test", "stress", "anxious")):
        return (
            "Break revision into small topics, practise questions without looking at "
            "notes, and protect your sleep. If exam stress feels overwhelming, talk to "
            "someone you trust or your campus support service."
        )
    return (
        "A good way to tackle this is to identify the key concept, explain it in your "
        "own words, and test yourself with a practice question. Share the subject or "
        "topic and I can help you make a more focused study plan."
    )


def create_study_plan(subjects, hours, mode):
    if not isinstance(subjects, str):
        raise ValueError("Enter your subjects as text.")
    names = [name.strip() for name in subjects.split(",") if name.strip()]
    if not names:
        raise ValueError("Enter at least one subject.")
    if len(names) > 10:
        raise ValueError("Please enter no more than 10 subjects.")
    try:
        hours = float(hours)
    except (TypeError, ValueError) as error:
        raise ValueError("Study hours must be a number.") from error
    if not math.isfinite(hours) or not 0.5 <= hours <= 12:
        raise ValueError("Choose between 0.5 and 12 study hours.")
    if mode not in ("daily", "weekly"):
        raise ValueError("Choose a daily or weekly plan.")

    count = len(names)
    if mode == "weekly":
        blocks_per_subject = max(1, round(hours * 60 / count))
        lines = [
            f"{['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'][i % 7]}: "
            f"{subject} — {blocks_per_subject} min of focused study"
            for i, subject in enumerate(names)
        ]
        return "Weekly study plan\n" + "\n".join(lines)

    total_minutes = int(hours * 60)
    if total_minutes < count * 15:
        raise ValueError("Allow at least 15 minutes for each subject in a daily plan.")
    base_minutes, extra_minutes = divmod(total_minutes, count)
    start_minute = 9 * 60
    lines = []
    for index, subject in enumerate(names):
        duration = base_minutes + (1 if index < extra_minutes else 0)
        start = f"{start_minute // 60:02d}:{start_minute % 60:02d}"
        lines.append(
            f"{start} — {subject}: {duration} min"
            + (", then take a 10-minute break" if index < count - 1 else "")
        )
        start_minute += duration + (10 if index < count - 1 else 0)
    return "Today's study plan\n" + "\n".join(lines)


def create_notes(subject, content):
    if not isinstance(subject, str) or not isinstance(content, str):
        raise ValueError("Enter a subject and study material as text.")
    text = content.strip()
    if not subject.strip() or len(text) < 30:
        raise ValueError("Enter a subject and at least 30 characters of study material.")
    fallback = summarize_text(text)
    return generate_with_ai(
        f"Create concise revision notes for {subject}. Use a short title, bullet points, "
        f"and key terms. Use only this source material:\n{text}",
        fallback,
    )


def summarize_text(text):
    sentences = [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", text) if sentence.strip()]
    selected = sentences[: min(4, max(2, len(sentences) // 2))]
    return "\n".join(f"• {sentence}" for sentence in selected)


def create_quiz(subject, content, count):
    if not isinstance(subject, str) or not isinstance(content, str):
        raise ValueError("Enter a subject and study material as text.")
    text = content.strip()
    if not subject.strip() or len(text) < 30:
        raise ValueError("Enter a subject and at least 30 characters of study material.")
    try:
        count = int(count)
    except (TypeError, ValueError) as error:
        raise ValueError("Question count must be a whole number.") from error
    if not 1 <= count <= 10:
        raise ValueError("Choose between 1 and 10 questions.")
    fallback = build_text_quiz(subject, text, count)
    generated = generate_with_ai(
        f"Create exactly {count} multiple-choice questions about {subject}, using only the "
        "provided study material. Return a JSON object with a 'questions' array. Each "
        "question must have a concise 'question' string, exactly four distinct 'options' "
        "strings, and an integer 'answer_index' from 0 to 3. Do not include the answer "
        "in the question text.\nStudy material:\n"
        f"{text}",
        json.dumps({"questions": fallback}),
        response_format="json_object",
    )
    try:
        payload = json.loads(generated)
        questions = payload["questions"]
        if not isinstance(questions, list) or len(questions) != count:
            raise ValueError
        normalized = []
        for item in questions:
            if not isinstance(item, dict):
                raise ValueError
            question = item.get("question")
            options = item.get("options")
            answer_index = item.get("answer_index")
            if (
                not isinstance(question, str)
                or not question.strip()
                or not isinstance(options, list)
                or len(options) != 4
                or any(not isinstance(option, str) or not option.strip() for option in options)
                or len({option.strip().casefold() for option in options}) != 4
                or type(answer_index) is not int
                or not 0 <= answer_index < 4
            ):
                raise ValueError
            normalized.append(
                {
                    "question": question.strip(),
                    "options": [option.strip() for option in options],
                    "answer_index": answer_index,
                }
            )
        return normalized
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        raise AIServiceError(
            "The AI provider returned an invalid quiz. Please try again or use built-in mode."
        ) from error


def build_text_quiz(subject, text, count):
    sentences = [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+", text)
        if len(sentence.strip()) >= 12
    ]
    if len(sentences) < 2:
        raise ValueError("Add at least two sentences so a practice question can be created.")
    stop_words = {
        "about", "after", "also", "and", "are", "because", "been", "before", "being",
        "between", "both", "each", "from", "have", "into", "more", "most", "only",
        "other", "some", "such", "than", "that", "their", "there", "these", "they",
        "this", "those", "through", "under", "very", "which", "while", "with",
    }
    terms_by_sentence = [
        list(
            dict.fromkeys(
                term.lower()
                for term in re.findall(r"\b[A-Za-z][A-Za-z-]{3,}\b", sentence)
                if term.lower() not in stop_words
            )
        )
        for sentence in sentences
    ]
    usable_sentences = [
        (sentence, terms)
        for sentence, terms in zip(sentences, terms_by_sentence)
        if terms
    ]
    vocabulary = list(dict.fromkeys(term for _, terms in usable_sentences for term in terms))
    if len(usable_sentences) < 2 or len(vocabulary) < 4:
        raise ValueError(
            "Add more study material with at least two sentences and four distinct key terms."
        )

    questions = []
    for index in range(count):
        sentence, terms = usable_sentences[index % len(usable_sentences)]
        answer = sorted(terms, key=len, reverse=True)[
            (index // len(usable_sentences)) % len(terms)
        ]
        options = [answer] + [term for term in vocabulary if term != answer][:3]
        correct_index = index % 4
        options.insert(correct_index, options.pop(0))
        question_sentence = re.sub(
            rf"\b{re.escape(answer)}\b", "_____", sentence, count=1, flags=re.IGNORECASE
        )
        questions.append(
            {
                "question": f"Complete the statement: {question_sentence}",
                "options": options,
                "answer_index": correct_index,
            }
        )
    return questions


def career_guidance(interests):
    if not isinstance(interests, str):
        raise ValueError("Tell me what subjects or activities interest you.")
    interest = interests.strip()
    if not interest:
        raise ValueError("Tell me what subjects or activities interest you.")
    fallback = (
        f"Based on your interest in {interest}, explore software development, data "
        "analytics, and user-experience design. Start with Python or JavaScript, Git, "
        "and problem-solving; then build a small project connected to your interests. "
        "Try a beginner portfolio, campus projects, and internships to learn which path fits."
    )
    return generate_with_ai(
        f"Suggest a realistic learning roadmap and three possible technology career paths "
        f"for a college student interested in: {interest}. Include beginner-friendly skills "
        "and a project idea.",
        fallback,
    )
