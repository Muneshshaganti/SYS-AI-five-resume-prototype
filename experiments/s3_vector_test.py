import os
import boto3
import logging
from io import BytesIO
from pypdf import PdfReader
from google import genai
from google.genai import types

logger = logging.getLogger()
logger.setLevel(logging.INFO)

REGION = "ap-south-1"
VECTOR_BUCKET = "sys-ai-resume-vectors"
INDEX_NAME = "resume-embeddings"
DIMENSION = 768

# Environment variables
RESUME_BUCKET = os.environ["RESUME_BUCKET_NAME"]
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]

# AWS clients
s3 = boto3.client("s3", region_name=REGION)

s3vectors = boto3.client("s3vectors", region_name=REGION)

# Gemini client
gemini_client = genai.Client(
    api_key=GEMINI_API_KEY
)


def extract_pdf_text(pdf_bytes):
    reader = PdfReader(BytesIO(pdf_bytes))

    text = ""

    for page in reader.pages:
        text += page.extract_text() or ""

    return text.strip()


def generate_embedding(text):

    response = gemini_client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=types.EmbedContentConfig(
            task_type="RETRIEVAL_DOCUMENT",
            output_dimensionality=768
        )
    )

    embedding = response.embeddings[0].values

    if len(embedding) != DIMENSION:
        raise ValueError(
            f"Expected 768 dimensions, got {len(embedding)}"
        )

    return [float(value) for value in embedding]


def store_vector(s3_key, embedding):

    s3vectors.put_vectors(
        vectorBucketName=VECTOR_BUCKET,
        indexName=INDEX_NAME,
        vectors=[
            {
                "key": s3_key,
                "data": {
                    "float32": embedding
                },
                "metadata": {
                    "resume_filename": s3_key.split("/")[-1],
                    "s3_key": s3_key
                }
            }
        ]
    )

    logger.info("Stored vector: %s", s3_key)


def process_resumes(limit=5):

    response = s3.list_objects_v2(
        Bucket=RESUME_BUCKET
    )

    processed = 0
    skipped = 0

    for item in response.get("Contents", []):

        key = item["Key"]

        if not key.lower().endswith(".pdf"):
            continue

        if processed >= limit:
            break

        try:

            logger.info("Processing: %s", key)

            file_response = s3.get_object(
                Bucket=RESUME_BUCKET,
                Key=key
            )

            pdf_bytes = file_response["Body"].read()

            resume_text = extract_pdf_text(pdf_bytes)

            if not resume_text:
                logger.warning("No text found: %s", key)
                skipped += 1
                continue

            embedding = generate_embedding(resume_text)

            store_vector(key, embedding)

            processed += 1

        except Exception as e:

            logger.exception("Error processing %s", key)

            skipped += 1

    return {
        "processed": processed,
        "skipped": skipped,
        "vector_bucket": VECTOR_BUCKET,
        "index_name": INDEX_NAME,
        "dimensions": DIMENSION
    }


def lambda_handler(event, context):

    result = process_resumes(limit=5)

    return {
        "statusCode": 200,
        "body": result
    }