"""Build small PDFs in memory for tests."""
import io

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

GOOD_RESUME = """Asha Patil
asha@example.com | +91 98765 43210 | github.com/asha | linkedin.com/in/asha

EDUCATION
B.Tech Computer Science and Engineering, 2027, CGPA 8.4

SKILLS
Python, Java, SQL, Git, REST API, Docker, Data Structures, Algorithms, HTML, Linux

PROJECTS
Built a placement tracker with FastAPI and React, serving 200+ students.
Developed a REST API with JWT authentication and reduced response time by 30%.
Deployed the application using Docker and automated tests with GitHub Actions.

EXPERIENCE
Software Intern - designed and implemented 12 backend endpoints and optimized SQL queries.

ACHIEVEMENTS
Solved 400+ problems on coding platforms. Certified in cloud fundamentals.
"""

POOR_RESUME = "I am a hardworking student looking for a good job opportunity in a reputed company " * 4


def make_pdf(text: str) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for line in text.splitlines() or [""]:
        # long single lines: wrap crudely so text stays on the page
        for i in range(0, max(len(line), 1), 95):
            c.drawString(40, y, line[i : i + 95])
            y -= 14
            if y < 40:
                c.showPage()
                y = 800
    c.save()
    return buf.getvalue()


def blank_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.showPage()
    c.save()
    return buf.getvalue()
