from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import CustomUser, Course, Subject, Question, Result, StudentAnswer


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'role', 'is_staff', 'is_active')
    list_filter = ('role', 'is_staff', 'is_active')
    fieldsets = UserAdmin.fieldsets + (
        (None, {'fields': ('role',)}),
    )


admin.site.register(Course)
admin.site.register(Subject)
admin.site.register(Question)
admin.site.register(Result)
admin.site.register(StudentAnswer)

