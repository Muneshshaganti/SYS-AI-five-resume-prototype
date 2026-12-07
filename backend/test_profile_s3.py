
from app.services.s3_service import get_candidate_profile_from_s3

resume_s3_key = (
    "resumes/python_developer_intern/"
    "python_resume_test2.pdf.pdf"
)

try:
    profile = get_candidate_profile_from_s3(resume_s3_key)

    print("\nPROFILE RETRIEVED SUCCESSFULLY")
    print("Skills:", profile["skills"])
    print("Experience:", profile["experience_years"])
    print("Education:", profile["education"])
    print("Projects:", profile["projects"])
    print("Certifications:", profile["certifications"])
    print("Location:", profile["location"])

except Exception as error:
    print("PROFILE RETRIEVAL FAILED:", error)
