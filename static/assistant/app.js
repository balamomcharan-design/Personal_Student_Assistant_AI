document.addEventListener("DOMContentLoaded", () => {
    const csrfInput = document.querySelector('input[name="csrfmiddlewaretoken"]');
    const csrfToken = csrfInput ? csrfInput.value : "";

    async function postAssistantData(data) {
        const response = await fetch("/api/assistant/", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken,
            },
            body: JSON.stringify(data),
        });
        const payload = await response.json();
        if (!response.ok) {
            throw new Error(payload.error || "The request could not be completed.");
        }
        return payload.result;
    }

    function renderQuiz(result, quiz) {
        result.replaceChildren();
        const heading = document.createElement("strong");
        heading.textContent = `${quiz.subject} practice quiz`;
        result.append(heading);

        const form = document.createElement("form");
        form.className = "interactive-quiz";
        quiz.questions.forEach((question, questionIndex) => {
            const fieldset = document.createElement("fieldset");
            fieldset.className = "quiz-question";
            const legend = document.createElement("legend");
            legend.textContent = `${questionIndex + 1}. ${question.question}`;
            fieldset.append(legend);

            question.options.forEach((option, optionIndex) => {
                const label = document.createElement("label");
                label.className = "quiz-option";
                const input = document.createElement("input");
                input.type = "radio";
                input.name = `answer_${questionIndex}`;
                input.value = String(optionIndex);
                input.required = true;
                const text = document.createElement("span");
                text.textContent = option;
                label.append(input, text);
                fieldset.append(label);
            });
            form.append(fieldset);
        });

        const submit = document.createElement("button");
        submit.type = "submit";
        submit.className = "form-button quiz-submit";
        submit.textContent = "Check my answers";
        form.append(submit);
        const feedback = document.createElement("p");
        feedback.className = "quiz-feedback";
        feedback.setAttribute("aria-live", "polite");
        form.append(feedback);

        form.addEventListener("submit", async (event) => {
            event.preventDefault();
            submit.disabled = true;
            feedback.textContent = "Checking your answers...";
            const answers = quiz.questions.map((_, questionIndex) => {
                const selected = form.querySelector(`input[name="answer_${questionIndex}"]:checked`);
                return selected ? Number(selected.value) : null;
            });
            try {
                const score = await postAssistantData({
                    action: "quiz_score",
                    quiz_id: quiz.quiz_id,
                    answers,
                });
                feedback.textContent = `Score: ${score.score} / ${score.total} (${score.percentage}%). Correct answers are shown below.`;
                quiz.questions.forEach((question, questionIndex) => {
                    const fieldset = form.querySelectorAll(".quiz-question")[questionIndex];
                    const selected = answers[questionIndex];
                    const correct = score.correct_answers[questionIndex];
                    fieldset.querySelectorAll(".quiz-option").forEach((option, optionIndex) => {
                        if (optionIndex === correct) {
                            option.classList.add("is-correct");
                        } else if (optionIndex === selected) {
                            option.classList.add("is-incorrect");
                        }
                    });
                    const answerNote = document.createElement("p");
                    answerNote.className = "quiz-answer";
                    answerNote.textContent = `Correct answer: ${question.options[correct]}`;
                    fieldset.append(answerNote);
                    fieldset.querySelectorAll("input").forEach((input) => {
                        input.disabled = true;
                    });
                });
                submit.textContent = "Quiz scored";
            } catch (error) {
                feedback.textContent = error.message || "Could not score this quiz. Please try again.";
                submit.disabled = false;
            }
        });
        result.append(form);
    }

    document.querySelectorAll(".assistant-form").forEach((form) => {
        form.addEventListener("submit", async (event) => {
            event.preventDefault();
            const action = form.dataset.action;
            const result = document.querySelector(`[data-result="${action}"]`);
            const submitButton = form.querySelector('button[type="submit"]');
            const values = Object.fromEntries(new FormData(form).entries());

            result.hidden = false;
            result.classList.remove("error");
            result.textContent = "Thinking...";
            submitButton.disabled = true;

            try {
                const payload = await postAssistantData({ action, ...values });
                if (action === "quiz") {
                    renderQuiz(result, payload);
                } else {
                    result.textContent = payload;
                }
            } catch (error) {
                result.classList.add("error");
                result.textContent = error.message || "Something went wrong. Please try again.";
            } finally {
                submitButton.disabled = false;
            }
        });
    });

    document.querySelectorAll(".side-nav a").forEach((link) => {
        link.addEventListener("click", () => {
            document.querySelectorAll(".side-nav a").forEach((item) => item.classList.remove("active"));
            link.classList.add("active");
        });
    });

    document.querySelectorAll(".edit-button").forEach((button) => {
        button.addEventListener("click", () => {
            const form = document.getElementById(button.getAttribute("aria-controls"));
            const isOpening = form.hidden;
            form.hidden = !isOpening;
            button.setAttribute("aria-expanded", String(isOpening));
            if (isOpening) {
                form.querySelector("input[name='title']").focus();
            }
        });
    });
});
