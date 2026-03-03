import io
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from .models import CustomUser, Course, Subject, Question, Result, StudentAnswer
from .forms import RegistrationForm, LoginForm, CourseForm, SubjectForm, QuestionForm
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from django.utils import timezone

def register(request):
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password'])
            user.save()
            messages.success(request, 'Registration successful! You can now login.')
            return redirect('login')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{field}: {error}")
    else:
        form = RegistrationForm()
    return render(request, 'register.html', {'form': form})

def user_login(request):
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user = authenticate(request, username=username, password=password)
            if user:
                login(request, user)
                messages.success(request, f'Welcome back, {user.username}!')
                return redirect('dashboard')
            else:
                messages.error(request, 'Invalid username or password.')
    else:
        form = LoginForm()
    return render(request, 'login.html', {'form': form})

def user_logout(request):
    logout(request)
    messages.success(request, 'Logged out successfully.')
    return redirect('login')

@login_required
def dashboard(request):
    if request.user.role == 'Faculty':
        return render(request, 'faculty_dashboard.html')
    else:
        return render(request, 'student_dashboard.html')

# Faculty Views
@login_required
def add_course(request):
    if request.user.role != 'Faculty': return redirect('dashboard')
    if request.method == 'POST':
        form = CourseForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Course added successfully!')
            return redirect('add_subject')
    else:
        form = CourseForm()
    return render(request, 'add_course.html', {'form': form})

@login_required
def add_subject(request):
    if request.user.role != 'Faculty': return redirect('dashboard')
    if request.method == 'POST':
        form = SubjectForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Subject added successfully!')
            return redirect('add_question')
    else:
        form = SubjectForm()
    return render(request, 'add_subject.html', {'form': form})

@login_required
def add_question(request):
    if request.user.role != 'Faculty': return redirect('dashboard')
    if request.method == 'POST':
        form = QuestionForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Question added successfully!')
            return redirect('add_question') # Auto blank as per requirement
    else:
        form = QuestionForm()
    return render(request, 'add_question.html', {'form': form})

@login_required
def view_results(request):
    if request.user.role != 'Faculty': return redirect('dashboard')
    results = Result.objects.all().order_by('-date')
    return render(request, 'view_results.html', {'results': results})

# Student Views
@login_required
def student_exams(request):
    if request.user.role != 'Student': return redirect('dashboard')
    subjects = Subject.objects.all()
    return render(request, 'student_exams.html', {'subjects': subjects})

@login_required
def start_exam(request, subject_id):
    if request.user.role != 'Student': return redirect('dashboard')
    subject = get_object_or_404(Subject, id=subject_id)
    questions = Question.objects.filter(subject=subject)
    if not questions.exists():
        messages.warning(request, 'No questions available for this subject.')
        return redirect('student_exams')
    return render(request, 'start_exam.html', {'subject': subject, 'questions': questions})

@login_required
def submit_exam(request, subject_id):
    if request.method == 'POST':
        subject = get_object_or_404(Subject, id=subject_id)
        questions = Question.objects.filter(subject=subject)
        score = 0
        total = questions.count()
        
        # Store answers temporarily to associate with result later
        answer_data = []
        for q in questions:
            selected_option = request.POST.get(f'q{q.id}')
            is_correct = (selected_option == q.correct_answer)
            if is_correct: score += 1
            answer_data.append((q, selected_option, is_correct))

        result = Result.objects.create(
            student=request.user,
            subject=subject,
            score=score,
            total_questions=total
        )

        for q, selected_option, is_correct in answer_data:
            StudentAnswer.objects.create(
                result=result,
                student=request.user,
                question=q,
                selected_option=selected_option if selected_option else 'Skipped',
                is_correct=is_correct
            )

        return render(request, 'exam_result.html', {'score': score, 'total': total, 'subject': subject, 'result_id': result.id})
    return redirect('student_exams')

@login_required
def detailed_result(request, result_id):
    result = get_object_or_404(Result, id=result_id)
    # Check if user is student of this result or faculty
    if request.user.role != 'Faculty' and result.student != request.user:
        return redirect('dashboard')
    
    answers_qs = StudentAnswer.objects.filter(result=result).select_related('question')
    
    # Process answers with ultra-short keys to avoid formatter split issues
    answers = []
    for a in answers_qs:
        answers.append({
            'q': a.question.question_text,
            'o1': a.question.option1,
            'o2': a.question.option2,
            'o3': a.question.option3,
            'o4': a.question.option4,
            'c': a.question.correct_answer,
            's': a.selected_option,
            'is': a.is_correct
        })
        
    return render(request, 'detailed_result.html', {'result': result, 'answers': answers})

@login_required
def result_history(request):
    if request.user.role != 'Student': return redirect('dashboard')
    results = Result.objects.filter(student=request.user).order_by('-date')
    return render(request, 'result_history.html', {'results': results})

@login_required
def download_certificate(request, result_id):
    result = get_object_or_404(Result, id=result_id, student=request.user)

    # Grade Calculation
    percentage = (result.score / result.total_questions) * 100 if result.total_questions > 0 else 0
    if percentage >= 90: grade = "A+"
    elif percentage >= 80: grade = "A"
    elif percentage >= 70: grade = "B"
    elif percentage >= 60: grade = "C"
    elif percentage >= 50: grade = "D"
    else: grade = "F"

    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    import os
    from django.conf import settings

    # ── Background ──────────────────────────────────────────────────────────
    p.setFillColorRGB(0.99, 0.97, 0.91)   # warm ivory
    p.rect(0, 0, width, height, fill=1, stroke=0)

    # ── Outer border – dark navy ─────────────────────────────────────────────
    p.setStrokeColorRGB(0.10, 0.15, 0.35)
    p.setLineWidth(6)
    p.rect(28, 28, width - 56, height - 56, fill=0)

    # ── Middle border – gold ─────────────────────────────────────────────────
    p.setStrokeColorRGB(0.75, 0.58, 0.10)
    p.setLineWidth(2.5)
    p.rect(36, 36, width - 72, height - 72, fill=0)

    # ── Inner border – thin gold ─────────────────────────────────────────────
    p.setStrokeColorRGB(0.85, 0.70, 0.25)
    p.setLineWidth(1)
    p.rect(44, 44, width - 88, height - 88, fill=0)

    # ── Corner diamond ornaments ─────────────────────────────────────────────
    def draw_diamond(cx, cy, size=7):
        p.setFillColorRGB(0.75, 0.58, 0.10)
        path = p.beginPath()
        path.moveTo(cx, cy + size)
        path.lineTo(cx + size, cy)
        path.lineTo(cx, cy - size)
        path.lineTo(cx - size, cy)
        path.close()
        p.drawPath(path, fill=1, stroke=0)

    for cx, cy in [(44, 44), (width-44, 44), (44, height-44), (width-44, height-44)]:
        draw_diamond(cx, cy)

    # ── Decorative top gold bar ──────────────────────────────────────────────
    p.setFillColorRGB(0.75, 0.58, 0.10)
    p.rect(60, height - 110, width - 120, 3, fill=1, stroke=0)
    p.rect(60, height - 118, width - 120, 1, fill=1, stroke=0)

    # ── HEADER: Institution name ─────────────────────────────────────────────
    p.setFillColorRGB(0.10, 0.15, 0.35)
    p.setFont("Helvetica-Bold", 11)
    p.drawCentredString(width / 2, height - 90, "EXCELLENCE EXAMINATION PORTAL  •  ACADEMIC CERTIFICATION AUTHORITY")

    # ── Title ────────────────────────────────────────────────────────────────
    p.setFillColorRGB(0.75, 0.50, 0.05)
    p.setFont("Helvetica-Bold", 42)
    p.drawCentredString(width / 2, height - 165, "CERTIFICATE")
    p.setFont("Helvetica-Bold", 22)
    p.setFillColorRGB(0.10, 0.15, 0.35)
    p.drawCentredString(width / 2, height - 195, "OF  OUTSTANDING  ACHIEVEMENT")

    # ── Star divider ─────────────────────────────────────────────────────────
    p.setFillColorRGB(0.75, 0.58, 0.10)
    p.setFont("Helvetica-Bold", 14)
    p.drawCentredString(width / 2, height - 220, "✦  ✦  ✦  ✦  ✦")

    # ── Presented to ─────────────────────────────────────────────────────────
    p.setFillColorRGB(0.30, 0.30, 0.30)
    p.setFont("Helvetica", 14)
    p.drawCentredString(width / 2, height - 258, "This certificate is proudly presented to")

    # ── Recipient name ───────────────────────────────────────────────────────
    name = result.student.get_full_name() or result.student.username
    p.setFillColorRGB(0.10, 0.15, 0.35)
    p.setFont("Helvetica-Bold", 34)
    p.drawCentredString(width / 2, height - 303, name)

    # ── Name underline ───────────────────────────────────────────────────────
    name_width = p.stringWidth(name, "Helvetica-Bold", 34)
    p.setStrokeColorRGB(0.75, 0.58, 0.10)
    p.setLineWidth(1.5)
    p.line(width/2 - name_width/2, height - 310, width/2 + name_width/2, height - 310)

    # ── Appreciation line 1 ──────────────────────────────────────────────────
    p.setFillColorRGB(0.25, 0.25, 0.25)
    p.setFont("Helvetica", 12)
    p.drawCentredString(width / 2, height - 340,
        "whose exemplary dedication, intellectual brilliance, and unwavering commitment")
    p.drawCentredString(width / 2, height - 358,
        "to excellence have led to the successful completion of the examination in")

    # ── Subject name ─────────────────────────────────────────────────────────
    p.setFillColorRGB(0.75, 0.50, 0.05)
    p.setFont("Helvetica-Bold", 26)
    p.drawCentredString(width / 2, height - 398, result.subject.name.upper())

    # ── Subject underline ────────────────────────────────────────────────────
    sub_width = p.stringWidth(result.subject.name.upper(), "Helvetica-Bold", 26)
    p.setStrokeColorRGB(0.75, 0.58, 0.10)
    p.setLineWidth(1)
    p.line(width/2 - sub_width/2, height - 405, width/2 + sub_width/2, height - 405)

    # (score badge and score text removed)
    # ── Grade Display ────────────────────────────────────────────────────────
    p.setFillColorRGB(0.10, 0.15, 0.35)
    p.setFont("Helvetica-Bold", 18)
    p.drawCentredString(width / 2, height - 425, f"GRADE: {grade}")

    # ── Appreciation quote ───────────────────────────────────────────────────
    p.setFillColorRGB(0.40, 0.30, 0.10)
    p.setFont("Helvetica", 12)
    p.drawCentredString(width / 2, height - 440,
        '"Your brilliance shines through every answer. Keep reaching for the stars!"')

    # ── Decorative bottom gold bar ───────────────────────────────────────────
    p.setFillColorRGB(0.75, 0.58, 0.10)
    p.rect(60, 140, width - 120, 1, fill=1, stroke=0)
    p.rect(60, 133, width - 120, 3, fill=1, stroke=0)

    # ── Footer columns ───────────────────────────────────────────────────────
    # Left: Date
    p.setFillColorRGB(0.10, 0.15, 0.35)
    p.setFont("Helvetica-Bold", 10)
    p.drawString(70, 118, "DATE OF ACHIEVEMENT")
    p.setFont("Helvetica", 11)
    p.drawString(70, 103, result.date.strftime("%B %d, %Y"))

    # Center: Seal 
    seal_path = os.path.join(settings.BASE_DIR, 'static', 'official_seal.png')
    if os.path.exists(seal_path):
        p.drawImage(seal_path, width/2 - 40, 60, width=80, height=80, mask='auto')
    else:
        p.setStrokeColorRGB(0.75, 0.58, 0.10)
        p.setFillColorRGB(0.75, 0.58, 0.10)
        p.setLineWidth(1.5)
        p.circle(width / 2, 100, 28, fill=0, stroke=1)
        p.circle(width / 2, 100, 22, fill=0, stroke=1)
        p.setFont("Helvetica-Bold", 7)
        p.drawCentredString(width / 2, 105, "OFFICIAL")
        p.drawCentredString(width / 2, 96, "SEAL")

    # Right: Signature (Above ID)
    sig_path = os.path.join(settings.BASE_DIR, 'static', 'signature.png')
    if os.path.exists(sig_path):
        p.drawImage(sig_path, width - 160, 135, width=100, height=40, mask='auto')
    
    p.setFont("Helvetica", 9)
    p.drawRightString(width - 70, 130, "Authorized Signature")
    p.line(width - 170, 128, width - 70, 128)

    # Right: Certificate ID
    import hashlib
    cert_id = hashlib.md5(f"{result.id}{result.student.username}".encode()).hexdigest()[:10].upper()
    p.setFillColorRGB(0.10, 0.15, 0.35)
    p.setFont("Helvetica-Bold", 10)
    p.drawRightString(width - 70, 118, "CERTIFICATE ID")
    p.setFont("Helvetica", 11)
    p.drawRightString(width - 70, 103, f"#{cert_id}")

    # ── Very bottom tagline ──────────────────────────────────────────────────
    p.setFillColorRGB(0.55, 0.45, 0.15)
    p.setFont("Helvetica", 9)
    p.drawCentredString(width / 2, 68,
        "\"Excellence is not a destination — it is a continuous journey of growth, passion, and perseverance.\"")

    p.showPage()
    p.save()

    buffer.seek(0)
    filename = f"Certificate_{result.subject.name}_{result.student.username}.pdf"
    return HttpResponse(buffer, content_type='application/pdf',
                        headers={'Content-Disposition': f'attachment; filename="{filename}"'})

