"""
Generate a realistic sample B.Tech student resume PDF for testing and viva demos.
"""

import os
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable


def generate_sample_pdf(output_path: str):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=42,
        leftMargin=42,
        topMargin=36,
        bottomMargin=36,
    )
    styles = getSampleStyleSheet()

    name_style = ParagraphStyle(
        "NameStyle", parent=styles["Heading1"], fontSize=20, textColor=colors.HexColor("#0f172a"), spaceAfter=4
    )
    contact_style = ParagraphStyle(
        "ContactStyle", parent=styles["Normal"], fontSize=9.5, textColor=colors.HexColor("#334155"), spaceAfter=10
    )
    section_style = ParagraphStyle(
        "SectionStyle", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#1d4ed8"),
        spaceBefore=10, spaceAfter=4
    )
    body_style = ParagraphStyle(
        "BodyStyle", parent=styles["Normal"], fontSize=10, leading=14, textColor=colors.HexColor("#1e293b"), spaceAfter=4
    )

    story = [
        Paragraph("Rahul Sharma", name_style),
        Paragraph(
            "Email: rahul.sharma@example.com | Phone: +91 9876543210 | "
            "GitHub: github.com/rahulsharma | LinkedIn: linkedin.com/in/rahulsharma",
            contact_style,
        ),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1")),
        Spacer(1, 6),

        Paragraph("OBJECTIVE", section_style),
        Paragraph(
            "3rd-year B.Tech Computer Science student passionate about Python, Machine Learning, NLP, "
            "and full-stack web development using Flask and MySQL. Seeking an AI/Software Engineering internship.",
            body_style,
        ),

        Paragraph("EDUCATION", section_style),
        Paragraph(
            "<b>B.Tech in Computer Science and Engineering</b> — ABC Institute of Technology (2023 – 2027)<br/>"
            "CGPA: 8.7 / 10.0 | Relevant Coursework: Data Structures, OOP, Database Design (DBMS), Machine Learning.",
            body_style,
        ),

        Paragraph("TECHNICAL SKILLS", section_style),
        Paragraph(
            "<b>Programming Languages:</b> Python, Java, C++, SQL, JavaScript<br/>"
            "<b>AI &amp; ML / NLP:</b> Machine Learning, NLP, Scikit-learn, NLTK, spaCy, TF-IDF, Pandas, NumPy<br/>"
            "<b>Web &amp; Backend:</b> Flask, HTML5, CSS3, Bootstrap 5, REST API, Chart.js<br/>"
            "<b>Databases &amp; Tools:</b> MySQL, PostgreSQL, Git, GitHub, VS Code, Jupyter Notebook",
            body_style,
        ),

        Paragraph("WORK EXPERIENCE", section_style),
        Paragraph(
            "<b>Python &amp; Data Science Intern — TechNova Analytics</b> (May 2026 – Jul 2026)<br/>"
            "• Developed automated text preprocessing pipelines in Python using NLTK and spaCy for 5,000+ records.<br/>"
            "• Built a Flask REST API integrated with MySQL, reducing manual reporting effort by 40%.<br/>"
            "• Collaborated in Agile sprints using Git and GitHub.",
            body_style,
        ),

        Paragraph("PROJECTS", section_style),
        Paragraph(
            "<b>1. AI-Based Resume Analyzer and Job Matching System</b><br/>"
            "Designed and implemented an NLP web application using Python Flask, MySQL, Scikit-learn (TF-IDF &amp; Cosine Similarity), "
            "NLTK, spaCy, and Bootstrap 5. Achieved 90%+ accurate skill extraction across 70+ technical skills.<br/>"
            "<b>2. Student Performance Predictor</b><br/>"
            "Built a regression &amp; classification model in Scikit-learn and Pandas with interactive Matplotlib visualizations.",
            body_style,
        ),

        Paragraph("CERTIFICATIONS", section_style),
        Paragraph(
            "• Machine Learning Specialization — Coursera (Stanford Online)<br/>"
            "• Python for Data Science and AI — NPTEL (Elite Silver)<br/>"
            "• SQL and Relational Databases — HackerRank",
            body_style,
        ),
    ]

    doc.build(story)


if __name__ == "__main__":
    out_dir = os.path.dirname(os.path.abspath(__file__))
    pdf_file = os.path.join(out_dir, "sample_resume_rahul_sharma.pdf")
    generate_sample_pdf(pdf_file)
    print(f"Generated sample PDF at: {pdf_file}")
