
from django.contrib import admin
from django.utils.html import format_html
from .models import Goal, Question, Choice, Answer, UserGoal


# ==========================================
# CHOICE INLINE
# ==========================================

class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 2

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.filter(
            question__question_type__in=[
                Question.QuestionType.CHOICE,
                Question.QuestionType.MULTI_CHOICE
            ]
        )


# ==========================================
# QUESTION ADMIN
# ==========================================

@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):

    list_display = (
        'question',
        'goal',
        'question_type',
        'is_single_choice',
        'is_multi_choice'
    )

    list_filter = ('goal', 'question_type', 'category')
    search_fields = ('question',)

    inlines = [ChoiceInline]


# ==========================================
# GOAL ADMIN
# ==========================================

@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):

    list_display = ('name', 'category', 'is_active', 'created_at')
    list_filter = ('category', 'is_active')
    search_fields = ('name',)


# ==========================================
# CHOICE ADMIN
# ==========================================

@admin.register(Choice)
class ChoiceAdmin(admin.ModelAdmin):

    list_display = ('choice', 'question', 'value', 'order')
    list_filter = ('question__goal',)
    search_fields = ('choice', 'question__question')


# ==========================================
# ANSWER INLINE
# ==========================================

class AnswerInline(admin.TabularInline):

    model = Answer

    fields = (
        'question',
        'text_answer',
        'numeric_answer',
        'choice_answer',
        'get_multi_choices'
    )

    readonly_fields = fields

    extra = 0
    can_delete = False
    show_change_link = True

    def get_multi_choices(self, obj):
        return ", ".join(
            choice.choice
            for choice in obj.multi_choice_answer.all()
        )

    get_multi_choices.short_description = "Multiple Choice Answers"


# ==========================================
# USER GOAL ADMIN
# ==========================================

@admin.register(UserGoal)
class UserGoalAdmin(admin.ModelAdmin):

    list_display = (
        'user',
        'goal',
        'status',
        'fitness_level',
        'created_at'
    )

    list_filter = ('status', 'goal', 'fitness_level')

    search_fields = (
        'user__phone',
        'user__first_name',
        'user__last_name'
    )

    readonly_fields = ('created_at', 'updated_at')

    inlines = [AnswerInline]


# ==========================================
# ANSWER ADMIN
# ==========================================

@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):

    list_display = (
        'user_goal',
        'question',
        'created_at',
        'updated_at'
    )

    list_filter = ('question__goal', 'question__question_type')

    search_fields = (
        'user_goal__user__phone',
        'question__question'
    )

    readonly_fields = ('created_at', 'updated_at')

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related(
            'multi_choice_answer'
        )
