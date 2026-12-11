
from django.db import models
from django.conf import settings
from django.db.models import Q
from django.core.validators import (
    MinValueValidator,
    MaxValueValidator,
)


# ==========================================
# GOAL
# ==========================================

class Goal(models.Model):

    class Category(models.TextChoices):
        WEIGHT_LOSS = 'weight_loss', 'Weight Loss'
        WEIGHT_GAIN = 'weight_gain', 'Weight Gain'
        MUSCLE_GAIN = 'muscle_gain', 'Muscle Gain'
        ENDURANCE = 'endurance', 'Endurance'
        STRENGTH = 'strength', 'Strength'
        GENERAL_FITNESS = 'general_fitness', 'General Fitness'

    name = models.CharField(max_length=100)

    description = models.TextField(blank=True)

    category = models.CharField(
        max_length=50,
        choices=Category.choices,
        default=Category.GENERAL_FITNESS
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


# ==========================================
# QUESTION
# ==========================================

class Question(models.Model):

    class QuestionType(models.TextChoices):
        TEXT = 'text', 'Text'
        NUMBER = 'number', 'Number'
        CHOICE = 'choice', 'Single Choice'
        MULTI_CHOICE = 'multi_choice', 'Multiple Choice'

    class Category(models.TextChoices):
        BASIC_INFO = 'basic_info', 'Basic Information'
        FITNESS_LEVEL = 'fitness_level', 'Fitness Level'
        PREFERENCES = 'preferences', 'Preferences'
        MEDICAL = 'medical', 'Medical/Health'
        GOALS = 'goals', 'Goal Specifics'
        DIET = 'diet', 'Diet Preferences'

    goal = models.ForeignKey(
        Goal,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='questions'
    )

    question = models.TextField(max_length=1000)

    question_type = models.CharField(
        max_length=20,
        choices=QuestionType.choices,
        default=QuestionType.TEXT
    )

    order = models.PositiveIntegerField(default=0)

    is_required = models.BooleanField(default=True)

    help_text = models.CharField(max_length=500, blank=True)

    category = models.CharField(
        max_length=50,
        choices=Category.choices,
        default=Category.BASIC_INFO
    )

    class Meta:
        ordering = ['goal', 'order']

    def __str__(self):
        return self.question

    @property
    def is_single_choice(self):
        return self.question_type == self.QuestionType.CHOICE

    @property
    def is_multi_choice(self):
        return self.question_type == self.QuestionType.MULTI_CHOICE


# ==========================================
# CHOICE
# ==========================================

class Choice(models.Model):

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='choices'
    )

    choice = models.CharField(max_length=255)

    value = models.CharField(
        max_length=100,
        blank=True
    )

    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order']

        constraints = [
            models.UniqueConstraint(
                fields=['question', 'value'],
                condition=~Q(value=''),
                name='unique_nonempty_choice_value_per_question'
            )
        ]

    def __str__(self):
        return self.choice


# ==========================================
# USER GOAL
# ==========================================

class UserGoal(models.Model):

    class Status(models.TextChoices):
        QUESTIONNAIRE = 'questionnaire', 'Completing Questionnaire'
        PROCESSING = 'processing', 'Processing Responses'
        ACTIVE = 'active', 'Active Plans Generated'
        COMPLETED = 'completed', 'Goal Completed'
        PAUSED = 'paused', 'Paused'

    class FitnessLevel(models.TextChoices):
        BEGINNER = 'beginner', 'Beginner'
        INTERMEDIATE = 'intermediate', 'Intermediate'
        ADVANCED = 'advanced', 'Advanced'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='user_goals'
    )

    goal = models.ForeignKey(
        Goal,
        on_delete=models.PROTECT,
        related_name='user_goals'
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.QUESTIONNAIRE
    )

    fitness_level = models.CharField(
        max_length=20,
        choices=FitnessLevel.choices,
        blank=True
    )

    # User metrics

    current_weight = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0.01)]
    )

    target_weight = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0.01)]
    )

    height = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0.01)]
    )

    age = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(120)]
    )

    # Workout preferences

    workout_days_per_week = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MaxValueValidator(7)]
    )

    preferred_workout_duration = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="Preferred workout duration in minutes"
    )

    daily_calorie_target = models.PositiveSmallIntegerField(
        null=True,
        blank=True
    )

    # Timeline

    target_date = models.DateField(
        null=True,
        blank=True
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['goal', 'status']),
        ]

    def __str__(self):
        return f"{self.user} - {self.goal.name}"

    def calculate_bmi(self):

        if self.current_weight is None or self.height is None:
            return None

        height_m = float(self.height) / 100

        if height_m <= 0:
            return None

        return round(float(self.current_weight) / (height_m ** 2), 2)


# ==========================================
# ANSWER
# ==========================================

class Answer(models.Model):

    user_goal = models.ForeignKey(
        UserGoal,
        on_delete=models.CASCADE,
        related_name='answers'
    )

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='answers'
    )

    text_answer = models.TextField(
        blank=True,
        null=True
    )

    numeric_answer = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        blank=True,
        null=True
    )

    choice_answer = models.ForeignKey(
        Choice,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='single_answers'
    )

    multi_choice_answer = models.ManyToManyField(
        Choice,
        blank=True,
        related_name='multi_answers'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user_goal', 'question'],
                name='unique_answer_per_goal_question'
            )
        ]

    def __str__(self):
        return f"{self.user_goal} - {self.question}"
