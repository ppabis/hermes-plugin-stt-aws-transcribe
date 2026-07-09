from __future__ import annotations

import json
import os
import time
import uuid
import logging
import boto3
from typing import Any, Dict
from urllib.request import urlopen

from agent.transcription_provider import TranscriptionProvider

logger = logging.getLogger(__name__)


class AWSTranscribeError(Exception):
    pass


class AWSTranscribeProvider(TranscriptionProvider):
    @property
    def name(self) -> str:
        return "aws-transcribe"


    @property
    def display_name(self) -> str:
        return "AWS Transcribe"


    def is_available(self) -> bool:
        # Perform test if we have any AWS connectivity and a bucket is set
        try:
            boto3.client("sts").get_caller_identity()
            return bool(os.environ.get("AWS_TRANSCRIBE_BUCKET"))
        except Exception as exc:
            return False


    def get_setup_schema(self) -> Dict[str, Any]:
        return {
            "name": "AWS Transcribe",
            "badge": "paid",
            "tag": "AWS Transcribe",
            "env_vars": [
                {
                    "key": "AWS_TRANSCRIBE_BUCKET",
                    "prompt": "Bucket to store staging audio files",
                    "url": "https://console.aws.amazon.com/s3/"
                }
            ]
        }


    def _upload_to_s3(self, local_file_path: str) -> str | None:
        """
        Upload a local file to S3 and return the S3 URI.
        """
        ext = os.path.splitext(local_file_path)[1]
        s3_key = f"transcribe-inputs/{uuid.uuid4().hex}{ext}"
        client = boto3.client("s3")
        client.upload_file(local_file_path, os.environ.get("AWS_TRANSCRIBE_BUCKET"), s3_key)
        return f"s3://{os.environ.get('AWS_TRANSCRIBE_BUCKET')}/{s3_key}"


    def _start_transcription_job(self, s3_uri: str, language: str) -> str | None:
        """
        Start a transcription job and return the job name.
        """
        job_name = f"hermes-{uuid.uuid4()}"
        client = boto3.client("transcribe")
        
        if language == "auto":
            client.start_transcription_job(
                TranscriptionJobName=job_name,
                Media={"MediaFileUri": s3_uri},
                IdentifyLanguage=True
            )
        
        else:
            client.start_transcription_job(
                TranscriptionJobName=job_name,
                Media={"MediaFileUri": s3_uri},
                LanguageCode=language
            )
        
        return job_name


    def _wait_for_job(self, job_name: str, timeout: float = 60.0, poll_interval: float = 5.0) -> str | None:
        """
        Wait for a transcription job to complete and return the transcript.
        """
        client = boto3.client("transcribe")
        deadline = time.monotonic() + timeout

        while True:
            response = client.get_transcription_job(TranscriptionJobName=job_name)
            job = response["TranscriptionJob"]
            status = job["TranscriptionJobStatus"]
        
            if status == "COMPLETED":
                return job
        
            if status == "FAILED":
                raise AWSTranscribeError(f"Transcription job failed: {job.get('FailureReason', 'No failure reason was returned by AWS.')}")
        
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AWSTranscribeError(f"Timed out waiting for transcription job {job_name} after {timeout:.1f} seconds.")
            time.sleep(min(poll_interval, remaining))


    def _get_transcript(self, job: Any) -> str:
        with urlopen(job["Transcript"]["TranscriptFileUri"]) as response:
            transcript_json = json.load(response)
            transcripts = transcript_json.get("results", {}).get("transcripts", [])
            if not transcripts:
                return ""
            return transcripts[0].get("transcript", "")


    def _try_cleanup(self, s3_uri: str, job_name: str) -> None:
        """
        Try to clean up the temporary files and job.
        """
        try:
            client = boto3.client("s3")
            client.delete_object(Bucket=os.environ.get("AWS_TRANSCRIBE_BUCKET"), Key=s3_uri.split("/", 3)[-1])
        except Exception as exc:
            logger.warning(f"Failed to clean up S3 file \"{s3_uri}\": {exc}")
        
        try:
            client = boto3.client("transcribe")
            client.delete_transcription_job(TranscriptionJobName=job_name)
        except Exception as exc:
            logger.warning(f"Failed to clean up transcription job \"{job_name}\": {exc}")


    def transcribe(self, file_path, *, model=None, language=None, **extra):
        try:
            s3_uri = self._upload_to_s3(file_path)
            job_name = self._start_transcription_job(s3_uri, language or "auto")
            job = self._wait_for_job(job_name)
            text = self._get_transcript(job)
            self._try_cleanup(s3_uri, job_name)

            return {
                "success": True,
                "transcript": text,
                "provider": "aws-transcribe",
            }

        except Exception as exc:
            logger.error(f"{exc}")
            return {
                "success": False,
                "transcript": "",
                "error": f"aws-transcribe failed: {exc}",
                "provider": "aws-transcribe",
            }


def register(ctx):
    ctx.register_transcription_provider(AWSTranscribeProvider())
