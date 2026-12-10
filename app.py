"""English Grammar Level Test — dynamic Groq questions + offline backup."""
import json
import os
import random
import re
import secrets

import streamlit as st
from groq import Groq

MODEL = "openai/gpt-oss-20b"
TOPICS = {
    "Subject-verb agreement": "easy",
    "Articles": "easy",
    "Prepositions": "easy",
    "Pronouns": "medium",
    "Verb tenses": "medium",
    "Modal verbs": "medium",
    "Conditionals": "medium",
    "Passive voice": "hard",
    "Reported speech": "hard",
    "Inversion": "hard",
}

BACKUP = [('Subject-verb agreement',
  'She ___ to work every day.',
  'goes',
  ['go', 'going', 'gone'],
  'Use goes with she in the present simple.'),
 ('Articles',
  'She bought ___ umbrella because it was raining.',
  'an',
  ['a', 'many', 'some'],
  'Use an before a singular countable noun beginning with a vowel sound.'),
 ('Prepositions',
  'She is interested ___ learning English.',
  'in',
  ['on', 'at', 'for'],
  'The correct expression is interested in.'),
 ('Pronouns',
  'This book belongs to Sarah. It is ___.',
  'hers',
  ['her', 'she', 'herself'],
  'Hers is a possessive pronoun.'),
 ('Verb tenses',
  'By the time we arrived, the train ___ already left.',
  'had',
  ['has', 'will have', 'is'],
  'The past perfect describes an earlier past action.'),
 ('Modal verbs',
  'You ___ wear a seat belt. It is required by law.',
  'must',
  ['might', 'could', 'would'],
  'Must expresses a strong obligation.'),
 ('Conditionals',
  'Complete the standard third conditional: If I had studied harder, I ___ the exam.',
  'would have passed',
  ['will pass', 'would pass', 'had passed'],
  'The third conditional uses if + past perfect, then would have + past participle.'),
 ('Passive voice',
  'The new bridge ___ next year.',
  'will be completed',
  ['will complete', 'has completed', 'was completing'],
  'Future passive: will be + past participle.'),
 ('Reported speech',
  "Yesterday he said, 'I am tired.' Choose the usual backshifted reported version.",
  'He said he was tired.',
  ['He said he is tiring.', 'He said I was tired.', 'He said he has tired.'],
  'With ordinary backshift, am becomes was and I changes to he.'),
 ('Inversion',
  'Never before ___ such a beautiful view.',
  'have I seen',
  ['I have seen', 'I had see', 'have seen I'],
  'After a fronted negative expression, invert the auxiliary and subject.'),
 ('Subject-verb agreement',
  'Each of the boxes ___ a label.',
  'has',
  ['have', 'having', 'are having'],
  'Each takes a singular verb.'),
 ('Articles',
  'He wants to become ___ engineer.',
  'an',
  ['a', 'many', 'these'],
  'Engineer starts with a vowel sound.'),
 ('Prepositions',
  'She apologized ___ being late.',
  'for',
  ['at', 'on', 'of'],
  'Apologize for an action.'),
 ('Pronouns',
  'We prepared the meal by ___.',
  'ourselves',
  ['ourself', 'us', 'our'],
  'The reflexive pronoun for we is ourselves.'),
 ('Verb tenses',
  'When I called yesterday, she ___ dinner at that very moment.',
  'was cooking',
  ['will cook', 'has cooked', 'is cooking'],
  'Past continuous describes an action in progress at a past time.'),
 ('Modal verbs',
  'Choose the modal expressing prohibition: Visitors ___ enter this restricted area.',
  'must not',
  ['may', 'should', 'can'],
  'Must not expresses prohibition.'),
 ('Conditionals',
  'Complete the standard second conditional: If I knew the answer, I ___ you.',
  'would tell',
  ['will tell', 'had told', 'would have told'],
  'The second conditional uses past simple and would + base verb.'),
 ('Passive voice',
  'The documents ___ by the manager yesterday.',
  'were signed',
  ['signed', 'are signing', 'will sign'],
  'Past simple passive uses was/were + past participle.'),
 ('Reported speech',
  'Choose the standard backshifted report: Maya said, "I can swim."',
  'Maya said she could swim.',
  ['Maya said I could swim.', 'Maya said she can swam.', 'Maya said she could swam.'],
  'In standard backshift, can changes to could and I changes to she.'),
 ('Inversion',
  'Not until midnight ___ home.',
  'did he return',
  ['he did return', 'did he returned', 'he returning'],
  'After a fronted not until phrase, use auxiliary-subject inversion.')]

def get_api_key():
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        try:
            key = str(st.secrets.get("GROQ_API_KEY", "")).strip()
        except Exception:
            pass
    return key


def fingerprint(text):
    """Ignore capitalization, punctuation and spacing for duplicate checks."""
    return " ".join(re.findall(r"\w+", text.casefold()))


def validate_quiz(payload, seen):
    """Check structure and reject repeats; cannot prove linguistic correctness."""
    if not isinstance(payload, dict) or not isinstance(payload.get("questions"), list):
        raise ValueError("Missing questions list")
    items = payload["questions"]
    if len(items) != len(TOPICS):
        raise ValueError("Expected ten questions")
    by_topic = {}
    fingerprints = set(seen)
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Invalid question")
        topic = item.get("topic")
        if not isinstance(topic, str) or topic not in TOPICS or topic in by_topic:
            raise ValueError("Invalid or repeated topic")
        question = item.get("question")
        correct = item.get("correct_answer")
        explanation = item.get("explanation")
        options = item.get("options")
        for value, limit in [(question, 500), (correct, 200), (explanation, 700)]:
            if not isinstance(value, str) or not value.strip() or len(value) > limit:
                raise ValueError("Invalid text field")
        if not isinstance(options, list) or len(options) != 4 or any(
            not isinstance(o, str) or not o.strip() or len(o) > 200 for o in options
        ):
            raise ValueError("Expected four answer choices")
        options = [o.strip() for o in options]
        if len({o.casefold() for o in options}) != 4 or correct.strip() not in options:
            raise ValueError("Invalid answer choices or answer key")
        fp = fingerprint(question)
        if not fp or fp in fingerprints:
            raise ValueError("Repeated question")
        fingerprints.add(fp)
        random.shuffle(options)
        by_topic[topic] = {"topic": topic, "question": question.strip(),
                           "options": options, "correct_answer": correct.strip(),
                           "explanation": explanation.strip(), "difficulty": TOPICS[topic]}
    return [by_topic[t] for t in TOPICS]


def generate_quiz(key, history):
    client = Groq(api_key=key, timeout=45.0, max_retries=0)
    seen = {fingerprint(q) for q in history}
    prompt = {
        "topics_and_difficulty": TOPICS,
        "recent_questions_to_avoid": history[-40:],
        "variation_id": secrets.token_hex(8),
    }
    system = """You are an expert English grammar test author. Create exactly ten original
multiple-choice questions, one for each exact topic name and requested difficulty
in the user JSON, using standard contemporary English. Use diverse everyday or
professional contexts. Do not reuse or lightly paraphrase recent questions.
Return only a JSON object with a questions array. Every item must contain:
 topic (exact topic name), question (self-contained), options (array of four distinct
 strings), correct_answer (exactly one of the option strings), explanation (brief
 plain-English grammar rule). Questions must have exactly one defensible answer.
Avoid subjective usage, dialect differences, ambiguous articles, alternative modal
meanings, and ambiguous tense contexts. Specify standard backshift or conditional
construction when appropriate. Do not reveal the answer in the question itself.
Check each option by applying it to the whole sentence, verify the answer key and
explanation, and replace any ambiguous question before returning the JSON.
Keep questions and explanations concise. Do not include option letters."""
    # A single generation request per attempt; retry once only for invalid quiz data.
    for attempt in range(2):
        if attempt:
            prompt["revision"] = "Previous output failed validation. Generate a completely different valid set."
            prompt["variation_id"] = secrets.token_hex(8)
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)}],
            response_format={"type": "json_object"},
            reasoning_effort="low",
            temperature=0.8,
            max_completion_tokens=4000,
        )
        try:
            return validate_quiz(json.loads(response.choices[0].message.content or ""), seen)
        except (ValueError, TypeError):
            if attempt == 1:
                raise ValueError("Groq returned an invalid or repeated question set") from None


def backup_quiz(history):
    seen = {fingerprint(q) for q in history}
    quiz = []
    repeated = False
    for topic, difficulty in TOPICS.items():
        candidates = [q for q in BACKUP if q[0] == topic]
        fresh = [q for q in candidates if fingerprint(q[1]) not in seen]
        if not fresh:
            repeated = True
        _, question, correct, wrong, explanation = random.choice(fresh or candidates)
        options = [correct] + wrong
        random.shuffle(options)
        quiz.append(dict(topic=topic, difficulty=difficulty, question=question,
                         correct_answer=correct, options=options, explanation=explanation))
    return quiz, repeated


def grammar_level(score):
    if score <= 3:
        return "Beginner"
    if score <= 5:
        return "Elementary"
    if score <= 7:
        return "Intermediate"
    if score <= 9:
        return "Upper-intermediate"
    return "Strong grammar knowledge"


def start_quiz(quiz, source, repeated=False):
    state = st.session_state
    state.quiz = quiz
    state.source = source
    state.backup_repeated = repeated
    state.history.extend(q["question"] for q in quiz)
    state.answers = []
    state.feedback = ""
    state.generation_error = ""
    state.round_id += 1


def ai_feedback(results, score, level, key):
    response = Groq(api_key=key, timeout=30.0, max_retries=0).chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": (
            "You are a friendly English grammar tutor. Use the supplied results and do not "
            "change the score. Give concise feedback in simple English, identify weak topics "
            "and provide three study suggestions and two practice examples. If an item seems "
            "ambiguous, flag it for review. Do not claim official proficiency certification. "
            "Keep the feedback under 250 words.")},
            {"role": "user", "content": json.dumps({"score": score, "level": level, "results": results})}],
        reasoning_effort="low", temperature=0.3, max_completion_tokens=1500,
    )
    return response.choices[0].message.content or "No feedback was returned."


def main():
    st.set_page_config(page_title="AI English Grammar Test", page_icon="📚")
    st.title("📚 AI English Grammar Level Test")
    st.caption("10 questions • 10 topics • Fresh AI-generated tests")
    state = st.session_state
    for name, default in {"quiz": [], "history": [], "answers": [], "feedback": "",
                          "round_id": 0, "source": "", "backup_repeated": False,
                          "generation_error": ""}.items():
        if name not in state:
            state[name] = default
    key = get_api_key()
    if key:
        st.sidebar.success("Groq API key configured")
        st.sidebar.caption("Connection is tested when generating a quiz.")
    else:
        st.sidebar.warning("Groq API key missing")
        st.sidebar.caption('Set GROQ_API_KEY in Streamlit app Secrets.')
    st.sidebar.write("**Model:** " + MODEL)
    st.sidebar.caption("Free-tier limits apply. AI questions may occasionally contain errors.")

    if not state.quiz:
        st.write("Test your English grammar across ten different topics. Each AI test is generated on demand, with a mix of easy, medium and hard questions.")
        if st.button("Generate new AI test", type="primary", disabled=not bool(key)):
            with st.spinner("Generating 10 new grammar questions with Groq..."):
                try:
                    quiz = generate_quiz(key, state.history)
                    start_quiz(quiz, "AI-generated by Groq")
                except Exception as exc:
                    code = getattr(exc, "status_code", None)
                    if code == 429:
                        state.generation_error = "Groq usage limit reached. Try again later or use the offline quiz."
                    elif code in (401, 403):
                        state.generation_error = "Groq rejected the API credentials. Check your Streamlit Secrets."
                    elif isinstance(exc, ValueError):
                        state.generation_error = "The generated quiz failed validation. Please generate again."
                    else:
                        state.generation_error = "Groq could not generate a quiz. Check API access or retry."
                else:
                    st.rerun()
        if not key:
            st.info("Add GROQ_API_KEY to Streamlit Secrets to enable new AI-generated questions.")
        if state.generation_error:
            st.warning(state.generation_error)
        if st.button("Use offline backup quiz"):
            quiz, repeated = backup_quiz(state.history)
            start_quiz(quiz, "Offline backup (not AI-generated)", repeated)
            st.rerun()
        return

    quiz, answers = state.quiz, state.answers
    index = len(answers)
    if state.source.startswith("AI"):
        st.success("Question source: " + state.source)
    else:
        st.warning("Question source: " + state.source)
        if state.backup_repeated:
            st.caption("The small offline question bank has been exhausted for at least one topic; some questions repeat.")
    st.progress(index / len(quiz))

    if index < len(quiz):
        q = quiz[index]
        st.subheader(f"Question {index + 1} of {len(quiz)}")
        st.caption(f"Topic: {q['topic']} | Difficulty: {q['difficulty'].title()}")
        st.write(q["question"])
        with st.form(f"question_{state.round_id}_{index}"):
            answer = st.radio("Choose the correct answer:", q["options"], index=None)
            submitted = st.form_submit_button("Finish test" if index == len(quiz) - 1 else "Next question")
        if submitted:
            if answer is None:
                st.warning("Please select an answer.")
            else:
                answers.append(answer)
                st.rerun()
        if st.button("Discard test and start over"):
            state.quiz = []
            state.generation_error = ""
            st.rerun()
        return

    results = [dict(q, answer=answer, correct=(answer == q["correct_answer"]))
               for q, answer in zip(quiz, answers)]
    score = sum(r["correct"] for r in results)
    level = grammar_level(score)
    st.header("Your results")
    left, right = st.columns(2)
    left.metric("Score", f"{score}/10")
    right.metric("Percentage", f"{score * 10}%")
    st.success(f"Estimated quiz level: {level}")
    st.caption("Informal grammar estimate only — not a certified CEFR, PTE or IELTS score. AI-generated answer keys can contain errors.")
    weak = [r["topic"] for r in results if not r["correct"]]
    st.write("**Topics to improve:** " + (", ".join(weak) if weak else "None identified in this quiz."))
    st.subheader("Answer review")
    for i, r in enumerate(results, 1):
        with st.expander(f"{'✅' if r['correct'] else '❌'} {i}. {r['topic']}"):
            st.write(r["question"])
            st.write("Your answer: " + r["answer"])
            st.write("Correct answer: " + r["correct_answer"])
            st.info(r["explanation"])
    st.subheader("AI grammar coach")
    st.caption("Optional: sends quiz answers and scores (no name or email) to Groq for feedback.")
    if not state.feedback and st.button("Get AI feedback", disabled=not bool(key)):
        with st.spinner("Preparing your grammar feedback..."):
            try:
                state.feedback = ai_feedback(results, score, level, key)
            except Exception:
                st.warning("AI feedback is temporarily unavailable. Your score is still available.")
    if state.feedback:
        st.markdown(state.feedback)
    if st.button("Take another test", type="primary"):
        state.quiz = []
        state.generation_error = ""
        st.rerun()


if __name__ == "__main__":
    main()
