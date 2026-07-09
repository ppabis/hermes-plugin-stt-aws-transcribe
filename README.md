Amazon Transcribe for Hermes Agent
=========

This plugin provides Speech-To-Text (STT) functionality for Hermes Agent.
It allows you to send a voice message and get it transcribed via Amazon
Transcribe.

If you want to know more how this was built, check out my blog on:

- [dev.to](https://dev.to/aws-builders/amazon-transcribe-with-hermes-agent-custom-stt-plugin-3m77)
- [pabis.eu](https://pabis.eu/blog/2026-07-10-Hermes-STT-Plugin-Amazon-AWS-Transcribe.html)

Authentication
--------

As it uses standard Boto3 flow, set appropriate environment variables in
`.env` of Hermes Agent such as `AWS_PROFILE`, `AWS_ACCESS_KEY_ID`, etc. It
can also discovert EC2 IMDS credentials (role/instace profile).

Set up
------

You definitely need `boto3` installed in Hermes'es venv. If you installed
any providers like Bedrock, it should already be there. Otherwise ask Hermes
to install it itself or perform the following:

```bash
cd ~/.hermes/hermes-agent
../bin/uv pip install boto3
```

You need to also set two environment variables in `~/.hermes/.env`:

- `AWS_DEFAULT_REGION` - the region where you want the transcriptions and
  data storage to happen (needed mostly for STS health check),
- `AWS_TRANSCRIBE_BUCKET` - a staging bucket in the same region where audio
  files will be placed to send to Amazon Transcribe.

The bucket needs to exist beforehand. In the same `.env` you can also specify
other variables like `AWS_PROFILE` if you wish to control credentials to use.
They will be **shared by all** instances of `boto3` including Bedrock calls.

IAM Permissions
---------

You need permissions to start and delete AWS Transcribe jobs as well as
read/write objects to the staging bucket. These are the ones I use:

1. On resources = `*`:
    - `transcribe:StartTranscriptionJob`
    - `transcribe:ListTranscriptionJobs`
    - `transcribe:GetTranscriptionJob`
    - `transcribe:DeleteTranscriptionJob`
2. On resources = `arn:aws:s3:::MY-STAGING-BUCKET/transcribe-inputs/*`
    - `s3:PutObject`
    - `s3:GetObject`
    - `s3:DeleteObject`

Configuration within Hermes
--------

In `~/.hermes/config.yaml` enable the plugin `aws-transcribe` and to `stt`
section add the following:

```yaml
stt:
  enabled: true
  provider: aws-transcribe
  aws-transcribe:
    model: whatever
    language: auto
  # Other possible providers
  local:
    model: base
  openai:
    model: whisper-1
```

Language selection
------

You can select one of Amazon Transcribe supported languages available on this
page: [https://docs.aws.amazon.com/transcribe/latest/dg/supported-languages.html](https://docs.aws.amazon.com/transcribe/latest/dg/supported-languages.html)
or set to `auto` to use automatic language identification feature within
Transcribe.
