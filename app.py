import os
import random
import streamlit as st
from groq import Groq

st.set_page_config(page_title="English Grammar Test", page_icon="📚")

# Each question: topic, question, correct answer, wrong answers, explanation.
QUESTIONS = [
    ("Subject-verb agreement", "She ___ to work every day.", "goes",
     ["go", "going", "gone"], "Use goes with she in the present simple."),
    ("Articles", "He is ___ honest man.", "an",
     ["a", "the (specific man already mentioned)", "no article"],
     "Use an before a vowel sound. The h in honest is silent."),
    ("Prepositions", "She is interested ___ learning English.", "in",
     ["on", "at", "for"], "The correct expression is interested in."),
    ("Pronouns", "This book belongs to Sarah. It is ___.", "hers",
     ["her", "she", "herself"], "Hers is a possessive pronoun."),
    ("Verb tenses", "By the time we arrived, the train ___ already left.", "had",
     ["has", "will have", "is"], "The past perfect describes an earlier past action."),
    ("Modal verbs", "You ___ wear a seat belt. It is required by law.", "must",
     ["might", "could", "would"], "Must expresses a strong obligation."),
    ("Conditionals", "If I had studied harder, I ___ the exam.", "would have passed",
     ["will pass", "would pass", "had passed"], "The third conditional uses if + past perfect, then would have + past participle."),
    ("Passive voice", "The new bridge ___ next year.", "will be completed",
     ["will complete", "has completed", "was completing"], "Future passive: will be + past participle."),
    ("Reported speech", "Yesterday he said, 'I am tired.' Choose the usual backshifted reported version.",
     "He said he was tired.", ["He said he is tiring.", "He said I was tired.", "He said he has tired."],
     "With ordinary backshift, am becomes was and I changes to he."),
    ("Inversion", "Never before ___ such a beautiful view.", "have I seen",
     ["I have seen", "I had see", "have seen I"], "After a fronted negative expression, invert the auxiliary and subject.")
]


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


def new_test():
    st.session_state.quiz = [
        (topic, question, correct, random.sample([correct] + wrong, 4), explanation)
        for topic, question, correct, wrong, explanation in QUESTIONS
    ]
    st.session_state.answers = []
    st.session_state.feedback = ""
    st.session_state.round_id = st.session_state.get("round_id", 0) + 1


def get_api_key():
    key = os.getenv("GROQ_API_KEY", "")
    if not key:
        try:
            key = st.secrets.get("GROQ_API_KEY", "")
        except Exception:
            key = ""
    return key


def ai_feedback(results, score, level, key):
    client = Groq(api_key=key, timeout=25.0, max_retries=0)
    response = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {"role": "system", "content": (
                "You are a friendly English grammar tutor. Use the supplied quiz results "
                "without changing the score or level. Explain strengths and mistakes, "
                "give three practical study recommendations and two example practice "
                "sentences. Use simple English. Do not claim this is an official "
                "language proficiency assessment. Keep your response under 250 words."
            )},
            {"role": "user", "content": f"Score: {score}/10. Quiz level: {level}. Results: {results}"}
        ],
        temperature=0.3,
        max_completion_tokens=1500,
    )
    return response.choices[0].message.content or "No feedback returned. Please try again."


st.title("📚 English Grammar Level Test")
st.caption("10 questions • 10 grammar topics • Instant results")

if "quiz" not in st.session_state:
    new_test()

quiz = st.session_state.quiz
answers = st.session_state.answers
index = len(answers)
st.progress(index / len(quiz))

if index < len(quiz):
    topic, question, correct, options, explanation = quiz[index]
    st.subheader(f"Question {index + 1} of {len(quiz)}")
    st.caption(f"Topic: {topic}")
    st.write(question)
    with st.form(f"question_{st.session_state.round_id}_{index}"):
        choice = st.radio("Choose the correct answer:", options, index=None,
                          key=f"answer_{st.session_state.round_id}_{index}")
        submitted = st.form_submit_button("Submit test" if index == len(quiz) - 1 else "Next question")
    if submitted:
        if choice is None:
            st.warning("Please select an answer.")
        else:
            answers.append(choice)
            st.rerun()
else:
    results = []
    for (topic, question, correct, options, explanation), answer in zip(quiz, answers):
        results.append({"topic": topic, "question": question, "answer": answer,
                        "correct_answer": correct, "correct": answer == correct,
                        "explanation": explanation})
    score = sum(r["correct"] for r in results)
    level = grammar_level(score)
    st.header("Your results")
    col1, col2 = st.columns(2)
    col1.metric("Score", f"{score}/10")
    col2.metric("Percentage", f"{score * 10}%")
    st.success(f"Estimated quiz level: {level}")
    st.caption("This is a short, informal grammar quiz, not an official CEFR, IELTS or PTE assessment.")
    weak = [r["topic"] for r in results if not r["correct"]]
    st.write("**Topics to improve:** " + (", ".join(weak) if weak else "None identified in this quiz."))
    st.subheader("Answer review")
    for i, r in enumerate(results, 1):
        icon = "✅" if r["correct"] else "❌"
        with st.expander(f"{icon} {i}. {r['topic']}"):
            st.write(r["question"])
            st.write(f"Your answer: {r['answer']}")
            st.write(f"Correct answer: {r['correct_answer']}")
            st.info(r["explanation"])
    st.subheader("AI grammar coach")
    st.caption("If requested, your quiz answers (no name or email) are sent to Groq for personalized feedback.")
    if not st.session_state.feedback and st.button("Get AI feedback"):
        key = get_api_key()
        if not key:
            st.warning("AI feedback is not configured. Your quiz results are still available.")
        else:
            with st.spinner("Preparing your grammar feedback..."):
                try:
                    st.session_state.feedback = ai_feedback(results, score, level, key)
                except Exception:
                    st.warning("AI feedback is temporarily unavailable. Please try again later.")
    if st.session_state.feedback:
        st.markdown(st.session_state.feedback)
    if st.button("Retake test"):
        new_test()
        st.rerun()
