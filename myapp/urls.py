from django.urls import path
from . import views

urlpatterns = [
    path('', views.user_login, name='login'),
    path('register/', views.register, name='register'),
    path('logout/', views.user_logout, name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    
    # Faculty
    path('faculty/add-course/', views.add_course, name='add_course'),
    path('faculty/add-subject/', views.add_subject, name='add_subject'),
    path('faculty/add-question/', views.add_question, name='add_question'),
    path('faculty/view-results/', views.view_results, name='view_results'),
    
    # Student
    path('student/exams/', views.student_exams, name='student_exams'),
    path('student/start-exam/<int:subject_id>/', views.start_exam, name='start_exam'),
    path('student/submit-exam/<int:subject_id>/', views.submit_exam, name='submit_exam'),
    path('student/result-history/', views.result_history, name='result_history'),
    path('student/detailed-result/<int:result_id>/', views.detailed_result, name='detailed_result'),
    path('student/download-certificate/<int:result_id>/', views.download_certificate, name='download_certificate'),
]
