import streamlit as st
import os
import json
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="AI Quiz Generator",
    page_icon="🧠",
    layout="centered"
)

MODEL_NAME = "openai/gpt-oss-20b"


def get_groq_client():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return None
    return Groq(api_key=api_key)


def generate_quiz(topic, difficulty, num_questions):
    client = get_groq_client()

    if client is None:
        st.error(
            "Groq API key not found. Create a .env file and add "
            "GROQ_API_KEY=your_api_key."
        )
        return None

    prompt = f"""
You are an expert educational quiz generator.

Create exactly {num_questions} multiple-choice questions about:
Topic: {topic}
Difficulty: {difficulty}

Requirements:
- Each question has exactly four options: A, B, C, D.
- Exactly one option is correct.
- Include a short explanation.
- Avoid duplicate questions.
- Keep questions accurate and appropriate to the selected difficulty.

Return only valid JSON in this structure:
{{
  "title": "Quiz title",
  "questions": [
    {{
      "question": "Question text",
      "options": {{
        "A": "Option A",
        "B": "Option B",
        "C": "Option C",
        "D": "Option D"
      }},
      "correct_answer": "A",
      "explanation": "Explanation of the correct answer"
    }}
  ]
}}
"""

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You generate accurate educational quizzes. "
                        "Return valid JSON only."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.5,
            max_completion_tokens=5000,
            response_format={"type": "json_object"},
        )

        result = response.choices[0].message.content
        quiz_data = json.loads(result)

        questions = quiz_data.get("questions", [])
        if len(questions) != num_questions:
            raise ValueError(
                f"Expected {num_questions} questions, received {len(questions)}."
            )

        for question in questions:
            if set(question.get("options", {}).keys()) != {"A", "B", "C", "D"}:
                raise ValueError("A question has invalid answer options.")

            if question.get("correct_answer") not in {"A", "B", "C", "D"}:
                raise ValueError("A question has an invalid correct answer.")

            if not question.get("question") or not question.get("explanation"):
                raise ValueError("A question is missing required text.")

        return quiz_data

    except Exception as error:
        st.error(f"Quiz generation failed: {error}")
        return None


st.title("🧠 AI Quiz Generator")
st.write("Generate interactive quizzes on any topic using Groq AI.")
st.divider()

topic = st.text_input(
    "Enter your quiz topic",
    placeholder="e.g. Solar Energy, Python, Science",
)

difficulty = st.selectbox("Select difficulty", ["Easy", "Medium", "Hard"])

num_questions = st.slider(
    "Number of questions",
    min_value=3,
    max_value=15,
    value=5,
)

if st.button("✨ Generate Quiz", use_container_width=True):
    if not topic.strip():
        st.warning("Please enter a topic first.")
    else:
        with st.spinner("AI is generating your quiz..."):
            quiz = generate_quiz(topic.strip(), difficulty, num_questions)

        if quiz:
            st.session_state.quiz = quiz
            st.session_state.topic = topic.strip()
            st.session_state.submitted = False
            st.session_state.pop("answers", None)

if "quiz" in st.session_state:
    quiz = st.session_state.quiz

    st.divider()
    st.subheader(quiz.get("title", "Your AI Quiz"))
    st.caption(f"Topic: {st.session_state.topic}")

    with st.form("quiz_form"):
        answers = {}

        for index, question in enumerate(quiz["questions"]):
            st.markdown(f"### Question {index + 1}")
            st.write(question["question"])

            options = question["options"]
            answers[index] = st.radio(
                "Choose your answer:",
                options=list(options.keys()),
                format_func=lambda key, opts=options: f"{key}. {opts[key]}",
                key=f"question_{index}",
                index=None,
            )
            st.divider()

        submitted = st.form_submit_button(
            "Submit Quiz",
            use_container_width=True,
        )

    if submitted:
        st.session_state.answers = answers
        st.session_state.submitted = True

if st.session_state.get("submitted", False):
    quiz = st.session_state.quiz
    answers = st.session_state.answers
    total = len(quiz["questions"])
    score = sum(
        answers.get(index) == question["correct_answer"]
        for index, question in enumerate(quiz["questions"])
    )
    percentage = score / total * 100

    st.divider()
    st.subheader("🎉 Quiz Results")

    col1, col2 = st.columns(2)
    col1.metric("Your score", f"{score}/{total}")
    col2.metric("Percentage", f"{percentage:.1f}%")

    if percentage == 100:
        st.success("Excellent! Perfect score!")
    elif percentage >= 70:
        st.success("Great work! You did well.")
    elif percentage >= 40:
        st.info("Good effort! Keep practicing.")
    else:
        st.warning("Keep learning and try again!")

    st.divider()
    st.subheader("Answer Review")

    for index, question in enumerate(quiz["questions"]):
        correct = question["correct_answer"]
        selected = answers.get(index)

        st.markdown(f"**Q{index + 1}. {question['question']}**")

        if selected == correct:
            st.success(f"Correct: {correct}. {question['options'][correct]}")
        else:
            selected_text = (
                f"{selected}. {question['options'][selected]}"
                if selected
                else "Not answered"
            )
            st.error(f"Your answer: {selected_text}")
            st.info(f"Correct: {correct}. {question['options'][correct]}")

        st.write(f"**Explanation:** {question['explanation']}")
        st.divider()

    if st.button("🔄 Create Another Quiz", use_container_width=True):
        for key in ("quiz", "topic", "answers", "submitted"):
            st.session_state.pop(key, None)
        st.rerun()
