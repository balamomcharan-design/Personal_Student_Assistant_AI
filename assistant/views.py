import json
from datetime import date

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Assignment, AttendanceRecord, QuizAttempt, TimetableEntry
from .services import (
    AIServiceError,
    answer_student,
    career_guidance,
    create_notes,
    create_quiz,
    create_study_plan,
)


def dashboard(request):
    assignments = Assignment.objects.all()
    upcoming = assignments.filter(completed=False, due_date__gte=date.today()).order_by(
        "due_date"
    )
    timetable = TimetableEntry.objects.all()
    attendance = AttendanceRecord.objects.all()
    return render(
        request,
        "assistant/dashboard.html",
        {
            "assignments": assignments,
            "upcoming_assignments": upcoming[:5],
            "timetable": timetable,
            "attendance_records": attendance,
            "quiz_attempts": QuizAttempt.objects.all()[:5],
            "timetable_days": TimetableEntry.DAYS,
            "assignment_count": assignments.filter(completed=False).count(),
            "class_count": timetable.count(),
            "attendance_average": round(
                sum(record.percentage for record in attendance) / attendance.count(), 1
            )
            if attendance.exists()
            else 0,
            "today": date.today(),
        },
    )


@require_POST
def manage_data(request):
    action = request.POST.get("action", "")
    try:
        if action == "add_assignment":
            assignment = Assignment(
                title=request.POST.get("title", "").strip(),
                subject=request.POST.get("subject", "").strip(),
                due_date=request.POST.get("due_date", ""),
                description=request.POST.get("description", "").strip(),
            )
            assignment.full_clean()
            assignment.save()
            messages.success(request, "Assignment added.")
        elif action == "toggle_assignment":
            assignment = get_object_or_404(Assignment, pk=request.POST.get("item_id"))
            assignment.completed = not assignment.completed
            assignment.save(update_fields=["completed"])
            messages.success(request, "Assignment status updated.")
        elif action == "edit_assignment":
            assignment = get_object_or_404(Assignment, pk=request.POST.get("item_id"))
            assignment.title = request.POST.get("title", "").strip()
            assignment.subject = request.POST.get("subject", "").strip()
            assignment.due_date = request.POST.get("due_date", "")
            assignment.description = request.POST.get("description", "").strip()
            assignment.full_clean()
            assignment.save()
            messages.success(request, "Assignment updated.")
        elif action == "delete_assignment":
            get_object_or_404(Assignment, pk=request.POST.get("item_id")).delete()
            messages.success(request, "Assignment removed.")
        elif action == "add_class":
            entry = TimetableEntry(
                subject=request.POST.get("subject", "").strip(),
                day=request.POST.get("day", ""),
                start_time=request.POST.get("start_time", ""),
                end_time=request.POST.get("end_time", ""),
                room=request.POST.get("room", "").strip(),
            )
            entry.full_clean()
            entry.save()
            messages.success(request, "Class added to your timetable.")
        elif action == "delete_class":
            get_object_or_404(TimetableEntry, pk=request.POST.get("item_id")).delete()
            messages.success(request, "Class removed.")
        elif action == "save_attendance":
            record = AttendanceRecord(
                subject=request.POST.get("subject", "").strip(),
                attended_classes=int(request.POST.get("attended_classes", "")),
                total_classes=int(request.POST.get("total_classes", "")),
            )
            record.full_clean()
            AttendanceRecord.objects.update_or_create(
                subject=record.subject,
                defaults={
                    "attended_classes": record.attended_classes,
                    "total_classes": record.total_classes,
                },
            )
            messages.success(request, "Attendance saved.")
        elif action == "delete_attendance":
            get_object_or_404(AttendanceRecord, pk=request.POST.get("item_id")).delete()
            messages.success(request, "Attendance record removed.")
        else:
            messages.error(request, "Unknown action.")
    except (ValidationError, ValueError) as error:
        if isinstance(error, ValidationError):
            errors = error.messages
        else:
            errors = [str(error)]
        messages.error(request, " ".join(errors))
    return redirect("dashboard")


@require_POST
def assistant_api(request):
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "Please send valid JSON."}, status=400)
    if not isinstance(data, dict):
        return JsonResponse({"error": "Please send a JSON object."}, status=400)

    action = data.get("action")
    try:
        if action == "chat":
            result = answer_student(data.get("message", ""))
        elif action == "planner":
            result = create_study_plan(
                data.get("subjects", ""),
                data.get("hours", ""),
                data.get("mode", "daily"),
            )
        elif action == "notes":
            result = create_notes(data.get("subject", ""), data.get("content", ""))
        elif action == "quiz":
            questions = create_quiz(
                data.get("subject", ""),
                data.get("content", ""),
                data.get("count", 3),
            )
            attempt = QuizAttempt.objects.create(
                subject=data.get("subject", "").strip(),
                questions=questions,
            )
            result = {
                "quiz_id": attempt.pk,
                "subject": attempt.subject,
                "questions": [
                    {"question": question["question"], "options": question["options"]}
                    for question in questions
                ],
            }
        elif action == "quiz_score":
            result = score_quiz(data)
        elif action == "career":
            result = career_guidance(data.get("interests", ""))
        else:
            return JsonResponse({"error": "Choose a valid assistant tool."}, status=400)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)
    except AIServiceError as error:
        return JsonResponse({"error": str(error)}, status=503)
    return JsonResponse({"result": result})


def score_quiz(data):
    quiz_id = data.get("quiz_id")
    answers = data.get("answers")
    if not isinstance(quiz_id, int) or isinstance(quiz_id, bool):
        raise ValueError("This quiz could not be found. Generate a new quiz.")
    if not isinstance(answers, list):
        raise ValueError("Submit one selected answer for each question.")
    try:
        attempt = QuizAttempt.objects.get(pk=quiz_id)
    except QuizAttempt.DoesNotExist as error:
        raise ValueError("This quiz could not be found. Generate a new quiz.") from error
    if attempt.score is not None:
        raise ValueError("This quiz has already been scored. Generate a new quiz to try again.")
    if len(answers) != len(attempt.questions):
        raise ValueError("Answer every question before submitting.")
    if any(type(answer) is not int or not 0 <= answer < 4 for answer in answers):
        raise ValueError("One or more selected answers are invalid.")

    correct_answers = [question["answer_index"] for question in attempt.questions]
    score = sum(
        selected == correct
        for selected, correct in zip(answers, correct_answers)
    )
    attempt.score = score
    attempt.save(update_fields=["score"])
    return {
        "score": score,
        "total": len(correct_answers),
        "percentage": round(score * 100 / len(correct_answers)),
        "correct_answers": correct_answers,
    }
