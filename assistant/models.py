from django.core.exceptions import ValidationError
from django.db import models


class Assignment(models.Model):
    title = models.CharField(max_length=120)
    subject = models.CharField(max_length=80)
    due_date = models.DateField()
    description = models.TextField(blank=True)
    completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["completed", "due_date"]

    def __str__(self):
        return f"{self.title} ({self.subject})"


class TimetableEntry(models.Model):
    DAYS = [
        ("Monday", "Monday"),
        ("Tuesday", "Tuesday"),
        ("Wednesday", "Wednesday"),
        ("Thursday", "Thursday"),
        ("Friday", "Friday"),
        ("Saturday", "Saturday"),
        ("Sunday", "Sunday"),
    ]

    subject = models.CharField(max_length=80)
    day = models.CharField(max_length=9, choices=DAYS)
    start_time = models.TimeField()
    end_time = models.TimeField()
    room = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["day", "start_time"]

    def clean(self):
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError({"end_time": "Class end time must be after its start time."})

    def __str__(self):
        return f"{self.subject} - {self.day}"


class AttendanceRecord(models.Model):
    subject = models.CharField(max_length=80, unique=True)
    attended_classes = models.PositiveIntegerField(default=0)
    total_classes = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["subject"]

    def clean(self):
        if self.attended_classes > self.total_classes:
            raise ValidationError(
                {"attended_classes": "Attended classes cannot exceed the total classes."}
            )

    @property
    def percentage(self):
        if self.total_classes == 0:
            return 0
        return round(self.attended_classes * 100 / self.total_classes, 1)

    def __str__(self):
        return f"{self.subject}: {self.percentage}%"


class QuizAttempt(models.Model):
    subject = models.CharField(max_length=80)
    questions = models.JSONField()
    score = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.subject} quiz ({self.score if self.score is not None else 'in progress'})"
