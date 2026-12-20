import json
from unittest.mock import patch

from django.test import TestCase

from .models import Assignment, AttendanceRecord, QuizAttempt, TimetableEntry
from .services import build_text_quiz, create_quiz, create_study_plan, summarize_text


class AssistantServiceTests(TestCase):
    def test_summary_returns_bullet_notes(self):
        text = (
            "Cells are the basic units of life. They contain genetic material. "
            "Organelles perform specialized functions. Cell membranes regulate transport."
        )
        summary = summarize_text(text)
        self.assertIn("• Cells are the basic units of life.", summary)
        self.assertLessEqual(len(summary.splitlines()), 4)

    def test_weekly_plan_distributes_subjects(self):
        plan = create_study_plan("Biology, History", 2, "weekly")
        self.assertIn("Monday: Biology", plan)
        self.assertIn("Tuesday: History", plan)

    def test_daily_plan_keeps_subjects_inside_the_available_day(self):
        plan = create_study_plan(
            "Biology, History, Statistics, Chemistry, Literature",
            12,
            "daily",
        )
        self.assertIn("19:16 — Literature", plan)
        self.assertNotIn("25:00", plan)

    def test_quiz_requires_multiple_sentences(self):
        with self.assertRaises(ValueError):
            build_text_quiz("Biology", "Cells are the basic units of life.", 1)

    def test_quiz_creates_requested_number_of_questions_with_answer_key(self):
        quiz = build_text_quiz(
            "Biology",
            "Mitochondria produce energy for the cell. Ribosomes build proteins from amino acids.",
            3,
        )
        self.assertEqual(len(quiz), 3)
        self.assertEqual(len(quiz[0]["options"]), 4)
        self.assertIn(quiz[0]["options"][quiz[0]["answer_index"]], quiz[0]["options"])

    def test_quiz_rejects_material_without_four_distinct_options(self):
        with self.assertRaisesRegex(ValueError, "four distinct key terms"):
            create_quiz(
                "Biology",
                "Cells divide. Cells divide. Cells divide again. Cells divide.",
                1,
            )

    def test_attendance_percentage_and_empty_total(self):
        record = AttendanceRecord(subject="Biology", attended_classes=7, total_classes=10)
        self.assertEqual(record.percentage, 70.0)
        empty_record = AttendanceRecord(subject="History")
        self.assertEqual(empty_record.percentage, 0)


class AssistantApiTests(TestCase):
    def test_planner_api_response(self):
        response = self.client.post(
            "/api/assistant/",
            data=json.dumps(
                {"action": "planner", "subjects": "Biology, History", "hours": 2, "mode": "daily"}
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("Today's study plan", response.json()["result"])

    @patch.dict("os.environ", {"OPENAI_API_KEY": ""})
    def test_chat_notes_and_career_api_responses(self):
        requests = [
            {
                "action": "chat",
                "message": "How can I revise for my exam?",
            },
            {
                "action": "notes",
                "subject": "Biology",
                "content": (
                    "Cells are the basic units of life. Mitochondria produce energy. "
                    "Ribosomes build proteins."
                ),
            },
            {
                "action": "career",
                "interests": "I enjoy programming and solving data problems.",
            },
        ]
        for data in requests:
            with self.subTest(action=data["action"]):
                response = self.client.post(
                    "/api/assistant/",
                    data=json.dumps(data),
                    content_type="application/json",
                )
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.json()["result"].strip())

    def test_invalid_quiz_returns_helpful_error(self):
        response = self.client.post(
            "/api/assistant/",
            data=json.dumps({"action": "quiz", "subject": "", "content": "", "count": 3}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("at least 30 characters", response.json()["error"])

    @patch.dict("os.environ", {"OPENAI_API_KEY": ""})
    def test_quiz_api_hides_answers_until_scoring(self):
        response = self.client.post(
            "/api/assistant/",
            data=json.dumps(
                {
                    "action": "quiz",
                    "subject": "Biology",
                    "content": (
                        "Mitochondria produce energy for the cell. "
                        "Ribosomes build proteins from amino acids."
                    ),
                    "count": 2,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        result = response.json()["result"]
        self.assertEqual(len(result["questions"]), 2)
        self.assertNotIn("answer_index", result["questions"][0])
        self.assertEqual(QuizAttempt.objects.count(), 1)

    def test_quiz_scoring_persists_result_and_rejects_resubmission(self):
        attempt = QuizAttempt.objects.create(
            subject="Biology",
            questions=[
                {"question": "Question one?", "options": ["a", "b", "c", "d"], "answer_index": 1},
                {"question": "Question two?", "options": ["a", "b", "c", "d"], "answer_index": 2},
            ],
        )
        response = self.client.post(
            "/api/assistant/",
            data=json.dumps(
                {"action": "quiz_score", "quiz_id": attempt.pk, "answers": [1, 0]}
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["result"]["score"], 1)
        self.assertEqual(response.json()["result"]["correct_answers"], [1, 2])
        attempt.refresh_from_db()
        self.assertEqual(attempt.score, 1)

        repeated = self.client.post(
            "/api/assistant/",
            data=json.dumps(
                {"action": "quiz_score", "quiz_id": attempt.pk, "answers": [1, 2]}
            ),
            content_type="application/json",
        )
        self.assertEqual(repeated.status_code, 400)

    def test_dashboard_renders(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Your AI study toolkit")

    def test_attendance_form_saves_numeric_values(self):
        response = self.client.post(
            "/manage/",
            {
                "action": "save_attendance",
                "subject": "Biology",
                "attended_classes": "9",
                "total_classes": "20",
            },
        )
        self.assertRedirects(response, "/")
        self.assertEqual(AttendanceRecord.objects.get(subject="Biology").percentage, 45.0)

    def test_attendance_form_rejects_attendance_above_total(self):
        self.client.post(
            "/manage/",
            {
                "action": "save_attendance",
                "subject": "Biology",
                "attended_classes": "21",
                "total_classes": "20",
            },
        )
        self.assertFalse(AttendanceRecord.objects.exists())

    def test_assignment_and_timetable_forms_save_records(self):
        self.client.post(
            "/manage/",
            {
                "action": "add_assignment",
                "title": "Lab report",
                "subject": "Chemistry",
                "due_date": "2027-01-15",
                "description": "",
            },
        )
        self.client.post(
            "/manage/",
            {
                "action": "add_class",
                "subject": "Statistics",
                "day": "Monday",
                "start_time": "09:00",
                "end_time": "10:00",
                "room": "B-204",
            },
        )
        self.assertEqual(Assignment.objects.count(), 1)
        self.assertEqual(TimetableEntry.objects.get().room, "B-204")

    def test_assignment_can_be_edited_without_changing_completion_state(self):
        assignment = Assignment.objects.create(
            title="Old title",
            subject="Chemistry",
            due_date="2027-01-15",
            completed=True,
        )
        self.client.post(
            "/manage/",
            {
                "action": "edit_assignment",
                "item_id": assignment.pk,
                "title": "Updated title",
                "subject": "Biology",
                "due_date": "2027-01-20",
                "description": "Review chapter 2",
            },
        )
        assignment.refresh_from_db()
        self.assertEqual(assignment.title, "Updated title")
        self.assertEqual(assignment.subject, "Biology")
        self.assertTrue(assignment.completed)

    def test_dashboard_renders_assignment_edit_controls(self):
        Assignment.objects.create(
            title="Lab report",
            subject="Chemistry",
            due_date="2027-01-15",
        )
        response = self.client.get("/")
        self.assertContains(response, "edit-assignment-1")
        self.assertContains(response, "Save changes")
